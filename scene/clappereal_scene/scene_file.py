"""scene.json, version 1: the contract between stage 1 (this package) and the Unreal build."""
import json

import numpy as np

from .geometry import CameraPose
from .walls import Part

KINDS = {"floor", "wall", "opening", "object"}
SENSOR_WIDTH_MM = 36.0


def _vec(v) -> list[float]:
    return [float(x) for x in np.asarray(v).ravel()]


def build_scene(clip: dict, parts: list[Part], cameras: list[CameraPose], checks: dict) -> dict:
    first = cameras[0]
    return {
        "version": 1,
        "clip": clip,
        "units": "m",
        "axes": "x right, y forward, z up; floor z=0; origin on the floor below the first camera",
        "parts": [{"name": p.name, "kind": p.kind, "label": p.label, "center": _vec(p.center), "size": _vec(p.size),
                   "yaw_deg": float(p.yaw_deg), "seen_in_frames": int(p.seen_in_frames), "estimated": list(p.estimated)}
                  for p in parts],
        "camera": {
            "sensor_width_mm": SENSOR_WIDTH_MM,
            "sensor_height_mm": SENSOR_WIDTH_MM * first.height / first.width,
            "frames": [{"frame": c.frame, "position": _vec(c.position), "forward": _vec(c.forward), "up": _vec(c.up),
                        "focal_mm": c.fx * SENSOR_WIDTH_MM / c.width} for c in cameras],
        },
        "checks": checks,
    }


def _is_vec3(v) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)


def validate(scene: dict) -> list[str]:
    errors = []
    if scene.get("version") != 1:
        errors.append(f"version must be 1, got {scene.get('version')!r}")
    names = [p.get("name") for p in scene.get("parts", [])]
    for n in sorted({n for n in names if names.count(n) > 1}):
        errors.append(f"duplicate part name: {n}")
    for p in scene.get("parts", []):
        if p.get("kind") not in KINDS:
            errors.append(f"{p.get('name')}: unknown kind {p.get('kind')!r}")
        if not (_is_vec3(p.get("center")) and _is_vec3(p.get("size"))):
            errors.append(f"{p.get('name')}: center and size must be 3 numbers")
        elif min(p["size"]) <= 0:
            errors.append(f"{p.get('name')}: size must be positive")
    frames = scene.get("camera", {}).get("frames", [])
    if not frames:
        errors.append("camera has no frames")
    for f in frames:
        if not all(_is_vec3(f.get(k)) for k in ("position", "forward", "up")):
            errors.append(f"camera frame {f.get('frame')}: position, forward and up must be 3 numbers")
    numbers = [f.get("frame") for f in frames]
    if any(b <= a for a, b in zip(numbers, numbers[1:])):
        errors.append("camera frames must increase")
    performer = scene.get("performer")
    if performer is not None and not (isinstance(performer, dict) and isinstance(performer.get("frame"), int)
                                      and not isinstance(performer.get("frame"), bool)
                                      and _is_vec3(performer.get("position")) and _is_vec3(performer.get("facing"))):
        errors.append("performer: frame must be a whole number, position and facing 3 numbers")
    elif performer is not None and "track" in performer:
        points = performer["track"]
        ok = isinstance(points, list) and all(isinstance(p, dict) and isinstance(p.get("frame"), int)
                                              and not isinstance(p.get("frame"), bool) and _is_vec3(p.get("position"))
                                              for p in points)
        if not ok or any(b["frame"] <= a["frame"] for a, b in zip(points, points[1:])):
            errors.append("performer track: increasing whole frames, each with a position of 3 numbers")
    return errors


def write_scene(path: str, scene: dict) -> None:
    errors = validate(scene)
    if errors:
        raise ValueError("Invalid scene: " + "; ".join(errors))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(scene, fh, indent=1)
