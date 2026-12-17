"""GPU models: MapAnything (cameras + metric point maps), Grounding DINO + SAM 2.1 (named masks), ViTPose
(body keypoints). All Apache 2.0.

Covered by the reference run, not unit tests. On a 6 GB GPU only one of the two stages fits: reconstruct() frees
MapAnything before the Segmenter is built.
"""
import gc
import os
import shutil
import tempfile

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

from .imageio import imwrite  # noqa: E402
from .labels import FURNITURE, OPENINGS  # noqa: E402,F401  (re-exported)

MAPANYTHING = "facebook/map-anything-apache"
DINO = "IDEA-Research/grounding-dino-base"
SAM = "facebook/sam2.1-hiera-large"
VITPOSE = "usyd-community/vitpose-base-simple"  # Apache 2.0 (model card, checked 2026-12-15)
VITPOSE_REVISION = "a93ac0c67e0b7e2c55287d21d4c460c8f3c54d45"




def _free():
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def reconstruct(images: list[np.ndarray]) -> list[dict]:
    """BGR frames -> per view: pts (HxWx3, first camera's OpenCV frame), mask, cam2world, K, image (RGB uint8)."""
    from mapanything.models import MapAnything
    from mapanything.utils.image import load_images

    tmp = tempfile.mkdtemp()
    try:
        paths = []
        for i, img in enumerate(images):
            paths.append(os.path.join(tmp, f"{i:03d}.png"))
            imwrite(paths[-1], img)
        model = MapAnything.from_pretrained(MAPANYTHING).to("cuda")
        preds = model.infer(load_images(paths), memory_efficient_inference=True, minibatch_size=1, use_amp=True,
                            amp_dtype="fp16", apply_mask=True, mask_edges=True, apply_confidence_mask=True,
                            confidence_percentile=20)
        out = [{
            "pts": p["pts3d"][0].float().cpu().numpy(),
            "mask": p["mask"][0, ..., 0].cpu().numpy().astype(bool),
            "cam2world": p["camera_poses"][0].float().cpu().numpy(),
            "K": p["intrinsics"][0].float().cpu().numpy(),
            "image": (np.clip(p["img_no_norm"][0].float().cpu().numpy(), 0, 1) * 255).astype(np.uint8),
        } for p in preds]
        del model, preds
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        _free()


class Segmenter:
    """Named masks; people are always found and cut out of every other mask (they occlude furniture).
    find() also returns one ("person", 1.0, union of people) entry when anyone is in the frame."""

    def __init__(self, device: str = "cuda"):
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor, Sam2Model, Sam2Processor

        self.device = device
        self.dino_p = AutoProcessor.from_pretrained(DINO)
        self.dino = AutoModelForZeroShotObjectDetection.from_pretrained(DINO).to(device).eval()
        self.sam_p = Sam2Processor.from_pretrained(SAM)
        self.sam = Sam2Model.from_pretrained(SAM).to(device).eval()

    @torch.no_grad()
    def find(self, image_rgb: np.ndarray, names: list[str]) -> list[tuple[str, float, np.ndarray]]:
        H, W = image_rgb.shape[:2]
        wanted = list(names) + ["person"]
        inp = self.dino_p(images=image_rgb, text=". ".join(wanted) + ".", return_tensors="pt").to(self.device)
        res = self.dino_p.post_process_grounded_object_detection(
            self.dino(**inp), inp.input_ids, threshold=0.35, text_threshold=0.3, target_sizes=[(H, W)])[0]
        found = []
        for box, text, score in zip(res["boxes"].cpu().numpy(), res["text_labels"], res["scores"].cpu().numpy()):
            label = next((w for w in str(text).split() if w in wanted), None)
            if label:
                found.append((label, float(score), box))
        if not found:
            return []
        si = self.sam_p(images=image_rgb, input_boxes=[[b.tolist() for _, _, b in found]], return_tensors="pt").to(self.device)
        so = self.sam(**si, multimask_output=False)
        masks = self.sam_p.post_process_masks(so.pred_masks.cpu(), si["original_sizes"])[0][:, 0].numpy() > 0.5
        person = np.zeros((H, W), bool)
        for (label, _, _), m in zip(found, masks):
            if label == "person":
                person |= m
        kernel = np.ones((5, 5), np.uint8)
        out = [(label, score, cv2.erode((m & ~person).astype(np.uint8), kernel).astype(bool))
               for (label, score, _), m in zip(found, masks) if label != "person"]
        if person.any():
            out.append(("person", 1.0, person))  # for scoring: pixels hidden behind people
        return out

    @torch.no_grad()
    def people(self, image_rgb: np.ndarray) -> list[np.ndarray]:
        """One mask per person found, not merged: overlapping people stay apart (Sequence 2 measures one of them)."""
        H, W = image_rgb.shape[:2]
        inp = self.dino_p(images=image_rgb, text="person.", return_tensors="pt").to(self.device)
        res = self.dino_p.post_process_grounded_object_detection(
            self.dino(**inp), inp.input_ids, threshold=0.35, text_threshold=0.3, target_sizes=[(H, W)])[0]
        boxes = [b.tolist() for b in res["boxes"].cpu().numpy()]
        if not boxes:
            return []
        si = self.sam_p(images=image_rgb, input_boxes=[boxes], return_tensors="pt").to(self.device)
        so = self.sam(**si, multimask_output=False)
        return list(self.sam_p.post_process_masks(so.pred_masks.cpu(), si["original_sizes"])[0][:, 0].numpy() > 0.5)


