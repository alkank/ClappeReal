"""What the menu runs and says: stage-1 command lines, output folder names, the summary. No bpy."""
import os
import re

VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".avi")

WARNING_TEXT = {  # stage 1's warning codes in words (as the Unity package's Jobs.WarningText)
    "performer": "the performer's position was not found; the character is placed in front of the camera",
    "trust": "thigh, shin and spine could not all be measured; the parts not measured follow the motion's body",
    "height": "the measured height is outside 1.40-2.10 m; it was not used",
    "symmetry": "a left/right pair differs by more than 10%; the steadier side was used",
    "people": "more than one person is in the clip; the largest was measured",
    "motion_failed": "the body motion could not be made; the scene is built without it",
    "missing": "the performer was not found in some frames; the character holds its last pose there",
    "half_rate": "analysed every 2nd frame to stay within time",
    "access": "SAM 3D Body needs Hugging Face access",
}


def python_exe(folder: str) -> str:
    return os.path.join(folder, "scene", ".venv", "Scripts", "python.exe")


def check_folder(folder: str) -> str | None:
    """None when the folder can run stage 1; otherwise what to do about it."""
    if not folder or not os.path.isdir(folder):
        return "Choose your ClappeReal folder (your clone of the repo) in File > ClappeReal > Settings."
    if not os.path.isfile(os.path.join(folder, "scene", "pyproject.toml")):
        return f"{folder} is not a ClappeReal folder: scene/pyproject.toml is missing."
    if not os.path.isfile(python_exe(folder)):
        return "Stage 1 is not set up yet: run File > ClappeReal > Set up stage 1."
    return None


def stage1_args(python: str, video: str, out_dir: str) -> list[str]:
    return [python, "-m", "clappereal_scene.combined", video, out_dir, "--motion"]


def cover_args(python: str, video: str, frame: int, png: str, jpg: str) -> list[str]:
    return [python, "-m", "clappereal_scene.cover", video, str(int(frame)), png, jpg]


def stem(video: str) -> str:
    """The file name without extension, every run of other characters one "_"; "video" when nothing is left."""
    s = re.sub(r"[^A-Za-z0-9]+", "_", os.path.splitext(os.path.basename(video or ""))[0]).strip("_")
    return s or "video"


def out_dir(output_folder: str, video: str, now) -> str:
    return os.path.join(output_folder, f"{stem(video)}_{now:%Y%m%d_%H%M%S}")


def free_gpu_mb(nvidia_smi_output: str) -> int | None:
    """Free memory of the first GPU from `nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader`."""
    m = re.match(r"\s*(\d+)\s*MiB\s*,\s*(\d+)\s*MiB", nvidia_smi_output or "")
    return int(m.group(2)) - int(m.group(1)) if m else None


def _num(v) -> str:
    return f"{float(v):.3f}".rstrip("0").rstrip(".")


def clip_for(result: dict, video: str) -> str:
    """The clip stage 1 worked on: an AV1 or long video is cut to an H.264 clip of its longest shot in the run
    folder, and the cover must read that clip's frames."""
    return (result or {}).get("video") or video


def summary_text(result: dict, scene_name: str | None, cover: str | None, character: dict | None,
                 warnings: list[str]) -> str:
    if not result or not result.get("ok"):
        return f"ClappeReal: {(result or {}).get('error') or 'the run failed'}"
    lines, seen = [], set()
    if (result.get("prepared") or {}).get("note"):
        lines.append("Note: " + result["prepared"]["note"])
    for w in list(result.get("warnings") or []) + list(warnings or []):
        if w not in seen:
            seen.add(w)
            lines.append("Warning: " + WARNING_TEXT.get(w, w))
    if result.get("motion_error"):
        lines.append("Motion error: " + result["motion_error"])
    if character and (character.get("height_m") or 0) > 0:
        lines.append(f"Measured height: {character['height_m']:.2f} m" + ("" if character.get("sized") else " (not used for sizing)"))
    if cover:
        lines.append("Cover: " + cover)
    steps = ", ".join(f"{k} {_num(v)} s" for k, v in (result.get("timings_s") or {}).items())
    lines.append(f"Done in {_num(result.get('total_s') or 0)} s ({steps}).")
    if scene_name:
        lines.append("Scene: " + scene_name)
    return "\n".join(lines)
