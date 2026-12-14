"""Alignment score: does each part sit on what the film camera saw?

Objects and openings: IoU of the box's projected silhouette with the part's mask, median over frames (pass >= 0.5).
Floor and walls: median distance of the plane's supporting points to the box face (pass <= 0.05 m).
"""
import cv2
import numpy as np

from .geometry import CameraPose
from .walls import Part, near_face

MIN_IOU = 0.5
MAX_RESIDUAL_M = 0.05


def project(points: np.ndarray, cam: CameraPose) -> tuple[np.ndarray, np.ndarray]:
    pc = (np.atleast_2d(points) - cam.position) @ cam.rotation  # world -> camera
    front = pc[:, 2] > 0.05
    z = np.where(front, pc[:, 2], 1.0)
    uv = np.c_[cam.fx * pc[:, 0] / z + cam.cx, cam.fy * pc[:, 1] / z + cam.cy]
    return uv, front


def corners(part: Part) -> np.ndarray:
    a = np.radians(part.yaw_deg)
    rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    signs = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    return (signs * part.size / 2) @ rz.T + part.center


def box_silhouette(part: Part, cam: CameraPose) -> np.ndarray:
    out = np.zeros((cam.height, cam.width), np.uint8)
    uv, front = project(corners(part), cam)
    if front.all():
        hull = cv2.convexHull(np.round(uv).astype(np.int32))
        cv2.fillConvexPoly(out, hull, 1)
    return out.astype(bool)


def outside_picture(image: np.ndarray, dark: float = 12.0) -> np.ndarray:
    """Letterbox bars: runs of near-black rows touching the top or bottom edge. Nothing can be masked there."""
    rows = np.median(image.reshape(image.shape[0], -1), 1) < dark  # median: a watermark does not count
    out = np.zeros(image.shape[:2], bool)
    top = int(np.argmin(rows)) if not rows.all() else len(rows)
    bottom = int(np.argmin(rows[::-1])) if not rows.all() else 0
    out[:top] = True
    if bottom:
        out[-bottom:] = True
    return out


def outline(mask: np.ndarray) -> np.ndarray:
    """The filled convex outline of a mask. Furniture is open (gaps between legs) while its box is solid:
    the question is whether the box sits on the piece, so the gaps count as the piece."""
    out = np.zeros(mask.shape, np.uint8)
    pts = np.argwhere(mask)
    if len(pts) >= 3:
        cv2.fillConvexPoly(out, cv2.convexHull(pts[:, ::-1].astype(np.int32)), 1)
    return out.astype(bool) | mask


def iou(a: np.ndarray, b: np.ndarray, ignore: np.ndarray | None = None) -> float:
    """ignore: pixels hidden by something in front (a person); they count for neither mask."""
    if ignore is not None:
        a, b = a & ~ignore, b & ~ignore
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 0.0


def plane_residual(points: np.ndarray, part: Part) -> float:
    if part.kind == "floor":
        return float(np.median(np.abs(points[:, 2] - (part.center[2] + part.size[2] / 2))))
    k = 1 if part.size[0] >= part.size[1] else 0
    return float(np.median(np.abs(points[:, k] - near_face(part))))


def score_parts(parts: list[Part], masks: dict, cameras: list[CameraPose], support: dict,
                occluders: dict | None = None) -> dict:
    """occluders: frame -> mask of things in front (people), left out of the IoU."""
    occluders = occluders or {}
    by_frame = {c.frame: c for c in cameras}
    out = {}
    for p in parts:
        if p.kind in ("floor", "wall"):
            pts = support.get(p.name)
            score = plane_residual(pts, p) if pts is not None and len(pts) else None
            out[p.name] = {"score": score, "metric": "residual_m", "pass": score is not None and score <= MAX_RESIDUAL_M}
        else:
            ious = [iou(box_silhouette(p, by_frame[f]), outline(m) if p.kind == "object" else m, occluders.get(f)) for f, m in masks.get(p.name, {}).items() if f in by_frame]
            score = float(np.median(ious)) if ious else None
            out[p.name] = {"score": score, "metric": "iou", "pass": score is not None and score >= MIN_IOU}
    return out