class PoseFinder:
    """COCO-17 body keypoints of one person, in image pixels, with ViTPose (top-down: needs the person's box)."""

    def __init__(self, device: str = "cuda"):
        from transformers import AutoProcessor, VitPoseForPoseEstimation

        self.device = device
        self.processor = AutoProcessor.from_pretrained(VITPOSE, revision=VITPOSE_REVISION)
        self.model = VitPoseForPoseEstimation.from_pretrained(VITPOSE, revision=VITPOSE_REVISION).to(device).eval()

    @torch.no_grad()
    def find(self, image_rgb: np.ndarray, box_xyxy) -> tuple[np.ndarray, np.ndarray]:
        x0, y0, x1, y1 = (float(v) for v in box_xyxy)
        boxes = [[[x0, y0, x1 - x0, y1 - y0]]]  # the processor takes COCO x, y, w, h
        inp = self.processor(image_rgb, boxes=boxes, return_tensors="pt").to(self.device)
        out = self.processor.post_process_pose_estimation(self.model(**inp), boxes=boxes)[0][0]
        return out["keypoints"].cpu().numpy().astype(float), out["scores"].cpu().numpy().astype(float)


class PersonDetector:
    """Person boxes only (Grounding DINO), for following the performer frame by frame."""

    def __init__(self, device: str = "cuda"):
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

        self.device = device
        self.processor = AutoProcessor.from_pretrained(DINO)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(DINO).to(device).eval()

    @torch.no_grad()
    def people(self, image_rgb: np.ndarray) -> list[list[float]]:
        H, W = image_rgb.shape[:2]
        inp = self.processor(images=image_rgb, text="person.", return_tensors="pt").to(self.device)
        res = self.processor.post_process_grounded_object_detection(
            self.model(**inp), inp.input_ids, threshold=0.35, text_threshold=0.3, target_sizes=[(H, W)])[0]
        return [b.tolist() for b in res["boxes"].cpu().numpy()]

    def close(self) -> None:
        del self.model, self.processor
        _free()


SAM3D_BODY_REPO = "https://github.com/facebookresearch/sam-3d-body"
SAM3D_BODY_COMMIT = "b5c765a0d89d789985e186d396315e7590887b94"
SAM3D_BODY_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor", "sam-3d-body")


class BodyModel:
    """SAM 3D Body (SAM License) on one person box at a time, body decoder only. Its code is not on PyPI: Set up stage 1
    clones it into scene/vendor/sam-3d-body at SAM3D_BODY_COMMIT. The checkpoint is gated on Hugging Face."""

    def __init__(self, backbone: str = "vith", device: str = "cuda"):
        self.repo, self.device, self.estimator = f"facebook/sam-3d-body-{backbone}", device, None

    def load(self) -> None:
        import sys
        if not os.path.isdir(os.path.join(SAM3D_BODY_DIR, "sam_3d_body")):
            raise RuntimeError(f"SAM 3D Body's code is missing ({SAM3D_BODY_DIR}): run Set up stage 1 again")
        os.environ["MOMENTUM_ENABLED"] = "0"  # use the TorchScript MHR model shipped with the checkpoint
        if SAM3D_BODY_DIR not in sys.path:
            sys.path.insert(0, SAM3D_BODY_DIR)
        from sam_3d_body import SAM3DBodyEstimator, load_sam_3d_body_hf

        model, cfg = load_sam_3d_body_hf(self.repo)
        self.estimator = SAM3DBodyEstimator(sam_3d_body_model=model.to(self.device).eval(), model_cfg=cfg)

    @torch.no_grad()
    def rest(self) -> tuple[np.ndarray, np.ndarray]:
        """MHR's rest pose: joint global rotations (127 x 3 x 3) and positions in metres (127 x 3), MHR axes."""
        mhr = self.estimator.model.head_pose.mhr
        z = lambda n: torch.zeros(1, n, device=self.device)  # noqa: E731
        _, state = mhr(z(45), z(204), z(72))
        state = state[0].cpu().numpy()
        x, y, zq, w = state[:, 3], state[:, 4], state[:, 5], state[:, 6]
        rots = np.stack([np.stack([1 - 2 * (y * y + zq * zq), 2 * (x * y - w * zq), 2 * (x * zq + w * y)], -1),
                         np.stack([2 * (x * y + w * zq), 1 - 2 * (x * x + zq * zq), 2 * (y * zq - w * x)], -1),
                         np.stack([2 * (x * zq - w * y), 2 * (y * zq + w * x), 1 - 2 * (x * x + y * y)], -1)], 1)
        return rots, state[:, :3] / 100

    def pose(self, image_rgb: np.ndarray, box, K: np.ndarray) -> dict:
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):  # the estimator prints on every call
            out = self.estimator.process_one_image(image_rgb, bboxes=np.asarray(box, np.float32),
                                                   cam_int=torch.from_numpy(np.asarray(K, np.float32))[None],
                                                   inference_type="body")
        r = out[0]
        return {"global_rots": np.asarray(r["pred_global_rots"]),
                "joints": np.asarray(r["pred_joint_coords"]) + np.asarray(r["pred_cam_t"]),
                "keypoints_2d": np.asarray(r["pred_keypoints_2d"])}

    def close(self) -> None:
        self.estimator = None
        _free()
