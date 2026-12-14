"""Shots: find hard cuts, keep the longest shot, pick frames from it."""
import os
import shutil
import tempfile
from contextlib import contextmanager

import cv2
import numpy as np


@contextmanager
def _openable(video: str):
    """cv2.VideoCapture can't open some non-ASCII paths on Windows: use an ASCII temp copy then."""
    if video.isascii():
        yield video
        return
    tmp = tempfile.mkdtemp()
    try:
        path = os.path.join(tmp, "clip" + os.path.splitext(video)[1])
        shutil.copyfile(video, path)
        yield path
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _capture(path: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {path}")
    return cap


def video_info(video: str) -> tuple[float, int, tuple[int, int]]:
    """(fps, frame count, (height, width))."""
    with _openable(video) as path:
        cap = _capture(path)
        info = (cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                (int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)), int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))))
        cap.release()
    return info


def frame_differences(video: str) -> np.ndarray:
    """Mean absolute grey difference between consecutive frames, downscaled to 64x36."""
    diffs, prev = [], None
    with _openable(video) as path:
        cap = _capture(path)
        while True:
            ok, img = cap.read()
            if not ok:
                break
            g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA).astype(np.float32)
            if prev is not None:
                diffs.append(float(np.abs(g - prev).mean()))
            prev = g
        cap.release()
    return np.array(diffs)


def find_cuts(diffs: np.ndarray, factor: float = 6.0, minimum: float = 12.0) -> list[int]:
    """First frame of each new shot."""
    if len(diffs) == 0:
        return []
    limit = max(minimum, factor * float(np.median(diffs)))
    return [i + 1 for i, d in enumerate(diffs) if d > limit]


def longest_shot(cuts: list[int], total: int) -> tuple[int, int]:
    """Inclusive (start, end) of the longest shot; ties go to the earliest."""
    bounds = [0] + sorted(cuts) + [total]
    best = max(range(len(bounds) - 1), key=lambda i: (bounds[i + 1] - bounds[i], -i))
    return bounds[best], bounds[best + 1] - 1


def pick_frames(start: int, end: int, count: int) -> list[int]:
    return sorted({int(round(f)) for f in np.linspace(start, end, count)})


def read_frames(video: str, frames: list[int]) -> list[np.ndarray]:
    """BGR images of the given frame numbers."""
    out = []
    with _openable(video) as path:
        cap = _capture(path)
        for f in frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(f))
            ok, img = cap.read()
            if not ok:
                raise ValueError(f"Could not read frame {f} of {video}")
            out.append(img)
        cap.release()
    return out
