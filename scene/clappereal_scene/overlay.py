"""overlay.jpg: the parts' boxes drawn over up to 4 film frames from the recovered camera, for a quick look."""
import cv2
import numpy as np

from .checks import corners, project
from .geometry import CameraPose
from .walls import Part

COLORS = {"floor": (0, 200, 255), "wall": (0, 200, 255), "opening": (255, 200, 0), "object": (80, 255, 80)}
EDGES = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count("1") == 1]  # corners differ in one sign


def draw(frames_bgr: list[np.ndarray], cameras: list[CameraPose], parts: list[Part]) -> np.ndarray:
    tiles = []
    step = max(1, len(cameras) // 4)
    for img, cam in list(zip(frames_bgr, cameras))[::step][:4]:
        img = img.copy()
        H, W = img.shape[:2]
        scaled = CameraPose(cam.frame, cam.position, cam.rotation, cam.fx * W / cam.width, cam.fy * H / cam.height,
                            cam.cx * W / cam.width, cam.cy * H / cam.height, W, H)
        for p in parts:
            uv, front = project(corners(p), scaled)
            uv = np.clip(uv, -1e4, 1e4).astype(np.int32)
            color = COLORS.get(p.kind, (255, 255, 255))
            for a, b in EDGES:
                if front[a] and front[b]:
                    cv2.line(img, tuple(map(int, uv[a])), tuple(map(int, uv[b])), color, 2, cv2.LINE_AA)
            if front.any():
                cv2.putText(img, p.name, tuple(map(int, uv[front].mean(0))), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        cv2.putText(img, f"frame {cam.frame}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        tiles.append(cv2.resize(img, (640, 360)))
    while len(tiles) < 4:
        tiles.append(np.zeros((360, 640, 3), np.uint8))
    return np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:4])])
