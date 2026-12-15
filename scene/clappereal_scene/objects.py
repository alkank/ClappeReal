"""Furniture: merge per-frame detections into objects, fit a box to what was seen, complete it within limits."""
from dataclasses import dataclass

import numpy as np

from .walls import MIN_PART_SIZE, Part, near_face

MIN_DEPTH = {"table": 0.6, "bench": 0.35, "chair": 0.4, "stool": 0.3}
DEFAULT_MIN_DEPTH = 0.3


@dataclass
class Detection:
    label: str
    score: float
    frame: int
    points: np.ndarray  # world frame


def merge_detections(dets: list[Detection], radius: float = 1.0, min_points: int = 30, min_frames: int = 1) -> list[dict]:
    """Same-label detections within radius (plan view) become one object. Objects with fewer than min_points
    points or seen in fewer than min_frames frames are dropped."""
    objects = []
    for d in sorted(dets, key=lambda d: -d.score):
        c = np.median(d.points, 0)
        for o in objects:
            if o["label"] == d.label and np.linalg.norm(o["center"][:2] - c[:2]) < radius:
                o["points"] = np.vstack([o["points"], d.points])
                o["frames"].add(d.frame)
                o["center"] = np.median(o["points"], 0)
                break
        else:
            objects.append({"label": d.label, "points": d.points, "frames": {d.frame}, "center": c})
    return [{k: o[k] for k in ("label", "points", "frames")} for o in objects
            if len(o["points"]) >= min_points and len(o["frames"]) >= min_frames]

TOP_BAND = 0.15  # the top surface: the highest 15% of the object's height
TOP_MARGIN = 0.05  # m allowed in front of the top's front edge


def seen_box(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """6/94 percentile box. x/y come from points above a quarter of the height (at the bottom of the mask depth
    bleeds into the floor), and the front face stops at the top's front edge."""
    lo, hi = np.percentile(points, 6, 0), np.percentile(points, 94, 0)
    upper = points[points[:, 2] > lo[2] + 0.25 * (hi[2] - lo[2])]
    if len(upper) >= 10:
        lo[:2], hi[:2] = np.percentile(upper[:, :2], 6, 0), np.percentile(upper[:, :2], 94, 0)
    # Nothing of a piece of furniture stands in front of its top's front edge (legs are under it), so the
    # depth that bleeds forward along thin legs is cut there.
    top = points[points[:, 2] > hi[2] - TOP_BAND * (hi[2] - lo[2])]
    if len(top) >= 10:
        lo[1] = max(lo[1], float(np.percentile(top[:, 1], 6)) - TOP_MARGIN)
    return lo, hi


def complete_box(lo, hi, label: str, camera_y: float, walls: list[Part]):
    """Returns (lo, hi, estimated). Seen faces never move inward; completions never pass the back wall."""
    lo, hi, est = np.array(lo, float), np.array(hi, float), []
    if lo[2] > 0.02:
        lo[2] = 0.0
        est.append("down to floor")
    need = MIN_DEPTH.get(label, DEFAULT_MIN_DEPTH)
    if hi[1] - lo[1] < need:
        if (lo[1] + hi[1]) / 2 >= camera_y:  # extend away from the camera
            limit = min([near_face(w) for w in walls if w.name.startswith("wall_back")], default=np.inf)
            hi[1] = max(hi[1], min(lo[1] + need, limit))
        else:
            lo[1] = hi[1] - need
        got = round(float(hi[1] - lo[1]), 2)
        est.append(f"depth to {need} m" if got >= need - 1e-6 else f"depth to {got} m (wall behind)")
    return lo, hi, est


def object_parts(objects: list[dict], camera_y: float, walls: list[Part]) -> list[Part]:
    parts, count = [], {}
    for o in objects:
        lo, hi, est = complete_box(*seen_box(o["points"]), o["label"], camera_y, walls)
        if (hi - lo).min() < MIN_PART_SIZE:
            continue  # flat or edge-on: a misdetection, not furniture
        i = count[o["label"]] = count.get(o["label"], -1) + 1
        parts.append(Part(f"{o['label']}_{i}", "object", o["label"], (lo + hi) / 2, hi - lo,
                          seen_in_frames=len(o["frames"]), estimated=est))
    return parts
