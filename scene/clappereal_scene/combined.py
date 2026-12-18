"""python -m clappereal_scene.combined <video> <out_dir> [--frames N] [--motion]

One stage-1 pass for the combined level: the scene (Sequence 1) and the performer's measurements (Sequence 2) from
one reconstruction, plus where the performer stands in the scene (performer block in scene.json). With --motion
(engines without Unreal), the performer's body motion too: motion.json from SAM 3D Body.
"""
import argparse
import json
import os
import sys
import time
import traceback

from .performer import locate
from .prepare import note
from .scene_file import write_scene

WARNINGS = {"performer": "the performer's position was not found; the character is placed in front of the camera",
            "motion_failed": "the body motion could not be made; the scene is built without it"}


def _write_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def _once(reconstruct):
    """The first call's views, reused: both runs read the same frames, so one reconstruction serves both."""
    cache = {}

    def cached(images):
        if "views" not in cache:
            cache["views"] = reconstruct(images)
        return cache["views"]
    return cached


def run(video: str, out_dir: str, frames: int = 12, stages: dict | None = None, run_scene=None,
        run_character=None, motion: bool = False, run_motion=None, check_motion=None, prepare_video=None) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    result = {"ok": False, "error": None, "video": video, "prepared": None, "scene": None, "character": None,
              "performer": None, "warnings": [], "flagged": [], "timings_s": {}, "total_s": None}
    start = time.monotonic()
    try:
        if prepare_video is None:
            from .prepare import prepare as prepare_video
        ready = prepare_video(video, out_dir)  # AV1 or long videos: the longest shot as H.264, used from here on
        video = result["video"] = ready["video"]
        if ready["prepared"]:
            result["prepared"] = dict(ready["prepared"], note=note(ready["prepared"]))
        if motion:  # a missing Hugging Face grant fails now, not after minutes of stage 1
            if check_motion is None:
                from .motion import check_access as check_motion
            check_motion()
        stages = dict(stages or {})
        if "reconstruct" not in stages:
            from . import models  # GPU imports only when real models are used
            stages["reconstruct"] = models.reconstruct
        if run_scene is None:
            from .pipeline import run as run_scene
        if run_character is None:
            from .character import run as run_character
        stages["reconstruct"] = _once(stages["reconstruct"])

        scene = run_scene(video, out_dir, frames, stages=dict(stages))
        if not scene["ok"]:
            raise RuntimeError(scene["error"])
        character = run_character(video, os.path.join(out_dir, "character"), frames, stages=dict(stages))
        if not character["ok"]:
            raise RuntimeError(character["error"])
        result["timings_s"] = {**{f"scene_{k}": v for k, v in scene["timings_s"].items()},
                               **{f"character_{k}": v for k, v in character["timings_s"].items()}}

        performer = locate(character["keypoints_3d"], character["frames_used"],
                           scene["alignment"]["R"], scene["alignment"]["t"])
        if performer is not None:
            with open(scene["scene"], encoding="utf-8") as fh:
                data = json.load(fh)
            data["performer"] = performer
            write_scene(scene["scene"], data)
        result.update(ok=True, scene=scene["scene"], character=character["character"], performer=performer,
                      flagged=scene.get("flagged", []),
                      warnings=character.get("warnings", []) + ([] if performer else ["performer"]))
        if motion:
            if run_motion is None:
                from .motion import run as run_motion
            moved = run_motion(video, out_dir, scene["scene"])
            result["timings_s"].update({f"motion_{k}": v for k, v in moved["timings_s"].items()})
            result["warnings"] += moved.get("warnings", [])
            if moved["ok"]:
                result["motion"] = moved["motion"]
                result["joint_error"] = moved.get("joint_error", {})
            else:  # the room and the character are still good: build them without motion
                result["warnings"].append("motion_failed")
                result["motion_error"] = moved["error"]
    except Exception as e:  # reported in result.json, which run-scene.ps1 reads
        result["error"] = str(e)
        result["traceback"] = traceback.format_exc()
    result["total_s"] = round(time.monotonic() - start, 1)
    _write_json(os.path.join(out_dir, "result.json"), result)
    return result


def main() -> int:
    from .character import WARNINGS as CHARACTER_WARNINGS
    from .motion import WARNINGS as MOTION_WARNINGS

    ap = argparse.ArgumentParser(prog="clappereal_scene.combined", description="Film clip -> scene.json + character.json")
    ap.add_argument("video")
    ap.add_argument("out_dir")
    ap.add_argument("--frames", type=int, default=12)
    ap.add_argument("--motion", action="store_true", help="also write motion.json (SAM 3D Body), for Unity and Blender")
    args = ap.parse_args()
    r = run(args.video, args.out_dir, args.frames, motion=args.motion)
    if not r["ok"]:
        print(f"ClappeReal: {r['error']}", file=sys.stderr)
        return 1
    print(f"ok {r['scene']} in {r['total_s']} s")
    if r["prepared"]:
        print(f"note: {r['prepared']['note']}", file=sys.stderr)
    for name in r["flagged"]:
        print(f"warning: {name} does not line up with the video", file=sys.stderr)
    for name in r["warnings"]:
        text = WARNINGS.get(name) or CHARACTER_WARNINGS.get(name) or MOTION_WARNINGS.get(name, name)
        print(f"warning: {text}", file=sys.stderr)
    if r.get("motion_error"):
        print(f"motion error: {r['motion_error']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
