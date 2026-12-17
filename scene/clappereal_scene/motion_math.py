"""motion.json, version 1, and the pure math behind it: camera between analysed frames, smoothing, grounding.

Scene axes as in scene.json: x right, y forward, z up, metres. Camera space as OpenCV: x right, y down, z forward.
Quaternions are [w, x, y, z]. A bone's rotation is a world-space delta from the T-pose: bone_world = delta * rest_world.
"""
import numpy as np

BONES = ("Hips", "Spine", "Chest", "Neck", "Head",
         "LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand",
         "RightShoulder", "RightUpperArm", "RightLowerArm", "RightHand",
         "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftToes",
         "RightUpperLeg", "RightLowerLeg", "RightFoot", "RightToes")
AXES = "x right, y forward, z up; floor z=0; origin on the floor below the first camera"


# --- quaternions ---
def quat_from_matrix(R: np.ndarray) -> np.ndarray:
    R = np.asarray(R, float)
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1.0) * 2
        q = [0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s]
    else:
        i = int(np.argmax(np.diag(R)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(1.0 + R[i, i] - R[j, j] - R[k, k]) * 2
        q = np.zeros(4)
        q[0] = (R[k, j] - R[j, k]) / s
        q[1 + i] = 0.25 * s
        q[1 + j] = (R[j, i] + R[i, j]) / s
        q[1 + k] = (R[k, i] + R[i, k]) / s
    q = np.asarray(q, float)
    return q / np.linalg.norm(q)


def matrix_from_quat(q) -> np.ndarray:
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def slerp(a, b, t: float) -> np.ndarray:
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = float(np.dot(a, b))
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + t * (b - a)
        return q / np.linalg.norm(q)
    th = np.arccos(d)
    return (np.sin((1 - t) * th) * a + np.sin(t * th) * b) / np.sin(th)


# --- camera ---
def _rotation(key: dict) -> np.ndarray:
    """World-from-camera rotation; columns are the camera's x (right), y (down), z (forward) in the world."""
    f = np.asarray(key["forward"], float)
    f /= np.linalg.norm(f)
    up = np.asarray(key["up"], float)
    right = np.cross(f, up)
    right /= np.linalg.norm(right)
    down = np.cross(f, right)
    return np.column_stack([right, down, f])


def camera_at(frames: list[dict], frame: int) -> tuple[np.ndarray, np.ndarray]:
    """(R world-from-camera, position) at any frame: lerp and slerp between analysed frames, clamped outside."""
    keys = sorted(frames, key=lambda k: k["frame"])
    if frame <= keys[0]["frame"]:
        return _rotation(keys[0]), np.asarray(keys[0]["position"], float)
    if frame >= keys[-1]["frame"]:
        return _rotation(keys[-1]), np.asarray(keys[-1]["position"], float)
    for a, b in zip(keys, keys[1:]):
        if a["frame"] <= frame <= b["frame"]:
            t = (frame - a["frame"]) / (b["frame"] - a["frame"])
            q = slerp(quat_from_matrix(_rotation(a)), quat_from_matrix(_rotation(b)), t)
            p = (1 - t) * np.asarray(a["position"], float) + t * np.asarray(b["position"], float)
            return matrix_from_quat(q), p
    raise AssertionError("unreachable")


def to_world(R: np.ndarray, position: np.ndarray, p_cam) -> np.ndarray:
    return R @ np.asarray(p_cam, float) + position


# --- over time ---
def _fill(values: np.ndarray, missing: np.ndarray) -> np.ndarray:
    """Missing frames take the last seen value (before the first seen one: the first seen)."""
    out = np.array(values, float)
    seen = np.flatnonzero(~np.asarray(missing, bool))
    if len(seen) == 0:
        return out
    last = seen[0]
    for i in range(len(out)):
        if missing[i]:
            out[i] = out[last]
        else:
            last = i
    return out


def _moving_average(values: np.ndarray, window: int) -> np.ndarray:
    if window <= 1:
        return values
    half = window // 2
    padded = np.concatenate([np.repeat(values[:1], half, 0), values, np.repeat(values[-1:], half, 0)])
    kernel = np.ones(2 * half + 1) / (2 * half + 1)
    flat = padded.reshape(len(padded), -1)
    out = np.stack([np.convolve(flat[:, c], kernel, mode="valid") for c in range(flat.shape[1])], axis=1)
    return out.reshape(values.shape)


def smooth(values: np.ndarray, missing: np.ndarray, window: int) -> np.ndarray:
    """Centred moving average over frames; missing frames hold the last seen value."""
    return _moving_average(_fill(values, missing), window)


def smooth_quaternions(quats: np.ndarray, missing: np.ndarray, window: int) -> np.ndarray:
    """quats: frames x bones x 4. Sign-aligned to the previous frame, averaged, renormalised."""
    q = _fill(quats, missing)
    for i in range(1, len(q)):
        flip = np.sum(q[i] * q[i - 1], axis=-1) < 0
        q[i][flip] *= -1
    q = _moving_average(q, window)
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def ground(roots: np.ndarray, lowest_foot_z: np.ndarray, window: int = 5) -> np.ndarray:
    """Move each frame's root down (or up) so the lower foot is on the floor, the offset smoothed over frames."""
    offset = smooth(np.asarray(lowest_foot_z, float)[:, None], np.zeros(len(roots), bool), window)[:, 0]
    out = np.array(roots, float)
    out[:, 2] -= offset
    return out


# --- motion.json ---
def build_motion(fps: float, shot, frames, roots, rotations, missing, warnings) -> dict:
    return {"version": 1, "fps": float(fps), "shot": [int(shot[0]), int(shot[1])], "units": "m", "axes": AXES,
            "rest": "T-pose facing +y", "rotation_space": "world delta from rest, [w, x, y, z]",
            "bones": list(BONES),
            "frames": [{"frame": int(f), "root": [float(x) for x in r], "rotations": [[float(x) for x in q] for q in qs]}
                       for f, r, qs in zip(frames, np.asarray(roots), np.asarray(rotations))],
            "missing_frames": [int(f) for f in missing], "warnings": list(warnings)}


def validate_motion(m: dict) -> list[str]:
    errors = []
    if m.get("version") != 1:
        errors.append(f"version must be 1, got {m.get('version')!r}")
    if m.get("bones") != list(BONES):
        errors.append("bones must be the 21 humanoid bones in order")
    start, end = m.get("shot", [0, -1])
    for f in m.get("frames", []):
        n = f.get("frame")
        if not (isinstance(n, int) and start <= n <= end):
            errors.append(f"frame {n}: outside the shot {start}-{end}")
        if len(f.get("root", [])) != 3:
            errors.append(f"frame {n}: root must be 3 numbers")
        rots = f.get("rotations", [])
        if len(rots) != len(BONES):
            errors.append(f"frame {n}: {len(rots)} rotations, expected {len(BONES)}")
        elif any(len(q) != 4 or abs(np.linalg.norm(q) - 1) > 1e-3 for q in rots):
            errors.append(f"frame {n}: rotations must be unit quaternions [w, x, y, z]")
    return errors
