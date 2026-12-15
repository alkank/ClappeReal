"""Where the performer stands in the scene's world: the floor point under them and the way they face."""
import numpy as np

from .character import KEYPOINTS

_I = {n: KEYPOINTS.index(n) for n in ("left_ankle", "right_ankle", "left_hip", "right_hip")}


def _place(kp, R, t, feet_from: tuple) -> dict | None:
    """position (the midpoint of feet_from, dropped to z = 0) and facing (up x (right hip - left hip), flat), or
    None when a needed joint is missing."""
    if kp is None:
        return None
    kp = np.asarray(kp, float)
    names = set(feet_from) | {"left_hip", "right_hip"}
    if any(np.isnan(kp[_I[n]]).any() for n in names):
        return None
    w = {n: kp[_I[n]] @ R.T + t for n in names}
    feet = sum(w[n] for n in feet_from) / len(feet_from)
    facing = np.cross([0.0, 0.0, 1.0], w["right_hip"] - w["left_hip"])
    facing[2] = 0.0
    length = np.linalg.norm(facing)
    if length < 1e-6:
        return None
    return {"position": [float(feet[0]), float(feet[1]), 0.0], "facing": [float(v) for v in facing / length]}


def locate(keypoints_3d: list, frames_used: list[int], R: list, t: list) -> dict | None:
    """The first analysed frame with both ankles and both hips, mapped to the world (p @ R.T + t); in a waist-up
    shot that never shows the ankles, the first frame with both hips, the hips' midpoint dropped to the floor.

    position in metres on the floor (z = 0); facing flattened and normalised. None when no frame has both hips.
    """
    R, t = np.asarray(R, float), np.asarray(t, float)
    for feet_from in (("left_ankle", "right_ankle"), ("left_hip", "right_hip")):
        for kp, frame in zip(keypoints_3d, frames_used):
            placed = _place(kp, R, t, feet_from)
            if placed:
                return {"frame": int(frame), **placed}
    return None
