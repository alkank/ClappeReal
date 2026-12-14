import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal_scene.checks import outline, outside_picture, box_silhouette, iou, plane_residual, project, score_parts  # noqa: E402
from clappereal_scene.geometry import CameraPose  # noqa: E402
from clappereal_scene.walls import Part  # noqa: E402

# at the origin, looking along +y, 500x300 image
CAM = CameraPose(4, np.zeros(3), np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]), 400, 400, 250, 150, 500, 300)
CUBE = Part("box_0", "object", "box", np.array([0.0, 4.0, 0.0]), np.ones(3))
BACK_WALL = Part("wall_back", "wall", "wall", np.array([0.9, 4.25, 1.35]), np.array([5.0, 0.1, 2.7]))


class ProjectTests(unittest.TestCase):
    def test_point_ahead_lands_on_the_principal_point(self):
        uv, front = project(np.array([[0.0, 4.0, 0.0]]), CAM)
        np.testing.assert_allclose(uv[0], [250, 150])
        self.assertTrue(front[0])


class SilhouetteTests(unittest.TestCase):
    def test_same_box_scores_one(self):
        s = box_silhouette(CUBE, CAM)
        self.assertEqual(s.shape, (300, 500))
        self.assertEqual(iou(s, s), 1.0)

    def test_half_width_shift_scores_about_a_third(self):
        moved = Part("box_0", "object", "box", np.array([0.5, 4.0, 0.0]), np.ones(3))
        v = iou(box_silhouette(CUBE, CAM), box_silhouette(moved, CAM))
        self.assertTrue(0.25 <= v <= 0.4, v)

    def test_box_behind_the_camera_has_no_silhouette(self):
        behind = Part("box_1", "object", "box", np.array([0.0, -3.0, 0.0]), np.ones(3))
        self.assertFalse(box_silhouette(behind, CAM).any())

    def test_two_empty_masks_score_zero(self):
        e = np.zeros((3, 3), bool)
        self.assertEqual(iou(e, e), 0.0)

    def test_occluded_pixels_are_ignored(self):
        s = box_silhouette(CUBE, CAM)
        person = np.zeros_like(s)
        person[:, :250] = True  # someone in front of the left half
        self.assertEqual(iou(s & ~person, s, ignore=person), 1.0)
        self.assertLess(iou(s & ~person, s), 0.6)


class OutlineTests(unittest.TestCase):
    def test_open_frame_table_fills_to_its_outline(self):
        m = np.zeros((60, 80), bool)
        m[10:16, 10:70] = True  # top
        m[16:50, 10:14] = True  # left leg
        m[16:50, 66:70] = True  # right leg
        out = outline(m)
        self.assertTrue(out[20:45, 20:60].all())  # the gap between the legs counts as the table
        self.assertFalse(out[:10].any() or out[51:].any())

    def test_empty_mask_stays_empty(self):
        self.assertFalse(outline(np.zeros((5, 5), bool)).any())

    def test_score_uses_the_outline_for_objects(self):
        cam_box = box_silhouette(CUBE, CAM)
        rows, cols = np.where(cam_box)
        frame = np.zeros_like(cam_box)
        frame[rows.min():rows.min() + 5, cols.min():cols.max() + 1] = True  # top bar
        frame[rows.min():rows.max() + 1, cols.min():cols.min() + 5] = True  # legs
        frame[rows.min():rows.max() + 1, cols.max() - 4:cols.max() + 1] = True
        s = score_parts([CUBE], {"box_0": {4: frame}}, [CAM], {})
        self.assertGreater(s["box_0"]["score"], 0.9)


class LetterboxTests(unittest.TestCase):
    def test_black_bars_are_outside_the_picture(self):
        img = np.full((100, 60, 3), 120, np.uint8)
        img[:12] = 0
        img[85:] = 3
        img[50] = 0  # a dark line inside the picture stays in
        out = outside_picture(img)
        self.assertTrue(out[:12].all() and out[85:].all())
        self.assertFalse(out[12:85].any())

    def test_a_watermark_in_the_bar_does_not_hide_it(self):
        img = np.full((100, 60, 3), 120, np.uint8)
        img[80:] = 0
        img[86:92, 2:22] = 200  # white text across a third of the row
        self.assertTrue(outside_picture(img)[80:].all())

    def test_full_frame_has_no_bars(self):
        self.assertFalse(outside_picture(np.full((40, 30, 3), 90, np.uint8)).any())


class ResidualTests(unittest.TestCase):
    def test_points_on_the_wall_face(self):
        pts = np.c_[np.linspace(-1, 3, 200), 4.2 + np.random.default_rng(0).uniform(-0.01, 0.01, 200), np.linspace(0, 2, 200)]
        self.assertLessEqual(plane_residual(pts, BACK_WALL), 0.011)


class ScorePartsTests(unittest.TestCase):
    def test_poorly_matching_object_fails_and_good_wall_passes(self):
        s = box_silhouette(CUBE, CAM)
        cols = np.where(s.any(0))[0]
        mask = s.copy()
        mask[:, cols[0] + int(0.3 * len(cols)):] = False  # keep the left 30%
        pts = np.c_[np.linspace(-1, 3, 50), np.full(50, 4.2), np.linspace(0, 2, 50)]
        out = score_parts([CUBE, BACK_WALL], {"box_0": {4: mask}}, [CAM], {"wall_back": pts})
        self.assertEqual(out["box_0"]["metric"], "iou")
        self.assertLess(out["box_0"]["score"], 0.5)
        self.assertFalse(out["box_0"]["pass"])
        self.assertEqual(out["wall_back"]["metric"], "residual_m")
        self.assertTrue(out["wall_back"]["pass"])


if __name__ == "__main__":
    unittest.main()
