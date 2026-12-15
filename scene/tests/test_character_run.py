import json
import os
import shutil
import tempfile
import unittest

import cv2
import numpy as np

from clappereal_scene.character import KEYPOINTS, run

SIZE = 100
# A standing figure in pixels (x, y), y down. At 0.05 m per pixel: thigh 0.45, shin 0.45, spine 0.50,
# neck to nose 0.20, upper arm 0.30, forearm 0.25, shoulders 0.40, hips 0.20.
FIGURE = {"left_ankle": (28, 80), "right_ankle": (32, 80), "left_knee": (28, 71), "right_knee": (32, 71),
          "left_hip": (28, 62), "right_hip": (32, 62), "left_shoulder": (26, 52), "right_shoulder": (34, 52),
          "left_elbow": (26, 58), "right_elbow": (34, 58), "left_wrist": (26, 63), "right_wrist": (34, 63),
          "nose": (30, 48), "left_eye": (29, 47), "right_eye": (31, 47), "left_ear": (28, 47), "right_ear": (32, 47)}


class _Scene:
    """Figures on a flat plane; each figure's pixels map to metres at its own scale."""

    def __init__(self, figures):
        self.figures = figures  # list of (x_offset_px, metres_per_pixel, (x0, x1) mask columns)
        self.boxes = []  # boxes the pose model was given
        self.pts = np.zeros((SIZE, SIZE, 3), np.float32)
        self.person = np.zeros((SIZE, SIZE), bool)
        ys, xs = np.mgrid[0:SIZE, 0:SIZE]
        for _, scale, (x0, x1) in figures:
            region = (xs >= x0) & (xs <= x1) & (ys >= 44) & (ys <= 85)
            self.person |= region
            self.pts[region] = np.stack([xs[region] * scale, np.full(region.sum(), 3.0),
                                         (SIZE - ys[region]) * scale], -1)

    def reconstruct(self, images):
        return [{"pts": self.pts, "mask": np.ones((SIZE, SIZE), bool),
                 "image": np.zeros((SIZE, SIZE, 3), np.uint8)} for _ in images]

    def masks(self):
        ys, xs = np.mgrid[0:SIZE, 0:SIZE]
        return [(xs >= x0) & (xs <= x1) & (ys >= 44) & (ys <= 85) for _, _, (x0, x1) in self.figures]

    def segmenter(self):
        scene = self

        class _S:
            def people(self, image_rgb):
                return scene.masks()
        return _S()

    def pose(self):
        scene = self

        class _P:
            def find(self, image_rgb, box):
                scene.boxes.append(tuple(int(v) for v in box))
                cx = (box[0] + box[2]) / 2
                dx = min(scene.figures, key=lambda f: abs((f[2][0] + f[2][1]) / 2 - cx))[0]
                xy = np.array([(FIGURE[n][0] + dx, FIGURE[n][1]) for n in KEYPOINTS], float)
                return xy, np.full(len(KEYPOINTS), 0.9)
        return _P()

    def stages(self):
        return {"reconstruct": self.reconstruct, "segmenter": self.segmenter, "pose": self.pose}


class CharacterRunTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.video = os.path.join(self.dir, "clip.mp4")
        w = cv2.VideoWriter(self.video, cv2.VideoWriter_fourcc(*"mp4v"), 24, (64, 48))
        for v in range(6):
            w.write(np.full((48, 64, 3), 100 + v, np.uint8))
        w.release()
        self.out = os.path.join(self.dir, "out")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _character(self):
        with open(os.path.join(self.out, "character.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def test_standing_figure_writes_character_json(self):
        result = run(self.video, self.out, frames=3, stages=_Scene([(0, 0.05, (21, 39))]).stages())
        self.assertTrue(result["ok"], result.get("error"))
        character = self._character()
        self.assertTrue(character["segments"]["thigh"]["used"])
        self.assertAlmostEqual(character["segments"]["thigh"]["length_m"], 0.45, delta=0.01)
        self.assertEqual(len(character["clip"]["frames_used"]), 3)
        self.assertTrue(character["sized"])
        self.assertTrue(os.path.isfile(os.path.join(self.out, "character_overlay.jpg")))
        self.assertEqual(set(result["timings_s"]), {"shot", "reconstruct", "segment", "pose", "measure", "write"})
        self.assertEqual(len(result["keypoints_3d"]), len(result["frames_used"]))
        self.assertEqual(len(result["keypoints_3d"][0]), 17)

    def test_two_people_measures_the_larger(self):
        scene = _Scene([(0, 0.05, (21, 39)), (40, 0.1, (65, 75))])
        result = run(self.video, self.out, frames=3, stages=scene.stages())
        self.assertTrue(result["ok"], result.get("error"))
        self.assertAlmostEqual(self._character()["segments"]["thigh"]["length_m"], 0.45, delta=0.01)

    def test_overlapping_people_measure_only_the_larger(self):
        scene = _Scene([(0, 0.05, (21, 39)), (16, 0.1, (40, 56))])  # touching masks: one blob if merged
        result = run(self.video, self.out, frames=3, stages=scene.stages())
        self.assertTrue(result["ok"], result.get("error"))
        self.assertEqual(set(scene.boxes), {(21, 44, 40, 86)})
        self.assertIn("people", result["warnings"])
        self.assertAlmostEqual(self._character()["segments"]["thigh"]["length_m"], 0.45, delta=0.01)

    def test_no_person_fails_clearly(self):
        result = run(self.video, self.out, frames=3, stages=_Scene([]).stages())
        self.assertFalse(result["ok"])
        self.assertTrue(result["error"].startswith("No person found"), result["error"])
        self.assertFalse(os.path.exists(os.path.join(self.out, "character.json")))
        with open(os.path.join(self.out, "result.json"), encoding="utf-8") as fh:
            self.assertFalse(json.load(fh)["ok"])

    def test_absurd_height_warns_and_keeps_mannequin(self):
        result = run(self.video, self.out, frames=3, stages=_Scene([(0, 0.2, (21, 39))]).stages())
        self.assertTrue(result["ok"], result.get("error"))
        character = self._character()
        self.assertFalse(character["sized"])
        self.assertTrue(character["segments"]["thigh"]["reason"].startswith("implausible"))


if __name__ == "__main__":
    unittest.main()
