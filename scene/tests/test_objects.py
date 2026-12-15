import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal_scene.objects import Detection, complete_box, merge_detections, object_parts, seen_box  # noqa: E402
from clappereal_scene.walls import Part  # noqa: E402

BACK_WALL = Part("wall_back", "wall", "wall", np.array([0.9, 4.25, 1.35]), np.array([5.0, 0.1, 2.7]))


def _blob(center, n=40, seed=0):
    return np.asarray(center) + np.random.default_rng(seed).uniform(-0.1, 0.1, (n, 3))


class MergeTests(unittest.TestCase):
    def test_same_object_in_two_frames_merges(self):
        dets = [Detection("bench", 0.6, 4, _blob([1.4, 2.85, 0.3])),
                Detection("bench", 0.5, 17, _blob([1.7, 2.85, 0.3], seed=1)),
                Detection("table", 0.9, 4, _blob([1.55, 3.1, 0.7], seed=2))]
        objs = merge_detections(dets)
        self.assertEqual(sorted(o["label"] for o in objs), ["bench", "table"])
        bench = [o for o in objs if o["label"] == "bench"][0]
        self.assertEqual(bench["frames"], {4, 17})
        self.assertEqual(len(bench["points"]), 80)

    def test_merge_empty(self):
        self.assertEqual(merge_detections([]), [])

    def test_tiny_detection_is_dropped(self):
        self.assertEqual(merge_detections([Detection("stool", 0.7, 4, _blob([0, 2, 0.2], n=10))]), [])

    def test_low_depth_bleed_does_not_widen_the_box(self):
        rng = np.random.default_rng(3)
        bench = np.c_[rng.uniform(1.0, 1.7, 400), rng.uniform(2.8, 3.15, 400), rng.uniform(0.2, 0.45, 400)]
        bleed = np.c_[rng.uniform(1.0, 1.7, 60), rng.uniform(2.3, 2.8, 60), rng.uniform(0.0, 0.05, 60)]  # floor in front of the legs
        lo, hi = seen_box(np.vstack([bench, bleed]))
        self.assertGreater(lo[1], 2.78)
        self.assertLess(lo[2], 0.06)  # the low points still count for the height

    def test_flat_false_positive_on_the_floor_is_dropped(self):
        rng = np.random.default_rng(5)
        rug = np.c_[rng.uniform(0, 1.5, 200), rng.uniform(2.0, 3.0, 200), np.zeros(200)]
        objs = merge_detections([Detection("bed", 0.5, 4, rug)])
        self.assertEqual(object_parts(objs, 0.0, [BACK_WALL]), [])

    def test_legs_do_not_pull_the_front_past_the_top(self):
        rng = np.random.default_rng(7)
        top = np.c_[rng.uniform(2.15, 2.8, 600), rng.uniform(3.2, 3.8, 600), rng.uniform(0.72, 0.77, 600)]
        legs = np.c_[rng.uniform(2.15, 2.8, 300), rng.uniform(2.7, 3.8, 300), rng.uniform(0.3, 0.7, 300)]  # edge depth bleeds forward
        lo, hi = seen_box(np.vstack([top, legs]))
        self.assertGreater(lo[1], 3.1)
        self.assertLess(lo[2], 0.45)  # the legs still count for the height

    def test_object_seen_in_one_frame_only_is_dropped(self):
        dets = [Detection("chair", 0.8, 4, _blob([0.5, 2.5, 0.4], n=200)),
                Detection("bench", 0.6, 4, _blob([1.4, 2.85, 0.3])), Detection("bench", 0.5, 17, _blob([1.5, 2.85, 0.3], seed=1))]
        self.assertEqual([o["label"] for o in merge_detections(dets, min_frames=2)], ["bench"])

    def test_names_count_per_label(self):
        objs = merge_detections([Detection("table", 0.9, 4, _blob([2.5, 3.3, 0.7])),
                                 Detection("bench", 0.6, 4, _blob([1.4, 2.85, 0.3], seed=1)),
                                 Detection("bench", 0.5, 4, _blob([-0.2, 2.9, 0.3], seed=2))])
        names = sorted(p.name for p in object_parts(objs, 0.0, [BACK_WALL]))
        self.assertEqual(names, ["bench_0", "bench_1", "table_0"])


class CompleteBoxTests(unittest.TestCase):
    def test_depth_note_says_what_the_wall_allowed(self):
        lo, hi, est = complete_box(np.array([1.0, 4.05, 0.2]), np.array([1.7, 4.10, 0.45]), "bench", 0.0, [BACK_WALL])
        self.assertAlmostEqual(hi[1], 4.20, delta=0.001)  # stopped at the wall's near face
        self.assertEqual(est, ["down to floor", "depth to 0.15 m (wall behind)"])

    def test_bench_seen_from_the_front(self):
        lo, hi, est = complete_box(np.array([1.0, 2.80, 0.20]), np.array([1.7, 2.90, 0.45]), "bench", 0.0, [BACK_WALL])
        self.assertEqual(lo[2], 0.0)
        self.assertAlmostEqual(hi[1], 3.15, delta=0.001)
        self.assertEqual(lo[1], 2.80)  # the seen front face stays
        self.assertEqual(est, ["down to floor", "depth to 0.35 m"])

    def test_deep_enough_table_keeps_its_depth(self):
        _, hi, est = complete_box(np.array([2.1, 2.9, 0.0]), np.array([2.8, 3.9, 0.86]), "table", 0.0, [BACK_WALL])
        self.assertEqual(hi[1], 3.9)
        self.assertEqual(est, [])

    def test_completion_stops_at_the_back_wall(self):
        _, hi, est = complete_box(np.array([2.1, 3.9, 0.0]), np.array([2.8, 4.0, 0.86]), "table", 0.0, [BACK_WALL])
        self.assertLessEqual(hi[1], 4.2 + 1e-9)
        self.assertGreaterEqual(hi[1], 4.0)


class ObjectPartsTests(unittest.TestCase):
    def test_parts_are_named_and_counted(self):
        objs = merge_detections([Detection("bench", 0.6, 4, _blob([1.4, 2.85, 0.3])),
                                 Detection("bench", 0.5, 17, _blob([1.5, 2.85, 0.3], seed=1))])
        parts = object_parts(objs, 0.0, [BACK_WALL])
        self.assertEqual([(p.name, p.kind, p.label, p.seen_in_frames) for p in parts], [("bench_0", "object", "bench", 2)])
        self.assertEqual(parts[0].center[2] - parts[0].size[2] / 2, 0.0)


if __name__ == "__main__":
    unittest.main()
