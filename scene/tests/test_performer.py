import math
import unittest

import numpy as np

from clappereal_scene.character import KEYPOINTS
from clappereal_scene.performer import locate, track

I3, ZERO = np.eye(3).tolist(), [0.0, 0.0, 0.0]


def _kp(**joints):
    out = np.full((len(KEYPOINTS), 3), np.nan)
    for name, xyz in joints.items():
        out[KEYPOINTS.index(name)] = xyz
    return out.tolist()


def _standing(left_hip, right_hip, left_ankle=(1.0, 3.0, 0.0), right_ankle=(1.2, 3.0, 0.0)):
    return _kp(left_hip=left_hip, right_hip=right_hip, left_ankle=left_ankle, right_ankle=right_ankle)


class LocateTests(unittest.TestCase):
    def test_position_is_on_the_floor(self):
        kp = _standing((1.0, 3, 0.9), (1.2, 3, 0.9), (1.0, 3.0, 0.08), (1.2, 3.0, -0.04))
        p = locate([kp], [0], I3, ZERO)
        np.testing.assert_allclose(p["position"], [1.1, 3.0, 0.0], atol=1e-6)

    def test_facing_toward_camera(self):  # the camera looks along +y; the performer's right is on -x
        p = locate([_standing((1.2, 3, 0.9), (1.0, 3, 0.9))], [0], I3, ZERO)
        np.testing.assert_allclose(p["facing"], [0, -1, 0], atol=1e-6)

    def test_facing_away_from_camera(self):
        p = locate([_standing((1.0, 3, 0.9), (1.2, 3, 0.9))], [0], I3, ZERO)
        np.testing.assert_allclose(p["facing"], [0, 1, 0], atol=1e-6)

    def test_uses_first_frame_with_ankles_and_shoulders(self):
        partial = _kp(left_hip=(1.0, 3, 0.9), right_hip=(1.2, 3, 0.9), left_ankle=(1.0, 3, 0))
        p = locate([None, partial, _standing((1.0, 3, 0.9), (1.2, 3, 0.9))], [0, 11, 22], I3, ZERO)
        self.assertEqual(p["frame"], 22)

    def test_alignment_is_applied(self):
        c, s = math.cos(math.pi / 2), math.sin(math.pi / 2)
        R = [[c, -s, 0], [s, c, 0], [0, 0, 1]]  # 90 degrees about z: (x, y) -> (-y, x)
        p = locate([_standing((1.0, 3, 0.9), (1.2, 3, 0.9))], [0], R, [0, 0, 0.5])
        np.testing.assert_allclose(p["position"], [-3.0, 1.1, 0.0], atol=1e-6)
        np.testing.assert_allclose(p["facing"], [-1, 0, 0], atol=1e-6)

    def test_hips_only_when_ankles_never_seen(self):  # a waist-up shot: the hips' midpoint dropped to the floor
        hips = _kp(left_hip=(1.0, 3, 0.9), right_hip=(1.2, 3.2, 0.9))
        p = locate([None, hips], [0, 11], I3, ZERO)
        self.assertEqual(p["frame"], 11)
        np.testing.assert_allclose(p["position"], [1.1, 3.1, 0.0], atol=1e-6)

    def test_ankles_preferred_over_an_earlier_hips_only_frame(self):
        hips = _kp(left_hip=(5.0, 3, 0.9), right_hip=(5.2, 3, 0.9))
        p = locate([hips, _standing((1.0, 3, 0.9), (1.2, 3, 0.9))], [0, 11], I3, ZERO)
        self.assertEqual(p["frame"], 11)

    def test_facing_from_shoulders_over_noisy_shoulders(self):  # Seraph: the hips' depth was 0.43 m off over 0.15 m
        kp = _kp(left_hip=(1.0, 3, 0.9), right_hip=(1.15, 3.43, 0.9), left_ankle=(1.0, 3, 0), right_ankle=(1.2, 3, 0),
                 left_shoulder=(0.8, 3, 1.4), right_shoulder=(1.25, 3, 1.4))
        p = locate([kp], [0], I3, ZERO)
        np.testing.assert_allclose(p["facing"], [0, 1, 0], atol=1e-6)

    def test_facing_is_the_median_over_frames(self):
        straight = _kp(left_shoulder=(0.8, 3, 1.4), right_shoulder=(1.25, 3, 1.4))
        turned = _kp(left_shoulder=(1.0, 2.8, 1.4), right_shoulder=(1.0, 3.25, 1.4))
        frames = [_standing((1.0, 3, 0.9), (1.2, 3.5, 0.9)), straight, turned, straight]
        p = locate(frames, [0, 11, 22, 33], I3, ZERO)
        self.assertEqual(p["frame"], 0)
        np.testing.assert_allclose(p["facing"], [0, 1, 0], atol=1e-6)

    def test_none_when_never_found(self):
        self.assertIsNone(locate([None, _kp(left_hip=(1, 3, 1), left_ankle=(1, 3, 0))], [0, 11], I3, ZERO))


