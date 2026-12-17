"""python -m clappereal_scene.motion <video> <out_dir> [--scene <scene.json>]

The performer's body motion over the longest shot, for engines without Unreal: a person box per frame (Grounding
DINO, kept on the same person), SAM 3D Body's pose in each box, smoothed and grounded, written to motion.json
(motion_math). Needs scene.json from the same clip for the camera and the shot.
"""
import argparse
import json
import os
import sys
import time
import traceback

import cv2
import numpy as np

from . import mhr_humanoid as mh
from . import motion_math as mm

BACKBONE = "vith"  # docs/performance.md, "Body motion (SAM 3D Body)": fits 6 GB in fp32
SECONDS_PER_FRAME = 0.8  # measured: about 0.5 s for the person box + 0.3 s for the pose
BUDGET_S = 600
MIN_IOU = 0.3
SMOOTH_WINDOW = 5
KEYPOINT_SCORE = 0.3
MAX_SHOT_FRAMES = 20000  # about 11 minutes at 30 fps: anything longer is a broken scene.json
MIN_AREA_RATIO = 0.6  # a box between 0.6x and 1/0.6x the last one's area can be the same person
STANDING = 0.7  # hips at least this share of the rest leg length above the soles: standing
COCO_FROM_MHR70 = [0, 1, 2, 3, 4, 5, 6, 7, 8, 62, 41, 9, 10, 11, 12, 13, 14]  # COCO-17 order in MHR70 keypoints
ACCESS_ERRORS = {"GatedRepoError", "LocalTokenNotFoundError", "RepositoryNotFoundError"}

WARNINGS = {
    "missing": "the performer was not found in some frames; the character holds its last pose there",
    "half_rate": "analysed every 2nd frame to stay within time",
    "access": "SAM 3D Body needs Hugging Face access",
}


def access_message() -> str:
    return (f"SAM 3D Body needs Hugging Face access: request it at https://huggingface.co/facebook/sam-3d-body-{BACKBONE}, "
            "then run `hf auth login`.")


def _is_access_error(e: BaseException) -> bool:
    return any(c.__name__ in ACCESS_ERRORS for c in type(e).__mro__)


def check_access() -> None:
    """Before stage 1 spends minutes on the room: SAM 3D Body's code is set up and its gated checkpoint is reachable."""
    from huggingface_hub import auth_check

    from .models import SAM3D_BODY_DIR
    if not os.path.isdir(os.path.join(SAM3D_BODY_DIR, "sam_3d_body")):
        raise RuntimeError(f"SAM 3D Body's code is missing ({SAM3D_BODY_DIR}): run Set up stage 1 again")
    try:
        auth_check(f"facebook/sam-3d-body-{BACKBONE}")
    except Exception as e:
        if _is_access_error(e):
            raise RuntimeError(access_message()) from e
        raise


def _area(b) -> float:
    return (b[2] - b[0]) * (b[3] - b[1])


def iou(a, b) -> float:
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / area if area > 0 else 0.0


def track(per_frame: dict, first=None) -> tuple[dict, list[int]]:
    """Follow one person: each frame keeps the box overlapping the last kept box most. A box overlapping less than
    MIN_IOU, or of a much different size (someone crossing in front), is not the performer: the frame is missing and
    the last box stays. Without `first`, the largest box of the first frame starts the track."""
    boxes, missing, prev = {}, [], first
    for f in sorted(per_frame):
        cands = [list(map(float, b)) for b in per_frame[f]]
        if prev is None:
            if not cands:
                missing.append(f)
                continue
            best = max(cands, key=_area)
        else:
            same = [b for b in cands if MIN_AREA_RATIO <= _area(b) / _area(prev) <= 1 / MIN_AREA_RATIO]
            best = max(same, key=lambda b: iou(b, prev), default=None)
            if best is None or iou(best, prev) < MIN_IOU:
                missing.append(f)
                continue
        boxes[f] = best
        prev = best
    return boxes, missing


def floor_offsets(lowest: np.ndarray, standing: np.ndarray) -> np.ndarray:
    """How far to lower each frame so the feet meet the floor. Standing frames: their own lowest sole (this also
    absorbs drift in the camera's height; motion.json passes it on as floor_offset). Other frames (sitting, lying, jumping) take the nearest standing frame's
    offset, earlier one on a tie; with no standing frame at all, the lowest sole of the shot."""
    lowest, standing = np.asarray(lowest, float), np.asarray(standing, bool)
    ups = np.flatnonzero(standing)
    if len(ups) == 0:
        return np.full(len(lowest), lowest.min())
    return np.array([lowest[i] if standing[i] else lowest[ups[np.argmin(np.abs(ups - i))]] for i in range(len(lowest))])


def joint_error(projected: np.ndarray, detected: np.ndarray, box_height: float) -> float:
    """Median 2D distance between the model's joints and the detected keypoints, as a fraction of the box height."""
    d = np.linalg.norm(np.asarray(projected, float) - np.asarray(detected, float), axis=1)
    return float(np.median(d) / box_height)


