"""What a plugin run does, in the same shape the run-*.ps1 scripts use. No unreal import."""
import os
import re

from .naming import VIDEO_EXTENSIONS

KINDS = ("scene", "room", "character", "animation")  # menu: Whole scene, Room, Character, Animation
_SUFFIX = {"scene": "_combined", "room": "_scene", "character": "_character"}
_MODULE = {"scene": "clappereal_scene.combined", "room": "clappereal_scene", "character": "clappereal_scene.character"}


def _slash(path: str) -> str:
    return path.replace("\\", "/")


def stem(video: str) -> str:
    """The scripts' rule: runs of anything but A-Z, a-z, 0-9 become one "_", trimmed; empty gives "video"."""
    name = os.path.splitext(os.path.basename(_slash(video)))[0]
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_") or "video"


def out_dir(saved_dir: str, video: str, kind: str, time: str) -> str:
    return f"{_slash(saved_dir)}/{stem(video)}_{time}{_SUFFIX.get(kind, '')}"


def stage1_command(kind: str, python: str, video: str, out_dir: str, frames: int = 12):
    if kind not in _MODULE:
        return None
    return [python, "-m", _MODULE[kind], video, out_dir, "--frames", str(frames)]


def request_for(kind: str, video: str, out_dir: str, time: str, keep_open: bool) -> dict:
    out = _slash(out_dir)
    if kind == "scene":
        r = {"video": video, "combined": f"{out}/result.json"}
    elif kind == "room":
        r = {"video": video, "scene": f"{out}/scene.json", "result": f"{out}/result.json"}
    elif kind == "character":
        r = {"video": video, "character": f"{out}/character.json", "result": f"{out}/result.json"}
    else:
        r = {"video": video, "target": ""}
    if kind != "animation":
        r["time"] = time
    r["keep_open"] = keep_open
    return r


def combined_request(request: dict, stage1: dict) -> dict:
    """The build request for a combined run. Stage 1 may have cut an AV1 or long video to an H.264 clip of its
    longest shot (same file name, in the run folder): ingest, naming and the cover all use that clip."""
    return dict(request, video=stage1.get("video") or request["video"], result=request["combined"],
                character=stage1.get("character") or "",
                video_note=(stage1.get("prepared") or {}).get("note") or "")


def engine_root(engine_dir: str) -> str:
    """The engine install folder (what the scripts' -Engine takes) from Unreal's .../UE_5.9/Engine/ path."""
    path = engine_dir.replace("\\", "/").rstrip("/")
    return path[:-len("/Engine")] if path.lower().endswith("/engine") else path


def restart_command(script_path: str, video: str, project: str, engine: str, editor_pid: int) -> list:
    return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path,
            "-Video", video, "-Project", project, "-Engine", engine, "-EditorPid", str(editor_pid), "-KeepOpen"]


def cover_command(python: str, video: str, frame: int, unreal_png: str, out_jpg: str) -> list:
    return [python, "-m", "clappereal_scene.cover", video, str(frame), unreal_png, out_jpg]


def summary_text(result: dict, cover: str = "") -> str:
    """What the scripts print at the end of a run, for the editor's log and message dialog."""
    if not result.get("ok"):
        return f"ClappeReal: {result.get('error') or 'the run failed'}"
    lines = [f"Note: {result['video_note']}"] if result.get("video_note") else []
    lines += [f"Warning: {w}" for w in result.get("warnings") or []]
    if result.get("measurements"):
        lines.append(f"Measured: {result['measurements']}")
    placed = result.get("placed")
    if placed:
        where = f"where the performer stands (frame {placed.get('frame')})" if placed.get("found") \
            else "in front of the camera"
        lines.append(f"Character placed {where}.")
    if cover:
        lines.append(f"Cover: {cover}")
    steps = ", ".join(f"{k} {v} s" for k, v in (result.get("timings_s") or {}).items())
    lines.append(f"Done in {result.get('total_s')} s ({steps}).")
    if result.get("level"):
        lines.append(f"Level: {result['level']}")
    return "\n".join(lines)


def file_filter() -> str:
    """The Windows open-file dialog filter for the videos naming.validate_video accepts."""
    pattern = ";".join(f"*{e}" for e in sorted(VIDEO_EXTENSIONS))
    return f"Video ({pattern})\0{pattern}\0\0"
