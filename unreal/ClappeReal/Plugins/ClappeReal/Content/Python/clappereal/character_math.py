"""Sequence 2 sizing and check math with no Unreal dependency (pure Python: the embedded interpreter runs the tests).

A segment's length is set by scaling the local translation of the bones that end it (see docs/api-notes.md,
"Sequence 2 bone sizing"): scaling calf_l's offset from thigh_l makes the thigh longer.
"""
import math

# The mannequin's own lengths in metres (SKM_UEFN_Body reference pose; the same table as stage 1's MANNEQUIN_M).
MANNEQUIN_M = {"thigh": 0.3905, "shin": 0.4256, "upper_arm": 0.2665, "forearm": 0.2235, "spine": 0.4408,
               "neck_head": 0.1787, "shoulder_width": 0.3556, "hip_width": 0.1550}
MANNEQUIN_HEIGHT_M = 1.68

BONE_CHAINS = {
    "thigh": ("calf_l", "calf_r"),
    "shin": ("foot_l", "foot_r"),
    "upper_arm": ("lowerarm_l", "lowerarm_r"),
    "forearm": ("hand_l", "hand_r"),
    "spine": ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05"),
    "neck_head": ("neck_01", "neck_02", "head"),
    # the shoulder width is measured upperarm_l <-> upperarm_r: both offsets from spine_05 must scale
    "shoulder_width": ("clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r"),
    "hip_width": ("thigh_l", "thigh_r"),
}


def bone_scales(character: dict, mannequin_m: dict) -> dict:
    """bone -> measured / mannequin length, for the segments character.json marks as used; {} when not sized."""
    if not character.get("sized"):
        return {}
    scales = {}
    for name, seg in character["segments"].items():
        if seg.get("used") and name in BONE_CHAINS and mannequin_m.get(name):
            for bone in BONE_CHAINS[name]:
                scales[bone] = seg["length_m"] / mannequin_m[name]
    return scales


def _median(values: list) -> float:
    v = sorted(values)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def planted(foot_z: list, foot_xy: list, other_z: list, fps: float, max_speed: float = 20.0) -> list:
    """Per frame: the foot is the lower one and moves slower than max_speed cm/s (central difference)."""
    n = len(foot_z)
    pos = [(x, y, z) for (x, y), z in zip(foot_xy, foot_z)]
    out = []
    for i in range(n):
        a, b = max(0, i - 1), min(n - 1, i + 1)
        speed = 0.0 if a == b else math.dist(pos[b], pos[a]) * fps / (b - a)
        out.append(foot_z[i] <= other_z[i] and speed < max_speed)
    return out


def contact_check(mannequin_z: list, sized_z: list, planted_mask: list, tolerance: float = 1.0) -> dict:
    """The sized foot must sit no farther from the floor (Z=0) than the mannequin's on planted frames."""
    frames = [i for i, p in enumerate(planted_mask) if p]
    if not frames:
        return {"ok": True, "mannequin_cm": None, "sized_cm": None, "frames": 0}
    m = _median([abs(mannequin_z[i]) for i in frames])
    s = _median([abs(sized_z[i]) for i in frames])
    return {"ok": s <= m + tolerance, "mannequin_cm": round(m, 2), "sized_cm": round(s, 2), "frames": len(frames)}


def face_check(frames_with_values: int, frame_count: int) -> dict:
    if 2 * frames_with_values >= frame_count:
        return {"ok": True, "reason": None}
    return {"ok": False, "reason": f"the face was tracked on {frames_with_values} of {frame_count} frames "
                                   f"(fewer than half), so the face is left still"}


def try_face(export):
    """(animation, None) from export(), or (None, warning) when the face solve or export fails for any reason:
    the run then finishes with the body only and the head left still."""
    try:
        return export(), None
    except Exception as exc:
        return None, f"the face animation failed ({exc}), so the face is left still"