def _read_frames(video: str, frames) -> dict:
    from .shots import _capture, _openable
    wanted, out = set(frames), {}
    with _openable(video) as path:
        cap = _capture(path)
        i = 0
        while len(out) < len(wanted):
            ok, img = cap.read()
            if not ok:
                break
            if i in wanted:
                out[i] = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            i += 1
        cap.release()
    return out


def _intrinsics(scene: dict, height: int, width: int) -> np.ndarray:
    cam = scene["camera"]
    focal_mm = float(np.median([k["focal_mm"] for k in cam["frames"]]))
    fx = focal_mm / cam["sensor_width_mm"] * width
    return np.array([[fx, 0, width / 2], [0, fx, height / 2], [0, 0, 1]], np.float32)


def _fill_skipped(frames: list[int], done: dict, roots: dict, rots: dict) -> None:
    """Frames left out at half rate: lerp the root and slerp the bones between the analysed neighbours."""
    have = sorted(done)
    for f in frames:
        if f in done:
            continue
        before = [g for g in have if g < f]
        after = [g for g in have if g > f]
        if not before or not after:
            continue
        a, b = before[-1], after[0]
        t = (f - a) / (b - a)
        roots[f] = (1 - t) * roots[a] + t * roots[b]
        rots[f] = np.array([mm.slerp(qa, qb, t) for qa, qb in zip(rots[a], rots[b])])


def _overlay(path: str, images: dict, boxes: dict, poses: dict) -> None:
    picked = sorted(poses)[:: max(1, len(poses) // 4)][:4]
    tiles = []
    for f in picked:
        img = cv2.cvtColor(images[f], cv2.COLOR_RGB2BGR)
        x0, y0, x1, y1 = (int(v) for v in boxes[f])
        cv2.rectangle(img, (x0, y0), (x1, y1), (0, 0, 255), 2)
        for x, y in np.asarray(poses[f]["keypoints_2d"], float)[:, :2].astype(int):
            cv2.circle(img, (int(x), int(y)), 3, (0, 255, 0), -1)
        cv2.putText(img, str(f), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        tiles.append(cv2.resize(img, (640, int(640 * img.shape[0] / img.shape[1]))))
    while len(tiles) < 4:
        tiles.append(np.zeros_like(tiles[0]))
    from .imageio import imwrite
    imwrite(path, np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])]))


