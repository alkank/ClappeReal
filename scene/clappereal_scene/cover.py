"""python -m clappereal_scene.cover <video> <frame> <unreal_png> <out_jpg>

The cover image of a combined run, like the repo cover: the film frame on the left, the Unreal view through
Film_Camera at the same frame on the right.
"""
import sys

import cv2
import numpy as np

from .imageio import imread, imwrite
from .shots import read_frames

HEIGHT = 438  # the repo cover's height
GAP = 8


def _to_height(img: np.ndarray, height: int) -> np.ndarray:
    return cv2.resize(img, (round(img.shape[1] * height / img.shape[0]), height), interpolation=cv2.INTER_AREA)


def compose(film_bgr: np.ndarray, unreal_bgr: np.ndarray, height: int = HEIGHT) -> np.ndarray:
    film, unreal = _to_height(film_bgr, height), _to_height(unreal_bgr, height)
    return np.hstack([film, np.full((height, GAP, 3), 255, np.uint8), unreal])


def main() -> int:
    if len(sys.argv) != 5:
        print(__doc__, file=sys.stderr)
        return 2
    video, frame, shot, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    film = read_frames(video, [frame])[0]
    imwrite(out, compose(film, imread(shot)))
    print(f"ok {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
