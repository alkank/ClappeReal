import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal.scene_math import actor_label, frame_rate, part_transform, part_yaw, to_unreal, to_unreal_dir  # noqa: E402

TABLE = {"name": "table_0", "kind": "object", "label": "table", "center": [2.48, 3.40, 0.43],
         "size": [0.66, 1.05, 0.86], "yaw_deg": 0.0, "estimated": []}


class ToUnrealTests(unittest.TestCase):
    def test_metres_to_centimetres_with_x_and_y_swapped(self):
        self.assertEqual(to_unreal([1, 2, 3]), (200.0, 100.0, 300.0))

    def test_directions_are_not_scaled(self):
        self.assertEqual(to_unreal_dir([0, 1, 0]), (1.0, 0.0, 0.0))


class PartTransformTests(unittest.TestCase):
    def test_location_in_cm_and_scale_for_the_100_cm_cube(self):
        location, scale = part_transform(TABLE)
        for got, want in zip(location, (340, 248, 43)):
            self.assertAlmostEqual(got, want, places=6)
        for got, want in zip(scale, (1.05, 0.66, 0.86)):
            self.assertAlmostEqual(got, want, places=6)


class ActorLabelTests(unittest.TestCase):
    def test_plain_name_when_fully_seen(self):
        self.assertEqual(actor_label(TABLE), "table_0")

    def test_estimated_parts_say_so(self):
        self.assertEqual(actor_label(dict(TABLE, estimated=["down to floor"])), "table_0_estimated")


class FrameRateTests(unittest.TestCase):
    def test_ntsc_film_rate(self):
        self.assertEqual(frame_rate(23.976), (24000, 1001))

    def test_whole_rates_stay_whole(self):
        self.assertEqual(frame_rate(25.0), (25, 1))
        self.assertEqual(frame_rate(24.0), (24, 1))

    def test_yaw_changes_sign(self):
        self.assertEqual(part_yaw(dict(TABLE, yaw_deg=10)), -10.0)


if __name__ == "__main__":
    unittest.main()
