"""Sequence 2 stage 1: measure the performer's body segments from the clip, in metres.

python -m clappereal_scene.character <video> <out_dir> [--frames N]
"""
import argparse
import json
import math
import os
import sys
import time
import traceback

import cv2
import numpy as np

from . import shots
from .imageio import imwrite

KEYPOINTS = ["nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder",
             "left_elbow", "right_elbow", "left_wrist", "right_wrist", "left_hip", "right_hip",
             "left_knee", "right_knee", "left_ankle", "right_ankle"]
_K = {name: i for i, name in enumerate(KEYPOINTS)}

LIMBS = {"thigh": ("hip", "knee"), "shin": ("knee", "ankle"), "upper_arm": ("shoulder", "elbow"),
         "forearm": ("elbow", "wrist")}
WIDTHS = {"shoulder_width": "shoulder", "hip_width": "hip"}
SEGMENTS = list(LIMBS) + ["spine", "neck_head"] + list(WIDTHS)

# The UE mannequin's own lengths (SKM_UEFN_Body reference pose, docs/api-notes.md "Sequence 2 bone sizing").
MANNEQUIN_M = {"thigh": 0.3905, "shin": 0.4256, "upper_arm": 0.2665, "forearm": 0.2235, "spine": 0.4408,
               "neck_head": 0.1787, "shoulder_width": 0.3556, "hip_width": 0.1550}
MANNEQUIN_HEIGHT_M = 1.68
VERTICAL = ("thigh", "shin", "spine", "neck_head")  # the segments that add up to standing height

# A trusted length this far from the mannequin's is a measuring error (depth spike, two people merged), not a body.
PLAUSIBLE_RATIO = (0.7, 1.4)
# Measured differently from the mannequin's bones (nose vs head bone, body surface vs joint centres): recorded,
# never used, until calibrated on a full-body clip of known size.
NOT_CALIBRATED = ("neck_head", "hip_width")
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


def _entry(length, frames, spread, used, reason, asymmetry=None):
    return {"length_m": None if length is None else round(length, 4), "frames": frames,
            "spread": None if spread is None else round(spread, 4), "used": used, "reason": reason,
            "asymmetry": None if asymmetry is None else round(asymmetry, 4)}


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
        asymmetry = None
        if len(trusted) == 2:
            a, b = trusted[0]["median"], trusted[1]["median"]
            asymmetry = abs(a - b) / max(a, b)
        if asymmetry is not None and asymmetry <= MAX_ASYMMETRY:
            length = (trusted[0]["median"] + trusted[1]["median"]) / 2
            spread = max(trusted[0]["spread"], trusted[1]["spread"])
        else:
            steady = min(trusted, key=lambda s: s["spread"])
            length, spread = steady["median"], steady["spread"]
        ratio = length / MANNEQUIN_M[seg]
        if seg in NOT_CALIBRATED:
            out[seg] = _entry(length, frames, spread, False, "not calibrated against the mannequin yet", asymmetry)
        elif not PLAUSIBLE_RATIO[0] <= ratio <= PLAUSIBLE_RATIO[1]:
            out[seg] = _entry(length, frames, spread, False, f"implausible: {ratio:.2f}x the mannequin", asymmetry)
        else:
            out[seg] = _entry(length, frames, spread, True, None, asymmetry)
    return out


def height_m(segments: dict, mannequin_height_m: float = MANNEQUIN_HEIGHT_M) -> float:
    """Standing height of the skeleton that gets built: untrusted segments keep the mannequin's length."""
    change = sum(segments[s]["length_m"] - MANNEQUIN_M[s] for s in VERTICAL
                 if s in segments and segments[s].get("used"))
    return round(mannequin_height_m + change, 4)


HEIGHT_RANGE_M = (1.40, 2.10)
MUST_TRUST = ("thigh", "shin", "spine")
WARNINGS = {
    "trust": "thigh, shin and spine could not all be measured; the mannequin's proportions are kept",
    "height": "the measured height is outside 1.40-2.10 m; the mannequin's proportions are kept",
    "symmetry": "a left/right pair differs by more than 10%; the steadier side was used",
    "people": "more than one person is in the clip; the largest was measured",
}


class NoPersonError(ValueError):
    pass


def largest_person(person: np.ndarray) -> np.ndarray | None:
    """The largest connected part of the person mask (the performer), or None when the mask is empty."""
    n, labels, stats, _ = cv2.connectedComponentsWithStats(person.astype(np.uint8), connectivity=8)
    if n < 2:
        return None
    return labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))


def checks(segments: dict, height: float) -> list[str]:
    """Names of the failed checks; "trust" and "height" stop the sizing, "symmetry" only warns."""
    failed = []
    if not all(segments[s]["used"] for s in MUST_TRUST):
        failed.append("trust")
    if not HEIGHT_RANGE_M[0] <= height <= HEIGHT_RANGE_M[1]:
        failed.append("height")
    if any((segments[s].get("asymmetry") or 0) > MAX_ASYMMETRY for s in LIMBS):
        failed.append("symmetry")
    return failed


