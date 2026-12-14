"""Image files on any path: cv2.imread/imwrite fail on non-ASCII Windows paths, so go through bytes."""
import os

import cv2
import numpy as np


def imread(path: str) -> np.ndarray:
    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Could not read image: {path}")
    return img


def imwrite(path: str, img: np.ndarray) -> None:
    ext = os.path.splitext(path)[1] or ".png"
    ok, buf = cv2.imencode(ext, img)
    if not ok:
        raise ValueError(f"Could not encode image: {path}")
    buf.tofile(path)
