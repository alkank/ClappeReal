"""Stage 1: video -> scene.json (+ points.ply, overlay.jpg, result.json)."""
import json
import os
import time
import traceback

import numpy as np
import open3d as o3d

from . import shots
from .checks import outside_picture, score_parts
from .geometry import camera_in_world, world_alignment
from .imageio import imwrite
from .labels import FURNITURE, OPENINGS
from .objects import Detection, merge_detections, object_parts
from .overlay import draw
from .scene_file import build_scene, write_scene
from .walls import fit_walls, floor_part, near_face, opening_part, wall_axis


def _cloud(points: np.ndarray, voxel: float) -> o3d.geometry.PointCloud:
    return o3d.geometry.PointCloud(o3d.utility.Vector3dVector(points.astype(np.float64))).voxel_down_sample(voxel)


def _with_normals(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    pcd = _cloud(points, 0.03)
    pcd.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=0.1, max_nn=30))
    return np.asarray(pcd.points), np.asarray(pcd.normals)


def _clean(points: np.ndarray) -> np.ndarray:
    """Drop stray depth (mask edges bleed into the background)."""
    if len(points) < 30:
        return points
    pcd = _cloud(points, 0.02)
    if len(pcd.points) >= 30:
        pcd, _ = pcd.remove_statistical_outlier(20, 1.5)
    return np.asarray(pcd.points)


MIN_FRAMES = 2  # an object or opening seen in a single frame is too likely a misdetection


def _wall_support(points: np.ndarray, normals: np.ndarray, wall) -> np.ndarray:
    k, other = wall_axis(wall), 1 - wall_axis(wall)
    half = wall.size[other] / 2
    keep = (np.abs(normals[:, 2]) < 0.2) & (np.abs(points[:, k] - near_face(wall)) < 0.15) \
        & (np.abs(points[:, other] - wall.center[other]) < half)
    return points[keep]


def _masks_for(part, found: list[tuple[Detection, np.ndarray]]) -> dict:
    """Per frame, the mask of the same-label detection nearest the part (within 1 m in plan)."""
    best = {}
    for det, mask in found:
        if det.label != part.label:
            continue
        dist = float(np.linalg.norm(np.median(det.points, 0)[:2] - part.center[:2]))
        if dist < 1.0 and dist < best.get(det.frame, (np.inf, None))[0]:
            best[det.frame] = (dist, mask)
    return {f: m for f, (_, m) in best.items()}


def _stages(stages: dict | None):
    stages = stages or {}
    if "reconstruct" in stages and "segmenter" in stages:
        return stages["reconstruct"], stages["segmenter"]
    from . import models  # GPU imports only when real models are used
    return stages.get("reconstruct", models.reconstruct), stages.get("segmenter", models.Segmenter)


def _write_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)


def run(video: str, out_dir: str, frames: int = 12, stages: dict | None = None) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    result = {"ok": False, "error": None, "scene": None, "timings_s": {}, "total_s": None, "flagged": []}
    start = last = time.monotonic()

    def lap(name):
        nonlocal last
        now = time.monotonic()
        result["timings_s"][name] = round(now - last, 1)
        last = now

    try:
        reconstruct, make_segmenter = _stages(stages)
        fps, _, size_hw = shots.video_info(video)
        if not fps or fps <= 0:
            raise ValueError("The video's frame rate could not be read; re-encode it (for example to H.264 MP4)")
        diffs = shots.frame_differences(video)
        count = len(diffs) + 1  # decoded frames: the container's count can be off by a few
        shot = shots.longest_shot(shots.find_cuts(diffs), len(diffs) + 1)
        picks = shots.pick_frames(shot[0], shot[1], frames)
        images = shots.read_frames(video, picks)
        lap("shot")

        views = reconstruct(images)
        lap("reconstruct")

        cloud = np.concatenate([v["pts"][v["mask"]] for v in views])
        P, N = _with_normals(cloud)
        a = world_alignment(P, N, np.asarray(views[0]["cam2world"])[:3, 3])
        cameras = [camera_in_world(v["cam2world"], v["K"], v["mask"].shape, f, a) for v, f in zip(views, picks)]
        Pw, Nw = a.apply(P), N @ a.R.T
        result["alignment"] = {"R": a.R.tolist(), "t": a.t.tolist()}  # reconstruction -> world, for combined.py
        lap("align")

        walls = fit_walls(Pw, Nw, cameras)
        floor = floor_part(Pw, walls)
        support = {"floor": Pw[np.abs(Pw[:, 2]) < 0.05]}
        support.update({w.name: _wall_support(Pw, Nw, w) for w in walls})
        lap("walls")

        segmenter = make_segmenter()
        furniture, openings = [], []
        occluders = {f: outside_picture(v["image"]) for v, f in zip(views, picks)}
        for v, f in zip(views, picks):
            world = a.apply(v["pts"].reshape(-1, 3)).reshape(v["pts"].shape)
            for label, score, mask in segmenter.find(v["image"], FURNITURE + OPENINGS):
                if label == "person":
                    occluders[f] = occluders[f] | mask
                    continue
                pts = _clean(world[mask & v["mask"]])
                if len(pts) == 0:
                    continue
                det = (Detection(label, score, f, pts), mask)
                (openings if label in OPENINGS else furniture).append(det)
        camera_y = float(cameras[0].position[1])
        objects = object_parts(merge_detections([d for d, _ in furniture], min_frames=MIN_FRAMES), camera_y, walls)
        holes, count_by_label = [], {}
        for o in merge_detections([d for d, _ in openings], min_frames=MIN_FRAMES):
            part = opening_part(o["points"], o["label"], count_by_label.get(o["label"], 0), walls)
            if part is not None:
                count_by_label[o["label"]] = count_by_label.get(o["label"], 0) + 1
                part.seen_in_frames = len(o["frames"])
                holes.append(part)
        parts = [floor] + walls + holes + objects
        lap("objects")

        masks = {p.name: _masks_for(p, furniture + openings) for p in holes + objects}
        scores = score_parts(parts, masks, cameras, support, occluders)
        result["flagged"] = [n for n, s in scores.items() if not s["pass"]]
        lap("checks")

        clip = {"video": os.path.abspath(video).replace("\\", "/"), "fps": fps, "frame_count": count,
                "size": list(size_hw), "frames_used": picks, "shot": list(shot)}
        scene_path = os.path.join(out_dir, "scene.json")
        write_scene(scene_path, build_scene(clip, parts, cameras, {"floor_found": True, "parts": scores}))
        o3d.io.write_point_cloud(os.path.join(out_dir, "points.ply"), _cloud(Pw, 0.02))
        imwrite(os.path.join(out_dir, "overlay.jpg"), draw(images, cameras, parts))
        lap("write")
        result.update(ok=True, scene=scene_path.replace("\\", "/"))
    except Exception as e:  # reported in result.json, which run-sequence1.ps1 reads
        result["error"] = str(e)
        result["traceback"] = traceback.format_exc()
    result["total_s"] = round(time.monotonic() - start, 1)
    _write_json(os.path.join(out_dir, "result.json"), result)
    return result
