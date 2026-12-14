"""World frame: floor at z = 0, z up, main wall along x, origin on the floor below the first camera.

Input points are in the first camera's OpenCV frame (x right, y down, z forward), as MapAnything gives them.
"""
from dataclasses import dataclass

import numpy as np


class NoFloorError(RuntimeError):
    pass


NO_FLOOR = "No floor found: the floor must be visible in the clip"


def _fit_plane(points: np.ndarray) -> tuple[np.ndarray, float]:
    c = points.mean(0)
    n = np.linalg.svd(points - c, full_matrices=False)[2][-1]
    return n, -float(n @ c)


def floor_plane(points: np.ndarray, normals: np.ndarray) -> tuple[np.ndarray, float]:
    """Unit normal pointing up (n_y < 0) and d with n.p + d = 0, for the lowest dense horizontal layer."""
    H = points[np.abs(normals[:, 1]) > 0.9]
    if len(H) < 300:
        raise NoFloorError(NO_FLOOR)
    y = H[:, 1]
    edges = np.arange(y.min(), y.max() + 0.05, 0.05)
    if len(edges) < 2:
        edges = np.array([y.min(), y.min() + 0.05])
    hist, edges = np.histogram(y, bins=edges)
    dense = [i for i in range(len(hist)) if hist[i] >= max(150, 0.02 * len(H))]
    if not dense:
        raise NoFloorError(NO_FLOOR)
    i = max(dense)  # largest y = lowest, since y points down
    layer = H[(y >= edges[i] - 0.05) & (y < edges[i + 1] + 0.05)]
    n, d = _fit_plane(layer)
    if n[1] > 0:
        n, d = -n, -d
    return n, d


def ransac_plane(points: np.ndarray, threshold: float, iterations: int = 2000, seed: int = 0):
    """(unit normal, d, inlier mask) of the plane with most points within threshold; refit on its inliers."""
    rng = np.random.default_rng(seed)
    sample = points if len(points) <= 20000 else points[rng.choice(len(points), 20000, replace=False)]
    best, best_count = None, -1
    for _ in range(iterations):
        p = sample[rng.choice(len(sample), 3, replace=False)]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        k = np.linalg.norm(n)
        if k < 1e-9:
            continue
        n /= k
        count = int((np.abs(sample @ n - n @ p[0]) < threshold).sum())
        if count > best_count:
            best, best_count = (n, -float(n @ p[0])), count
    if best is None:
        raise ValueError("No plane: points are degenerate")
    n, d = best
    inliers = np.abs(points @ n + d) < threshold
    n, d = _fit_plane(points[inliers])
    return n, d, np.abs(points @ n + d) < threshold


def _rot_z(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


@dataclass
class Alignment:
    R: np.ndarray
    t: np.ndarray

    def apply(self, p: np.ndarray) -> np.ndarray:
        return p @ self.R.T + self.t


def world_alignment(points: np.ndarray, normals: np.ndarray, first_camera_center: np.ndarray) -> Alignment:
    n, d = floor_plane(points, normals)
    z = n
    x = np.cross([0.0, 0.0, 1.0], z)
    if np.linalg.norm(x) < 1e-6:
        x = np.array([1.0, 0.0, 0.0])
    x /= np.linalg.norm(x)
    R = np.stack([x, np.cross(z, x), z])
    t = np.array([0.0, 0.0, d])

    vertical = np.abs(normals @ z) < 0.2
    if vertical.sum() > 500:
        wn, _, _ = ransac_plane(points[vertical] @ R.T + t, 0.05)
        Rz = _rot_z(np.arctan2(wn[0], wn[1]))  # turns the wall normal onto +y
        R = Rz @ R
        if (R @ [0.0, 0.0, 1.0])[1] < 0:  # keep the camera looking toward +y
            R = _rot_z(np.pi) @ R
    cam = R @ first_camera_center + t
    t = t - np.array([cam[0], cam[1], 0.0])
    return Alignment(R, t)


@dataclass
class CameraPose:
    frame: int
    position: np.ndarray
    rotation: np.ndarray  # world_from_cam, OpenCV camera axes
    fx: float
    fy: float
    cx: float
    cy: float
    width: int
    height: int

    @property
    def forward(self) -> np.ndarray:
        return self.rotation @ np.array([0.0, 0.0, 1.0])

    @property
    def up(self) -> np.ndarray:
        return self.rotation @ np.array([0.0, -1.0, 0.0])


def camera_in_world(cam2world: np.ndarray, K: np.ndarray, size_hw: tuple[int, int], frame: int, a: Alignment) -> CameraPose:
    T = np.asarray(cam2world, dtype=float)
    K = np.asarray(K, dtype=float)
    return CameraPose(frame=int(frame), position=a.apply(T[:3, 3][None])[0], rotation=a.R @ T[:3, :3],
                      fx=float(K[0, 0]), fy=float(K[1, 1]), cx=float(K[0, 2]), cy=float(K[1, 2]),
                      width=int(size_hw[1]), height=int(size_hw[0]))
