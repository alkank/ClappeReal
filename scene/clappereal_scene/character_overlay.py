"""character_overlay.jpg: the performer's keypoints and the measured segment lengths drawn on one frame."""
import cv2
import numpy as np

from .character import KEYPOINTS, LIMBS, SEGMENTS

_K = {name: i for i, name in enumerate(KEYPOINTS)}
BONES = [(f"{s}_{a}", f"{s}_{b}") for a, b in LIMBS.values() for s in ("left", "right")]
BONES += [("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("left_shoulder", "left_hip"),
          ("right_shoulder", "right_hip")]
USED, UNUSED, POINT = (80, 220, 80), (90, 90, 230), (255, 255, 255)  # BGR


def draw(image_rgb: np.ndarray, kp_xy: np.ndarray, kp_ok: np.ndarray, segments: dict, height_m: float,
         sized: bool) -> np.ndarray:
    """BGR image: the frame (at least 540 px high) with bones between trusted keypoints, and a side panel with
    one line per segment (cm, or why the mannequin's length was kept)."""
    f = max(1.0, 540 / image_rgb.shape[0])
    img = cv2.resize(cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR), None, fx=f, fy=f, interpolation=cv2.INTER_LINEAR)
    xy = kp_xy * f
    for a, b in BONES:
        if kp_ok[_K[a]] and kp_ok[_K[b]]:
            cv2.line(img, tuple(int(v) for v in xy[_K[a]]), tuple(int(v) for v in xy[_K[b]]), USED, 3, cv2.LINE_AA)
    for (x, y), ok in zip(xy, kp_ok):
        if ok:
            cv2.circle(img, (int(x), int(y)), 5, POINT, -1, cv2.LINE_AA)
    lines = [(f"height {height_m * 100:.0f} cm" + ("" if sized else " (not applied)"), sized)]
    for name in SEGMENTS:
        s = segments[name]
        text = f"{name} {s['length_m'] * 100:.0f} cm" if s["used"] else f"{name}: mannequin ({s['reason']})"
        lines.append((text, s["used"]))
    panel = np.full((img.shape[0], 380, 3), 24, np.uint8)
    for i, (text, ok) in enumerate(lines):
        cv2.putText(panel, text, (14, 34 + 30 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.6, USED if ok else UNUSED, 1,
                    cv2.LINE_AA)
    return np.hstack([img, panel])
