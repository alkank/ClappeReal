"""Helpers with no Unreal dependency: video validation and asset naming."""

import os
import re
from dataclasses import dataclass
from datetime import datetime

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi"}
ROOT = "/Game/ClappeReal"


@dataclass(frozen=True)
class RunNames:
    take: str
    capture_data: str
    performance: str
    animation: str
    sequence: str
    level: str
    folder: str


def validate_video(path: str) -> str:
    if not os.path.isfile(path):
        raise ValueError(f"Video not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext not in VIDEO_EXTENSIONS:
        raise ValueError(
            f"Unsupported video type '{ext}'. Supported: {', '.join(sorted(VIDEO_EXTENSIONS))}"
        )
    return os.path.abspath(path).replace("\\", "/")


def _safe(stem: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", stem).strip("_")
    return cleaned or "video"


def run_names(video_path: str, now: datetime) -> RunNames:
    stem = _safe(os.path.splitext(os.path.basename(video_path.replace("\\", "/")))[0])
    take = f"{stem}_{now:%Y%m%d_%H%M%S}"
    base = f"{ROOT}/{take}"
    return RunNames(
        take=take,
        capture_data=f"{base}/CD_{stem}",
        performance=f"{base}/PERF_{stem}",
        animation=f"{base}/A_{stem}",
        sequence=f"{base}/LS_{stem}",
        level=f"{base}/MAP_{stem}",
        folder=base,
    )


@dataclass(frozen=True)
class SceneRunNames:
    take: str
    folder: str
    level: str
    sequence: str


def scene_run_names(video_path: str, now: datetime) -> SceneRunNames:
    """Sequence 1 runs get their own folder: <stem>_<date>_scene, with MAP_<stem>_scene and LS_<stem>_scene."""
    stem = _safe(os.path.splitext(os.path.basename(video_path.replace("\\", "/")))[0])
    take = f"{stem}_{now:%Y%m%d_%H%M%S}_scene"
    base = f"{ROOT}/{take}"
    return SceneRunNames(take=take, folder=base, level=f"{base}/MAP_{stem}_scene", sequence=f"{base}/LS_{stem}_scene")


@dataclass(frozen=True)
class CombinedRunNames:
    take: str
    folder: str
    level: str
    sequence: str


def combined_run_names(video_path: str, now: datetime) -> CombinedRunNames:
    """Combined runs (run-scene.ps1): <stem>_<date>_combined, with MAP_<stem>_combined and LS_<stem>_combined."""
    stem = _safe(os.path.splitext(os.path.basename(video_path.replace("\\", "/")))[0])
    take = f"{stem}_{now:%Y%m%d_%H%M%S}_combined"
    base = f"{ROOT}/{take}"
    return CombinedRunNames(take=take, folder=base, level=f"{base}/MAP_{stem}_combined",
                            sequence=f"{base}/LS_{stem}_combined")


def run_time(text: str) -> datetime:
    """The yyyyMMdd_HHmmss stamp run-sequence1.ps1 puts in request.json, so the Saved and Content folders share a name."""
    return datetime.strptime(text, "%Y%m%d_%H%M%S")


@dataclass(frozen=True)
class CharacterRunNames:
    take: str
    folder: str
    capture_data: str
    performance: str
    face_performance: str
    sized_mesh: str
    body_animation: str
    mannequin_animation: str
    face_animation: str
    sequence: str
    level: str


def character_run_names(video_path: str, now: datetime) -> CharacterRunNames:
    """Sequence 2 runs get their own folder: <stem>_<date>_character."""
    stem = _safe(os.path.splitext(os.path.basename(video_path.replace("\\", "/")))[0])
    take = f"{stem}_{now:%Y%m%d_%H%M%S}_character"
    base = f"{ROOT}/{take}"
    return CharacterRunNames(
        take=take,
        folder=base,
        capture_data=f"{base}/CD_{stem}",
        performance=f"{base}/PERF_{stem}",
        face_performance=f"{base}/PERF_face_{stem}",
        sized_mesh=f"{base}/SKM_sized_{stem}",
        body_animation=f"{base}/A_{stem}",
        mannequin_animation=f"{base}/A_mannequin_{stem}",
        face_animation=f"{base}/A_face_{stem}",
        sequence=f"{base}/LS_{stem}_character",
        level=f"{base}/MAP_{stem}_character",
    )
