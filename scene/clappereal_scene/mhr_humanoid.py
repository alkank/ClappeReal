"""SAM 3D Body's MHR skeleton (127 joints) to the 21 humanoid bones of motion.json.

MHR axes: +X the character's left, +Y up, +Z the character's front. SAM 3D Body gives joint positions in the OpenCV
camera frame (MHR with y and z negated) and joint global rotations in MHR's frame. MHR's rest pose is an A-pose; the
humanoid rest is a T-pose facing scene +y, so each bone gets a swing that levels its rest direction.
"""
import numpy as np

from .motion_math import BONES, matrix_from_quat, quat_from_matrix

JOINT_COUNT = 127
MHR_INDEX = {"root": 1, "c_spine0": 34, "c_spine2": 36, "c_neck": 110, "c_head": 113,
             "l_clavicle": 74, "l_uparm": 75, "l_lowarm": 76, "l_wrist": 78, "l_middle1": 88,
             "r_clavicle": 38, "r_uparm": 39, "r_lowarm": 40, "r_wrist": 42, "r_middle1": 52,
             "l_upleg": 2, "l_lowleg": 3, "l_foot": 4, "l_ball": 8,
             "r_upleg": 18, "r_lowleg": 19, "r_foot": 20, "r_ball": 24}

# bone: (MHR joint, child joint for the bone's direction or None, T-pose direction in MHR axes or None)
_LEFT, _RIGHT, _UP, _DOWN = (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)
BONE_MAP = {
    "Hips": ("root", None, None), "Spine": ("c_spine0", "c_spine2", _UP), "Chest": ("c_spine2", "c_neck", _UP),
    "Neck": ("c_neck", "c_head", _UP), "Head": ("c_head", None, None),
    "LeftShoulder": ("l_clavicle", "l_uparm", _LEFT), "LeftUpperArm": ("l_uparm", "l_lowarm", _LEFT),
    "LeftLowerArm": ("l_lowarm", "l_wrist", _LEFT), "LeftHand": ("l_wrist", "l_middle1", _LEFT),
    "RightShoulder": ("r_clavicle", "r_uparm", _RIGHT), "RightUpperArm": ("r_uparm", "r_lowarm", _RIGHT),
    "RightLowerArm": ("r_lowarm", "r_wrist", _RIGHT), "RightHand": ("r_wrist", "r_middle1", _RIGHT),
    "LeftUpperLeg": ("l_upleg", "l_lowleg", _DOWN), "LeftLowerLeg": ("l_lowleg", "l_foot", _DOWN),
    "LeftFoot": ("l_foot", None, None), "LeftToes": ("l_ball", None, None),
    "RightUpperLeg": ("r_upleg", "r_lowleg", _DOWN), "RightLowerLeg": ("r_lowleg", "r_foot", _DOWN),
    "RightFoot": ("r_foot", None, None), "RightToes": ("r_ball", None, None),
}
FEET = ("l_foot", "l_ball", "r_foot", "r_ball")

FLIP = np.diag([1.0, -1.0, -1.0])  # MHR -> OpenCV camera (a half turn about x)
# MHR axes -> scene axes for the canonical rest: MHR +X (left) = scene -x, +Y (up) = scene +z, +Z (front) = scene +y
SCENE_FROM_MHR = np.array([[-1.0, 0, 0], [0, 0, 1], [0, 1, 0]])


def to_humanoid(mhr_global_rotations: np.ndarray, rest_global: np.ndarray) -> np.ndarray:
    """21 x [w, x, y, z]: each bone's world rotation relative to MHR's rest, in MHR axes."""
    out = []
    for bone in BONES:
        i = MHR_INDEX[BONE_MAP[bone][0]]
        out.append(quat_from_matrix(np.asarray(mhr_global_rotations[i]) @ np.asarray(rest_global[i]).T))
    return np.array(out)


def _swing(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The smallest rotation taking unit vector a onto unit vector b."""
    v, c = np.cross(a, b), float(np.dot(a, b))
    if c < -1 + 1e-9:  # opposite: half turn about any axis perpendicular to a
        axis = np.cross(a, (1, 0, 0) if abs(a[0]) < 0.9 else (0, 1, 0))
        axis /= np.linalg.norm(axis)
        return 2 * np.outer(axis, axis) - np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


def t_pose_corrections(rest_positions: np.ndarray) -> np.ndarray:
    """21 x 3 x 3, in MHR axes: turns each bone's rest direction onto its T-pose direction (identity if none)."""
    out = []
    for bone in BONES:
        joint, child, target = BONE_MAP[bone]
        if child is None:
            out.append(np.eye(3))
            continue
        d = np.asarray(rest_positions[MHR_INDEX[child]], float) - np.asarray(rest_positions[MHR_INDEX[joint]], float)
        n = np.linalg.norm(d)
        out.append(np.eye(3) if n < 1e-9 else _swing(d / n, np.asarray(target, float)))
    return np.array(out)


def world_deltas(humanoid: np.ndarray, camera_R: np.ndarray, corrections: np.ndarray) -> np.ndarray:
    """21 x [w, x, y, z] in scene axes, from the T-pose facing scene +y: bone_world = delta * rest_world.
    camera_R is world-from-camera (OpenCV columns), as motion_math.camera_at gives it."""
    to_world = np.asarray(camera_R) @ FLIP
    back = SCENE_FROM_MHR.T
    return np.array([quat_from_matrix(to_world @ matrix_from_quat(q) @ Q.T @ back)
                     for q, Q in zip(humanoid, corrections)])
