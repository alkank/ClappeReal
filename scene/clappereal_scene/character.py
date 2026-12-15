"""V2 stage 1: measure the performer's body segments from the clip, in metres."""
import math

import numpy as np

KEYPOINTS = ["nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder",
             "left_elbow", "right_elbow", "left_wrist", "right_wrist", "left_hip", "right_hip",
             "left_knee", "right_knee", "left_ankle", "right_ankle"]
_K = {name: i for i, name in enumerate(KEYPOINTS)}

LIMBS = {"thigh": ("hip", "knee"), "shin": ("knee", "ankle"), "upper_arm": ("shoulder", "elbow"),
         "forearm": ("elbow", "wrist")}
WIDTHS = {"shoulder_width": "shoulder", "hip_width": "hip"}
SEGMENTS = list(LIMBS) + ["spine", "neck_head"] + list(WIDTHS)

# The UE mannequin's own lengths (SKM_UEFN_Body reference pose, docs/api-notes.md "V2 bone sizing").
MANNEQUIN_M = {"thigh": 0.3905, "shin": 0.4256, "upper_arm": 0.2665, "forearm": 0.2235, "spine": 0.4408,
               "neck_head": 0.1787, "shoulder_width": 0.3556, "hip_width": 0.1550}
MANNEQUIN_HEIGHT_M = 1.68
VERTICAL = ("thigh", "shin", "spine", "neck_head")  # the segments that add up to standing height

MIN_FRAMES = 3
MAX_SPREAD = 0.15  # interquartile range / median
MAX_ASYMMETRY = 0.10
MIN_PIXELS = 5


def lift(kp_xy: np.ndarray, kp_conf: np.ndarray, pts: np.ndarray, valid: np.ndarray, person: np.ndarray,
         min_conf: float = 0.5, window: int = 5) -> np.ndarray:
    """2D keypoints -> 3D: the median point of the person's valid pixels around each keypoint, else NaN."""
    H, W = person.shape
    half = window // 2
    out = np.full((len(kp_xy), 3), np.nan)
    for i, ((x, y), c) in enumerate(zip(kp_xy, kp_conf)):
        xi, yi = int(round(x)), int(round(y))
        if c < min_conf or not (0 <= xi < W and 0 <= yi < H) or not person[yi, xi]:
            continue
        y0, y1, x0, x1 = max(0, yi - half), min(H, yi + half + 1), max(0, xi - half), min(W, xi + half + 1)
        ok = person[y0:y1, x0:x1] & valid[y0:y1, x0:x1]
        if ok.sum() < MIN_PIXELS:
            continue
        out[i] = np.median(pts[y0:y1, x0:x1][ok], axis=0)
    return out


def _dist(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a - b))  # NaN when either end is missing


def frame_lengths(kp3d: np.ndarray) -> dict[str, list[float]]:
    """One frame's segment lengths: [left, right] for limbs, one value otherwise; NaN where an end is missing."""
    p = lambda name: kp3d[_K[name]]
    out = {seg: [_dist(p(f"{s}_{a}"), p(f"{s}_{b}")) for s in ("left", "right")] for seg, (a, b) in LIMBS.items()}
    mid_hip = (p("left_hip") + p("right_hip")) / 2
    mid_shoulder = (p("left_shoulder") + p("right_shoulder")) / 2
    out["spine"] = [_dist(mid_hip, mid_shoulder)]
    out["neck_head"] = [_dist(mid_shoulder, p("nose"))]
    for seg, j in WIDTHS.items():
        out[seg] = [_dist(p(f"left_{j}"), p(f"right_{j}"))]
    return out


def _stats(values: list[float]) -> dict:
    v = np.array([x for x in values if not math.isnan(x)])
    if len(v) == 0:
        return {"n": 0, "median": None, "spread": None, "trusted": False}
    median = float(np.median(v))
    spread = float((np.percentile(v, 75) - np.percentile(v, 25)) / median) if median > 0 else math.inf
    return {"n": len(v), "median": median, "spread": spread, "trusted": len(v) >= MIN_FRAMES and spread < MAX_SPREAD}


def _entry(length, frames, spread, used, reason):
    return {"length_m": None if length is None else round(length, 4), "frames": frames,
            "spread": None if spread is None else round(spread, 4), "used": used, "reason": reason}


def _untrusted(sides: list[dict]) -> dict:
    best = max(sides, key=lambda s: s["n"])
    if best["n"] < MIN_FRAMES:
        return _entry(None, best["n"], None, False, f"seen in {best['n']} frames")
    steady = min((s for s in sides if s["n"] >= MIN_FRAMES), key=lambda s: s["spread"])
    return _entry(None, steady["n"], steady["spread"], False, f"spread {steady['spread'] * 100:.0f}%")


def measure(per_frame: list[dict[str, list[float]]]) -> dict[str, dict]:
    """Per segment: the median length over frames, if it can be trusted (see MIN_FRAMES, MAX_SPREAD)."""
    out = {}
    for seg in SEGMENTS:
        n_sides = 2 if seg in LIMBS else 1
        sides = [_stats([f[seg][k] for f in per_frame if seg in f and len(f[seg]) > k]) for k in range(n_sides)]
        trusted = [s for s in sides if s["trusted"]]
        if not trusted:
            out[seg] = _untrusted(sides)
            continue
        frames = max(s["n"] for s in sides)
        if len(trusted) == 2 and abs(trusted[0]["median"] - trusted[1]["median"]) <= MAX_ASYMMETRY * max(
                trusted[0]["median"], trusted[1]["median"]):
            length = (trusted[0]["median"] + trusted[1]["median"]) / 2
            spread = max(trusted[0]["spread"], trusted[1]["spread"])
        else:
            steady = min(trusted, key=lambda s: s["spread"])
            length, spread = steady["median"], steady["spread"]
        out[seg] = _entry(length, frames, spread, True, None)
    return out


def height_m(segments: dict, mannequin_height_m: float = MANNEQUIN_HEIGHT_M) -> float:
    """Standing height of the skeleton that gets built: untrusted segments keep the mannequin's length."""
    change = sum(segments[s]["length_m"] - MANNEQUIN_M[s] for s in VERTICAL
                 if s in segments and segments[s].get("used"))
    return round(mannequin_height_m + change, 4)
