"""Where the performer stands in the scene's world: the floor point under them and the way they face."""
import numpy as np

from .character import KEYPOINTS

_I = {n: KEYPOINTS.index(n) for n in ("left_ankle", "right_ankle", "left_hip", "right_hip",
                                      "left_shoulder", "right_shoulder")}


def _joints(kp, names: tuple, R, t):
    """The named joints in the world, or None when one is missing."""
    if kp is None:
        return None
    kp = np.asarray(kp, float)
    if any(np.isnan(kp[_I[n]]).any() for n in names):
        return None
    return [kp[_I[n]] @ R.T + t for n in names]


def _facing(keypoints_3d: list, R, t) -> list | None:
    """up x (right - left), flat: the median over all frames of the shoulders' direction, else the hips'.

    A pair's depth is the noisy part of the reconstruction; the shoulders are twice as far apart as the hips, so
    their direction errs half as much, and the median drops the frames where it still went wrong.
    """
    for pair in (("left_shoulder", "right_shoulder"), ("left_hip", "right_hip")):
        dirs = []
        for kp in keypoints_3d:
            j = _joints(kp, pair, R, t)
            if j is None:
                continue
            v = np.cross([0.0, 0.0, 1.0], j[1] - j[0])[:2]
            if np.linalg.norm(v) > 1e-6:
                dirs.append(v / np.linalg.norm(v))
        if dirs:
            m = np.median(np.array(dirs), axis=0)
            if np.linalg.norm(m) > 1e-6:
                m = m / np.linalg.norm(m)
                return [float(m[0]), float(m[1]), 0.0]
    return None


JUMP_M = 0.75  # farther than a walk covers between two analysed frames (about half a second apart)


def track(keypoints_3d: list, frames_used: list[int], R, t) -> list[dict]:
    """The shoulders' midpoint in every analysed frame that shows both shoulders, in the world: where the performer
    stands and how high, so a performer sitting on a bench is not put on the floor.

    The shoulders, not the ankles or hips: they stay in frame when the performer walks up to the camera (Seraph is
    waist-up from frame 67 on), so the track does not switch joints halfway. A point farther than JUMP_M from both
    neighbours, which sit closer to each other, is a lifted shoulder that landed on something behind the performer:
    it is replaced by the neighbours' midpoint.
    """
    R, t = np.asarray(R, float), np.asarray(t, float)
    frames, points = [], []
    for kp, frame in zip(keypoints_3d, frames_used):
        j = _joints(kp, ("left_shoulder", "right_shoulder"), R, t)
        if j is not None:
            frames.append(int(frame))
            points.append((j[0] + j[1]) / 2)
    fixed = [p.copy() for p in points]
    for i in range(1, len(points) - 1):
        a, p, b = points[i - 1], points[i], points[i + 1]
        apart = np.linalg.norm((a - b)[:2])
        if min(np.linalg.norm((p - a)[:2]), np.linalg.norm((p - b)[:2])) > max(JUMP_M, apart):
            fixed[i] = (a + b) / 2
    return [{"frame": f, "position": [float(c) for c in p]} for f, p in zip(frames, fixed)]


def locate(keypoints_3d: list, frames_used: list[int], R: list, t: list) -> dict | None:
    """position: the first analysed frame with both ankles, their midpoint dropped to the floor (z = 0); in a
    waist-up shot that never shows them, the first frame with both hips, their midpoint dropped to the floor.
    facing: see _facing. track: see track. Points are mapped to the world with p @ R.T + t. None when either is not found.
    """
    R, t = np.asarray(R, float), np.asarray(t, float)
    facing = _facing(keypoints_3d, R, t)
    if facing is None:
        return None
    for pair in (("left_ankle", "right_ankle"), ("left_hip", "right_hip")):
        for kp, frame in zip(keypoints_3d, frames_used):
            j = _joints(kp, pair, R, t)
            if j is not None:
                feet = (j[0] + j[1]) / 2
                return {"frame": int(frame), "position": [float(feet[0]), float(feet[1]), 0.0], "facing": facing,
                        "track": track(keypoints_3d, frames_used, R, t)}
    return None
