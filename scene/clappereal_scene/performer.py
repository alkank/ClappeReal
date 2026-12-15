"""Where the performer stands in the scene's world: the floor point under their ankles and the way they face."""
import numpy as np

from .character import KEYPOINTS

NEEDED = ("left_ankle", "right_ankle", "left_hip", "right_hip")
_I = {n: KEYPOINTS.index(n) for n in NEEDED}


def locate(keypoints_3d: list, frames_used: list[int], R: list, t: list) -> dict | None:
    """The first analysed frame with both ankles and both hips, mapped to the world (p @ R.T + t).

    position: the ankles' midpoint dropped to the floor (z = 0), in metres. facing: up x (right hip - left hip),
    flattened to the floor and normalised. None when no frame has all four joints.
    """
    R, t = np.asarray(R, float), np.asarray(t, float)
    for kp, frame in zip(keypoints_3d, frames_used):
        if kp is None:
            continue
        kp = np.asarray(kp, float)
        joints = {n: kp[i] for n, i in _I.items()}
        if any(np.isnan(v).any() for v in joints.values()):
            continue
        w = {n: v @ R.T + t for n, v in joints.items()}
        feet = (w["left_ankle"] + w["right_ankle"]) / 2
        facing = np.cross([0.0, 0.0, 1.0], w["right_hip"] - w["left_hip"])
        facing[2] = 0.0
        length = np.linalg.norm(facing)
        if length < 1e-6:
            continue
        return {"frame": int(frame), "position": [float(feet[0]), float(feet[1]), 0.0],
                "facing": [float(v) for v in facing / length]}
    return None