def _shoulders(x, y):
    return _kp(left_shoulder=(x - 0.2, y, 1.4), right_shoulder=(x + 0.2, y, 1.4))


class TrackTests(unittest.TestCase):
    def test_one_floor_point_per_frame_with_both_shoulders(self):
        frames = [_shoulders(1.0, 3.0), None, _kp(left_shoulder=(1, 2, 1.4)), _shoulders(1.0, 2.0)]
        t = track(frames, [3, 16, 28, 41], I3, ZERO)
        self.assertEqual([p["frame"] for p in t], [3, 41])
        np.testing.assert_allclose([p["position"] for p in t], [[1.0, 3.0, 1.4], [1.0, 2.0, 1.4]], atol=1e-6)

    def test_alignment_is_applied(self):
        c, s = math.cos(math.pi / 2), math.sin(math.pi / 2)
        t = track([_shoulders(1.0, 3.0)], [0], [[c, -s, 0], [s, c, 0], [0, 0, 1]], [0, 0, 0.5])
        np.testing.assert_allclose(t[0]["position"], [-3.0, 1.0, 1.9], atol=1e-6)

    def test_a_single_wild_frame_is_smoothed_away(self):  # a lifted shoulder can land on the wall behind
        ys = [3.0, 2.8, 5.0, 2.4, 2.2]
        t = track([_shoulders(1.0, y) for y in ys], [0, 10, 20, 30, 40], I3, ZERO)
        np.testing.assert_allclose([p["position"][1] for p in t], [3.0, 2.8, 2.6, 2.4, 2.2], atol=1e-6)

    def test_walking_toward_the_camera_is_kept(self):
        ys = [3.0, 2.6, 2.2, 1.8]
        t = track([_shoulders(1.0, y) for y in ys], [0, 10, 20, 30], I3, ZERO)
        np.testing.assert_allclose([p["position"][1] for p in t], ys, atol=1e-6)

    def test_height_follows_sitting_and_standing(self):  # Seraph sits on a bench, then stands up
        low = _kp(left_shoulder=(0.8, 3, 1.0), right_shoulder=(1.2, 3, 1.1))
        t = track([low, _shoulders(1.0, 2.8)], [16, 79], I3, ZERO)
        np.testing.assert_allclose([p["position"][2] for p in t], [1.05, 1.4], atol=1e-6)

    def test_hips_out_of_frame_still_tracked(self):  # Seraph walks up to the camera: waist-up from frame 67 on
        seated = _kp(left_shoulder=(0.9, 3, 1.4), right_shoulder=(1.3, 3, 1.4), left_hip=(1.0, 3, 0.5),
                     right_hip=(1.2, 3, 0.5))
        t = track([seated, _shoulders(1.1, 2.0)], [16, 79], I3, ZERO)
        self.assertEqual([p["frame"] for p in t], [16, 79])

    def test_locate_carries_the_track(self):
        p = locate([_standing((1.0, 3, 0.9), (1.2, 3, 0.9)), _shoulders(1.1, 2.0)], [0, 11], I3, ZERO)
        self.assertEqual([q["frame"] for q in p["track"]], [11])


if __name__ == "__main__":
    unittest.main()