def run(video: str, out_dir: str, scene_path: str, stages: dict | None = None) -> dict:
    out_dir, scene_path = os.path.realpath(out_dir), os.path.realpath(scene_path)
    os.makedirs(out_dir, exist_ok=True)
    result = {"ok": False, "error": None, "motion": None, "warnings": [], "joint_error": {}, "timings_s": {},
              "total_s": None}
    start = time.monotonic()
    stages = dict(stages or {})
    try:
        if not (scene_path.lower().endswith(".json") and os.path.isfile(scene_path)):
            raise RuntimeError(f"scene.json not found: {scene_path}")
        with open(scene_path, encoding="utf-8") as fh:
            scene = json.load(fh)
        shot = [int(v) for v in scene["clip"]["shot"]]
        if not (len(shot) == 2 and 0 <= shot[0] <= shot[1] and shot[1] - shot[0] < MAX_SHOT_FRAMES):
            raise RuntimeError(f"scene.json has an impossible shot {shot}")
        keys = scene["camera"]["frames"]
        frames = list(range(shot[0], shot[1] + 1))
        stride = 2 if len(frames) * SECONDS_PER_FRAME > BUDGET_S else 1
        todo = frames[::stride] + ([frames[-1]] if (len(frames) - 1) % stride else [])
        if stride > 1:
            result["warnings"].append("half_rate")

        t = time.monotonic()
        images = (stages.get("frames") or _read_frames)(video, todo)
        height, width = next(iter(images.values())).shape[:2]
        K = _intrinsics(scene, height, width)
        result["timings_s"]["read"] = round(time.monotonic() - t, 1)

        # 1) who is the performer in each frame (and their keypoints, to check the result)
        t = time.monotonic()
        if "detector" in stages:
            detector, finder = stages["detector"], stages.get("keypoints")
        else:
            from . import models
            detector, finder = models.PersonDetector(), models.PoseFinder()
        boxes, missing = track({f: detector.people(images[f]) for f in todo if f in images})
        detected = {f: finder.find(images[f], boxes[f]) for f in boxes} if finder is not None else {}
        detector.close()
        del finder
        if "detector" not in stages:
            from . import models
            models._free()
        result["timings_s"]["detect"] = round(time.monotonic() - t, 1)
        if not boxes:
            raise RuntimeError("No person found in the shot: the performer must be visible")

        # 2) SAM 3D Body in each box
        t = time.monotonic()
        if "body" in stages:
            body = stages["body"]
        else:
            from . import models
            body = models.BodyModel(BACKBONE)
        try:
            body.load()
            rest_rots, rest_pos = body.rest()
            poses = {f: body.pose(images[f], boxes[f], K) for f in sorted(boxes)}
        finally:
            body.close()
        result["timings_s"]["pose"] = round(time.monotonic() - t, 1)

        # 3) bones and root in the scene, then over time
        corrections = mh.t_pose_corrections(rest_pos)
        sole = {j: float(rest_pos[mh.MHR_INDEX[j]][1]) for j in mh.FEET}  # joint height above the sole at rest
        joints_cam, rots, cams = {}, {}, {}
        for f, p in poses.items():
            C, cpos = mm.camera_at(keys, f)
            cams[f] = (C, cpos)
            rots[f] = mh.world_deltas(mh.to_humanoid(p["global_rots"], rest_rots), C, corrections)
            joints_cam[f] = np.asarray(p["joints"], float)

        scale = 1.0
        performer = scene.get("performer")
        if performer:
            f = min(poses, key=lambda g: abs(g - performer["frame"]))
            C, cpos = cams[f]
            root = mm.to_world(C, cpos, joints_cam[f][mh.MHR_INDEX["root"]])
            seen, wanted = np.linalg.norm(root[:2] - cpos[:2]), np.linalg.norm(np.asarray(performer["position"][:2]) - cpos[:2])
            if seen > 1e-6:
                scale = float(np.clip(wanted / seen, 0.5, 2.0))  # SAM 3D Body's depth in the scene's metres

        roots, lowest, standing = {}, {}, {}
        leg = scale * (float(rest_pos[mh.MHR_INDEX["root"]][1]) - min(sole.values()))
        for f, joints in joints_cam.items():
            C, cpos = cams[f]
            world = np.array([mm.to_world(C, cpos, scale * j) for j in joints])
            roots[f] = world[mh.MHR_INDEX["root"]]
            lowest[f] = min(world[mh.MHR_INDEX[j]][2] - scale * sole[j] for j in mh.FEET)
            standing[f] = roots[f][2] - lowest[f] >= STANDING * leg

        _fill_skipped(frames, poses, roots, rots)
        lost = [f for f in frames if f not in roots]
        if lost:
            result["warnings"].append("missing")
        first = roots[min(roots)]
        mask = np.array([f in lost for f in frames])
        root_arr = np.array([roots.get(f, first) for f in frames])
        rot_arr = np.array([rots.get(f, rots[min(rots)]) for f in frames])
        root_arr = mm.smooth(root_arr, mask, SMOOTH_WINDOW)
        rot_arr = mm.smooth_quaternions(rot_arr, mask, SMOOTH_WINDOW)
        # standing frames put their feet on the floor; sitting frames keep the nearest standing frame's offset
        seen = sorted(lowest)
        offsets = floor_offsets(np.array([lowest[f] for f in seen]), np.array([standing[f] for f in seen]))
        before = root_arr[:, 2].copy()
        root_arr = mm.ground(root_arr, np.interp(frames, seen, offsets), window=SMOOTH_WINDOW)
        floor_offset = before - root_arr[:, 2]

        for f, (kp, scores) in detected.items():
            ok = np.asarray(scores) > KEYPOINT_SCORE
            if ok.sum() >= 5:
                projected = np.asarray(poses[f]["keypoints_2d"], float)[COCO_FROM_MHR70, :2]
                result["joint_error"][f] = round(joint_error(projected[ok], np.asarray(kp)[ok, :2],
                                                             boxes[f][3] - boxes[f][1]), 3)

        motion = mm.build_motion(scene["clip"]["fps"], shot, frames, root_arr, rot_arr, lost,
                                 [w for w in result["warnings"]])
        motion["hip_height_m"] = round(leg, 4)  # lets an engine size its mannequin's legs to this motion
        # how far each frame's body was lowered onto the floor: an engine lowers the film camera by the same amount,
        # so the body keeps the framing SAM 3D Body saw (the scene camera's height drifts where the floor is unseen)
        for entry, off in zip(motion["frames"], floor_offset):
            entry["floor_offset"] = round(float(off), 4)
        problems = mm.validate_motion(motion)
        if problems:
            raise RuntimeError("motion.json is not valid: " + "; ".join(problems[:3]))
        path = os.path.join(out_dir, "motion.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(motion, fh)
        _overlay(os.path.join(out_dir, "motion_overlay.jpg"), images, boxes, poses)
        result.update(ok=True, motion=path)
    except Exception as e:
        if _is_access_error(e):
            result["error"] = access_message()
            result["warnings"].append("access")
        else:
            result["error"] = str(e)
            result["traceback"] = traceback.format_exc()
    result["total_s"] = round(time.monotonic() - start, 1)
    return result


def main() -> int:
    ap = argparse.ArgumentParser(prog="clappereal_scene.motion", description="Film clip -> motion.json (SAM 3D Body)")
    ap.add_argument("video")
    ap.add_argument("out_dir")
    ap.add_argument("--scene", help="scene.json of the same clip (default: <out_dir>/scene.json)")
    args = ap.parse_args()
    r = run(args.video, args.out_dir, args.scene or os.path.join(args.out_dir, "scene.json"))
    if not r["ok"]:
        print(f"ClappeReal: {r['error']}", file=sys.stderr)
        return 1
    print(f"ok {r['motion']} in {r['total_s']} s")
    for name in r["warnings"]:
        print(f"warning: {WARNINGS.get(name, name)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
