"""Any video the user picks -> a clip every step can read: the longest shot, at most MAX_SECONDS, as H.264.

Engines' video importers (Unreal's Capture Manager among them) can't read AV1, which is what most downloads are now,
and stage 1 is made for one short shot. A short H.264 clip is used as it is; anything else is cut and rewritten into
the run folder under a short, plain file name. The user's file is never changed.
"""
import os
import re
import shutil
import tempfile

import cv2

from .shots import _capture, _openable, find_cuts, frame_differences, longest_shot, video_info

MAX_SECONDS = 10.0
MAX_STEM = 32  # Capture Manager builds asset names from it; long ones passed Windows' 260-character path limit
READY = {"h264", "avc1"}


def safe_stem(video: str) -> str:
    """The file name to ingest under: letters, digits and underscores, at most MAX_STEM characters."""
    stem = re.sub(r"[^A-Za-z0-9]+", "_", os.path.splitext(os.path.basename(video))[0]).strip("_")
    return stem[:MAX_STEM].rstrip("_") or "video"


def codec_of(video: str) -> str:
    """The video stream's FourCC, lower case (h264, av01, mp4v...)."""
    with _openable(video) as path:
        cap = _capture(path)
        code = int(cap.get(cv2.CAP_PROP_FOURCC))
        cap.release()
    return "".join(chr((code >> 8 * i) & 0xFF) for i in range(4)).strip("\x00 ").lower()


def needs_clip(codec: str, total: int, fps: float, max_seconds: float = MAX_SECONDS) -> bool:
    if codec not in READY or fps <= 0:
        return True
    return total > int(round(max_seconds * fps))  # in frames, as clip_range keeps them


def clip_range(cuts: list[int], total: int, fps: float, max_seconds: float = MAX_SECONDS) -> tuple[int, int]:
    """Inclusive frames: the longest shot, kept from its start to at most max_seconds."""
    start, end = longest_shot(cuts, total)
    return start, min(end, start + int(round(max_seconds * fps)) - 1)


def _clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def note(prepared: dict) -> str:
    """The summary line for a converted video."""
    return (f"{os.path.basename(prepared['source'])} ({prepared['codec'].upper()}, {_clock(prepared['seconds'])}) "
            f"was cut to its longest shot, {_clock(prepared['start_s'])}-{_clock(prepared['end_s'])}, "
            f"and saved as H.264 for this run.")


def _write_h264(video: str, start: int, end: int, fps: float, size_hw: tuple[int, int], dest: str) -> int:
    """Frames start..end of video into dest; returns how many were written."""
    tmp = tempfile.mkdtemp()  # VideoWriter can't open some non-ASCII paths on Windows either
    try:
        out = os.path.join(tmp, "clip.mp4")
        writer = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"avc1"), fps, (size_hw[1], size_hw[0]))
        if not writer.isOpened():
            raise ValueError("Could not write an H.264 video (OpenCV has no H.264 encoder here)")
        written = 0
        with _openable(video) as path:
            cap = _capture(path)
            cap.set(cv2.CAP_PROP_POS_FRAMES, start)
            for _ in range(start, end + 1):
                ok, img = cap.read()
                if not ok:
                    break
                writer.write(img)
                written += 1
            cap.release()
        writer.release()
        if written == 0:
            raise ValueError(f"Could not read frames {start}-{end} of {video}")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.move(out, dest)
        return written
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def prepare(video: str, out_dir: str, max_seconds: float = MAX_SECONDS) -> dict:
    """{"video": the clip to use, "prepared": None, or what was done (source, codec, frames, seconds)}."""
    fps, total, size_hw = video_info(video)
    codec = codec_of(video)
    stem = safe_stem(video)
    if not needs_clip(codec, total, fps, max_seconds):
        name = stem + os.path.splitext(video)[1]
        if os.path.basename(video) == name:
            return {"video": video, "prepared": None}
        os.makedirs(out_dir, exist_ok=True)
        dest = os.path.join(out_dir, name)
        shutil.copyfile(video, dest)  # same clip under a name Capture Manager can build short asset names from
        return {"video": dest, "prepared": None}
    if fps <= 0:
        raise ValueError(f"Could not read the frame rate of {video}")
    start, end = clip_range(find_cuts(frame_differences(video)), total, fps, max_seconds)
    dest = os.path.join(out_dir, stem + ".mp4")
    written = _write_h264(video, start, end, fps, size_hw, dest)
    end = start + written - 1
    return {"video": dest, "prepared": {
        "source": video, "codec": codec, "seconds": round(total / fps, 2),
        "start_frame": start, "end_frame": end,
        "start_s": round(start / fps, 2), "end_s": round((end + 1) / fps, 2)}}
