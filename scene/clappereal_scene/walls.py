"""Walls, the floor part and openings, from points in the world frame (x right, y forward, z up, metres)."""
from dataclasses import dataclass, field

import numpy as np

from .geometry import CameraPose, ransac_plane

WALL_THICKNESS = 0.1
FLOOR_THICKNESS = 0.02
OPENING_THICKNESS = 0.05
MIN_PART_SIZE = 0.05  # a box thinner than this on any axis is a misdetection, not a part
MERGE_DISTANCE = 0.5  # parallel planes closer than this are one wall


@dataclass
class Part:
    name: str
    kind: str  # floor | wall | opening | object
    label: str
    center: np.ndarray
    size: np.ndarray
    yaw_deg: float = 0.0
    seen_in_frames: int = 0
    estimated: list[str] = field(default_factory=list)


def wall_axis(wall: Part) -> int:
    """Index of the wall's thin axis: 1 for a wall running along x, 0 for one running along y."""
    return 1 if wall.size[0] >= wall.size[1] else 0


def near_face(wall: Part) -> float:
    """Coordinate of the face toward the origin (the cameras) along the wall's thin axis."""
    k = wall_axis(wall)
    return float(wall.center[k] - np.sign(wall.center[k]) * wall.size[k] / 2)


def fit_walls(points: np.ndarray, normals: np.ndarray, cameras: list[CameraPose],
              max_walls: int = 3, min_share: float = 0.05) -> list[Part]:
    V = points[np.abs(normals[:, 2]) < 0.2]
    remaining, found = V, []  # found: [thin axis, support points]
    for _ in range(max_walls * 3):  # rejected and merged planes use up tries too
        if len(found) == max_walls or len(remaining) < 100:
            break
        n, _, inl = ransac_plane(remaining, 0.05)
        if inl.sum() < min_share * len(V):
            break
        support, remaining = remaining[inl], remaining[~inl]
        k = 1 if abs(n[1]) >= abs(n[0]) else 0  # thin axis
        if np.degrees(np.arccos(min(1.0, abs(n[k])))) > 10:
            continue  # not aligned with the room
        at = float(np.median(support[:, k]))
        point = np.median(support, 0)
        if not all(np.dot(point - c.position, c.forward) > 0.3 for c in cameras):
            continue  # behind or beside a camera: never place geometry there
        same = [f for f in found if f[0] == k and abs(np.median(f[1][:, k]) - at) < MERGE_DISTANCE]
        if same:  # another depth layer of a wall we already have (monocular depth is noisy)
            same[0][1] = np.vstack([same[0][1], support])
        else:
            found.append([k, support])
    walls = []
    for k, support in found:
        at = float(np.median(support[:, k]))
        other = 1 - k
        lo, hi = np.percentile(support[:, other], [1, 99])
        height = float(np.percentile(support[:, 2], 99))
        side = np.sign(at - cameras[0].position[k]) or 1.0
        center, size = np.zeros(3), np.zeros(3)
        center[k], size[k] = at + side * WALL_THICKNESS / 2, WALL_THICKNESS
        center[other], size[other] = (lo + hi) / 2, hi - lo
        center[2], size[2] = height / 2, height
        name = "wall_back" if k == 1 else ("wall_right" if side > 0 else "wall_left")
        if any(w.name == name for w in walls):
            name = f"{name}_{len(walls)}"
        walls.append(Part(name, "wall", "wall", center, size))
    return walls


def floor_part(points: np.ndarray, walls: list[Part]) -> Part:
    f = points[np.abs(points[:, 2]) < 0.05]
    x0, x1 = np.percentile(f[:, 0], [1, 99])
    y0, y1 = np.percentile(f[:, 1], [1, 99])
    for w in walls:
        if w.name.startswith("wall_back") and near_face(w) > y0:  # a back wall in front of the floor is a misfit
            y1 = min(y1, near_face(w))
    return Part("floor", "floor", "floor", np.array([(x0 + x1) / 2, (y0 + y1) / 2, -FLOOR_THICKNESS / 2]),
                np.array([x1 - x0, y1 - y0, FLOOR_THICKNESS]))


def opening_part(points: np.ndarray, label: str, index: int, walls: list[Part]) -> Part | None:
    m = np.median(points, 0)
    best = min(walls, key=lambda w: abs(m[wall_axis(w)] - near_face(w)), default=None)
    if best is None or abs(m[wall_axis(best)] - near_face(best)) > 0.3:
        return None
    k = wall_axis(best)
    lo, hi = np.percentile(points, 6, 0), np.percentile(points, 94, 0)
    center, size = (lo + hi) / 2, hi - lo
    center[k], size[k] = near_face(best), OPENING_THICKNESS
    if size.min() < MIN_PART_SIZE:
        return None  # seen edge-on: no width to cut
    return Part(f"{label}_{index}", "opening", label, center, size)