def _stages(stages: dict | None):
    stages = stages or {}
    if all(k in stages for k in ("reconstruct", "segmenter", "pose")):
        return stages["reconstruct"], stages["segmenter"], stages["pose"], lambda: None
    from . import models  # GPU imports only when real models are used
    return (stages.get("reconstruct", models.reconstruct), stages.get("segmenter", models.Segmenter),
            stages.get("pose", models.PoseFinder), models._free)


def _write_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)


def run(video: str, out_dir: str, frames: int = 12, stages: dict | None = None) -> dict:
    from .character_overlay import draw

    os.makedirs(out_dir, exist_ok=True)
    result = {"ok": False, "error": None, "character": None, "timings_s": {}, "total_s": None, "warnings": []}
    start = last = time.monotonic()

    def lap(name):
        nonlocal last
        now = time.monotonic()
        result["timings_s"][name] = round(now - last, 1)
        last = now

    try:
        reconstruct, make_segmenter, make_pose, free = _stages(stages)
        fps, _, size_hw = shots.video_info(video)
        if not fps or fps <= 0:
            raise ValueError("The video's frame rate could not be read; re-encode it (for example to H.264 MP4)")
        diffs = shots.frame_differences(video)
        shot = shots.longest_shot(shots.find_cuts(diffs), len(diffs) + 1)
        picks = shots.pick_frames(shot[0], shot[1], frames)
        images = shots.read_frames(video, picks)
        lap("shot")

        views = reconstruct(images)
        lap("reconstruct")

        segmenter = make_segmenter()
        people, crowded = [], False
        for v in views:
            masks = [m for m in segmenter.people(v["image"]) if m.any()]
            crowded |= len(masks) > 1
            # each person's own mask: overlapping people must not merge into one figure
            people.append(largest_person(max(masks, key=np.count_nonzero)) if masks else None)
        del segmenter
        free()
        if not any(p is not None for p in people):
            raise NoPersonError("No person found: the performer must be visible in the clip")
        lap("segment")

        pose = make_pose()
        per_frame, drawn, lifted = [], None, []
        for v, person in zip(views, people):
            if person is None:
                lifted.append(None)
                continue
            ys, xs = np.nonzero(person)
            kp_xy, kp_conf = pose.find(v["image"], (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
            kp3d = lift(kp_xy, kp_conf, v["pts"], v["mask"], person)
            lifted.append([[None if np.isnan(c) else float(c) for c in row] for row in kp3d])
            per_frame.append(frame_lengths(kp3d))
            ok = ~np.isnan(kp3d).any(axis=1)
            if drawn is None or ok.sum() > drawn[2].sum():
                drawn = (v["image"], kp_xy, ok)
        del pose
        free()
        lap("pose")

        segments = measure(per_frame)
        height = height_m(segments)
        failed = checks(segments, height) + (["people"] if crowded else [])
        sized = not ({"trust", "height"} & set(failed))
        result["warnings"] = failed
        lap("measure")

        clip = {"video": os.path.abspath(video).replace("\\", "/"), "fps": fps, "frame_count": len(diffs) + 1,
                "size": list(size_hw), "frames_used": picks, "shot": list(shot)}
        path = os.path.join(out_dir, "character.json")
        _write_json(path, {"version": 1, "clip": clip, "height_m": height, "sized": sized, "warnings": failed,
                           "segments": segments})
        imwrite(os.path.join(out_dir, "character_overlay.jpg"), draw(*drawn, segments, height, sized))
        lap("write")
        result.update(ok=True, character=path.replace("\\", "/"), frames_used=picks, keypoints_3d=lifted)
    except Exception as e:  # reported in result.json, which run-sequence2.ps1 reads
        result["error"] = str(e)
        result["traceback"] = traceback.format_exc()
    result["total_s"] = round(time.monotonic() - start, 1)
    _write_json(os.path.join(out_dir, "result.json"), result)
    return result


def main() -> int:
    ap = argparse.ArgumentParser(prog="clappereal_scene.character", description="Film clip -> character.json")
    ap.add_argument("video")
    ap.add_argument("out_dir")
    ap.add_argument("--frames", type=int, default=12)
    args = ap.parse_args()
    r = run(args.video, args.out_dir, args.frames)
    if not r["ok"]:
        print(f"ClappeReal: {r['error']}", file=sys.stderr)
        return 1
    steps = ", ".join(f"{k} {v} s" for k, v in r["timings_s"].items())
    print(f"ok {r['character']} in {r['total_s']} s ({steps})")
    for name in r["warnings"]:
        print(f"warning: {WARNINGS[name]}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
