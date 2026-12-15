import math
import unittest

import numpy as np

from clappereal_scene.character import KEYPOINTS, MANNEQUIN_M, frame_lengths, height_m, lift, measure

K = {name: i for i, name in enumerate(KEYPOINTS)}


def _figure(thigh=0.45, shin=0.42, upper_arm=0.30, forearm=0.25, spine=0.50, neck=0.20, shoulders=0.38, hips=0.16):
    """A standing figure facing -y; returns (17,3) keypoints in metres."""
    kp = np.full((17, 3), np.nan)
    hip_z = shin + thigh
    sh_z = hip_z + spine
    for side, sx in (("left", 1), ("right", -1)):
        kp[K[f"{side}_hip"]] = (sx * hips / 2, 0, hip_z)
        kp[K[f"{side}_knee"]] = (sx * hips / 2, 0, hip_z - thigh)
        kp[K[f"{side}_ankle"]] = (sx * hips / 2, 0, hip_z - thigh - shin)
        kp[K[f"{side}_shoulder"]] = (sx * shoulders / 2, 0, sh_z)
        kp[K[f"{side}_elbow"]] = (sx * shoulders / 2, 0, sh_z - upper_arm)
        kp[K[f"{side}_wrist"]] = (sx * shoulders / 2, 0, sh_z - upper_arm - forearm)
    kp[K["nose"]] = (0, 0, sh_z + neck)
    return kp


class LiftTests(unittest.TestCase):
    def setUp(self):
        self.pts = np.zeros((20, 20, 3))
        self.pts[..., 2] = 5.0
        self.person = np.zeros((20, 20), bool)
        self.person[5:16, 5:16] = True
        self.pts[self.person, 2] = 2.0
        self.valid = np.ones((20, 20), bool)

    def _one(self, x, y, conf=0.9, valid=None):
        xy = np.zeros((17, 2))
        xy[0] = (x, y)
        c = np.zeros(17)
        c[0] = conf
        return lift(xy, c, self.pts, self.valid if valid is None else valid, self.person)[0]

    def test_lift_takes_median_of_person_pixels(self):
        self.assertAlmostEqual(self._one(10, 10)[2], 2.0)

    def test_keypoint_on_background_is_dropped(self):
        self.assertTrue(np.isnan(self._one(2, 2)).all())
        sparse = np.zeros((20, 20), bool)
        sparse[10, 10] = sparse[10, 11] = True
        self.assertTrue(np.isnan(self._one(10, 10, valid=sparse)).all())

    def test_low_confidence_keypoint_is_dropped(self):
        self.assertTrue(np.isnan(self._one(10, 10, conf=0.3)).all())


class MeasureTests(unittest.TestCase):
    def test_frame_lengths_measures_each_side(self):
        kp = np.full((17, 3), np.nan)
        kp[K["left_hip"]] = (0, 0, 0)
        kp[K["left_knee"]] = (0, 0, 0.45)
        lengths = frame_lengths(kp)
        self.assertAlmostEqual(lengths["thigh"][0], 0.45)
        self.assertTrue(math.isnan(lengths["thigh"][1]))

    def test_trusted_segment_takes_median(self):
        frames = [{"thigh": [v, v]} for v in (0.44, 0.45, 0.46, 0.45, 0.455)]
        thigh = measure(frames)["thigh"]
        self.assertTrue(thigh["used"])
        self.assertAlmostEqual(thigh["length_m"], 0.45, delta=0.005)

    def test_two_frames_are_not_enough(self):
        spine = measure([{"spine": [0.5]}, {"spine": [0.5]}])["spine"]
        self.assertFalse(spine["used"])
        self.assertEqual(spine["reason"], "seen in 2 frames")

    def test_wide_spread_is_not_trusted(self):
        spine = measure([{"spine": [v]} for v in (0.30, 0.45, 0.60, 0.35, 0.55)])["spine"]
        self.assertFalse(spine["used"])
        self.assertTrue(spine["reason"].startswith("spread"), spine["reason"])

    def test_asymmetric_pair_uses_steadier_side(self):
        frames = [{"thigh": [l, r]} for l, r in ((0.40, 0.48), (0.41, 0.47), (0.40, 0.60))]
        thigh = measure(frames)["thigh"]
        self.assertTrue(thigh["used"])
        self.assertAlmostEqual(thigh["length_m"], 0.40, delta=0.005)
        self.assertAlmostEqual(thigh["asymmetry"], 0.08 / 0.48, delta=0.01)

    def test_symmetric_pair_records_its_asymmetry(self):
        thigh = measure([{"thigh": [0.45, 0.46]} for _ in range(3)])["thigh"]
        self.assertAlmostEqual(thigh["asymmetry"], 0.01 / 0.46, delta=0.001)
        self.assertIsNone(measure([{"spine": [0.5]}] * 3)["spine"]["asymmetry"])

    def test_legs_out_of_frame_keep_mannequin_legs(self):
        frames = []
        for _ in range(5):
            kp = _figure(spine=0.50, neck=0.20)
            for j in ("left_knee", "right_knee", "left_ankle", "right_ankle"):
                kp[K[j]] = np.nan
            frames.append(frame_lengths(kp))
        segments = measure(frames)
        self.assertFalse(segments["thigh"]["used"])
        self.assertFalse(segments["shin"]["used"])
        self.assertTrue(segments["upper_arm"]["used"])
        expected = 1.68 + (0.50 - MANNEQUIN_M["spine"])  # neck_head is measured but not used (not calibrated)
        self.assertAlmostEqual(height_m(segments), expected, places=3)

    def test_implausible_segment_is_not_used(self):
        forearm = measure([{"forearm": [0.50, 0.50]} for _ in range(5)])["forearm"]  # 2.2x the mannequin's
        self.assertFalse(forearm["used"])
        self.assertTrue(forearm["reason"].startswith("implausible"), forearm["reason"])
        self.assertAlmostEqual(forearm["length_m"], 0.50)

    def test_neck_and_hips_are_not_used_until_calibrated(self):
        segments = measure([frame_lengths(_figure()) for _ in range(5)])
        for name in ("neck_head", "hip_width"):
            self.assertFalse(segments[name]["used"], name)
            self.assertEqual(segments[name]["reason"], "not calibrated against the mannequin yet")
            self.assertIsNotNone(segments[name]["length_m"])
        self.assertTrue(segments["thigh"]["used"])

    def test_height_follows_measured_segments(self):
        segments = {name: {"length_m": length, "used": True} for name, length in MANNEQUIN_M.items()}
        segments["thigh"]["length_m"] += 0.05
        self.assertAlmostEqual(height_m(segments), 1.73, delta=0.001)


if __name__ == "__main__":
    unittest.main()
