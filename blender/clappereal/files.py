"""Readers for stage 1's files: scene.json, character/character.json, motion.json, result.json."""
import json
import math
import os

BONES = ["Hips", "Spine", "Chest", "Neck", "Head",
         "LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand",
         "RightShoulder", "RightUpperArm", "RightLowerArm", "RightHand",
         "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftToes",
         "RightUpperLeg", "RightLowerLeg", "RightFoot", "RightToes"]


def _read(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_scene(path: str) -> dict:
    return _read(path)


def load_result(path: str) -> dict:
    return _read(path)


def load_character(path: str) -> dict | None:
    return _read(path) if os.path.isfile(path) else None


def _finite(values) -> bool:
    return all(isinstance(v, (int, float)) and math.isfinite(v) for v in values)


def motion_problems(m: dict) -> list[str]:
    """The same rules as the Unity package's MotionFile.Validate, plus finite numbers."""
    errors = []
    if m.get("version") != 1:
        errors.append(f"version must be 1, got {m.get('version')}")
    if m.get("bones") != BONES:
        errors.append("bones must be the 21 humanoid bones in order")
    shot = m.get("shot")
    if not isinstance(shot, list) or len(shot) != 2:
        return errors + ["shot must be [first, last]"]
    for f in m.get("frames") or []:
        n = f.get("frame")
        if not isinstance(n, int) or not shot[0] <= n <= shot[1]:
            errors.append(f"frame {n}: outside the shot {shot[0]}-{shot[1]}")
        root = f.get("root")
        if not isinstance(root, list) or len(root) != 3 or not _finite(root):
            errors.append(f"frame {n}: root must be 3 finite numbers")
        rots = f.get("rotations") or []
        if len(rots) != len(BONES):
            errors.append(f"frame {n}: {len(rots)} rotations, expected {len(BONES)}")
            continue
        for q in rots:
            if not (isinstance(q, list) and len(q) == 4 and _finite(q)
                    and abs(math.sqrt(sum(v * v for v in q)) - 1) <= 1e-3):
                errors.append(f"frame {n}: rotations must be unit quaternions [w, x, y, z]")
                break
        if "floor_offset" in f and f["floor_offset"] is not None and not _finite([f["floor_offset"]]):
            errors.append(f"frame {n}: floor_offset must be finite")
    return errors


def load_motion(path: str) -> dict | None:
    """None when there is no motion.json; ValueError naming the problems when it is not valid."""
    if not os.path.isfile(path):
        return None
    m = _read(path)
    problems = motion_problems(m)
    if problems:
        raise ValueError("motion.json is not valid: " + "; ".join(problems[:3]))
    return m
