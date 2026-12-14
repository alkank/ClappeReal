import os
import shutil
import sys
import tempfile
import unittest

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal_scene.imageio import imread, imwrite  # noqa: E402
from clappereal_scene.shots import find_cuts, longest_shot, pick_frames, read_frames  # noqa: E402


class FindCutsTests(unittest.TestCase):
    def test_spike_marks_the_next_frame_as_a_cut(self):
        self.assertEqual(find_cuts(np.array([1, 1, 80, 1, 1, 1.0])), [3])

    def test_seraph_like_cut_of_30_is_found(self):
        diffs = np.array([0.1, 0.1, 30.0] + [1.2, 0.8, 4.2, 2.9] * 30)
        self.assertEqual(find_cuts(diffs), [3])

    def test_flat_differences_have_no_cut(self):
        self.assertEqual(find_cuts(np.full(20, 5.0)), [])


class LongestShotTests(unittest.TestCase):
    def test_after_one_cut(self):
        self.assertEqual(longest_shot([3], 144), (3, 143))

    def test_no_cut_is_the_whole_clip(self):
        self.assertEqual(longest_shot([], 10), (0, 9))

    def test_middle_shot_wins(self):
        self.assertEqual(longest_shot([5, 100], 120), (5, 99))


class PickFramesTests(unittest.TestCase):
    def test_spread_over_the_shot(self):
        f = pick_frames(4, 143, 12)
        self.assertEqual(len(f), 12)
        self.assertEqual((f[0], f[-1]), (4, 143))
        self.assertTrue(all(a < b for a, b in zip(f, f[1:])))

    def test_short_shot_gives_every_frame_once(self):
        self.assertEqual(pick_frames(0, 5, 12), [0, 1, 2, 3, 4, 5])


class UnicodePathTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.dir = os.path.join(self.root, "sahne ğüş")
        os.makedirs(self.dir)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_frames_read_from_a_turkish_path(self):
        ascii_path = os.path.join(self.root, "clip.mp4")
        w = cv2.VideoWriter(ascii_path, cv2.VideoWriter_fourcc(*"mp4v"), 24, (64, 48))
        for v in (0, 120, 240):
            w.write(np.full((48, 64, 3), v, np.uint8))
        w.release()
        path = os.path.join(self.dir, "klip ğüş.mp4")
        shutil.move(ascii_path, path)
        frames = read_frames(path, [0, 2])
        self.assertEqual(len(frames), 2)
        self.assertEqual(frames[0].shape, (48, 64, 3))

    def test_image_round_trip_on_a_turkish_path(self):
        img = np.random.default_rng(0).integers(0, 255, (20, 30, 3), dtype=np.uint8)
        path = os.path.join(self.dir, "kare ç.png")
        imwrite(path, img)
        np.testing.assert_array_equal(imread(path), img)


if __name__ == "__main__":
    unittest.main()
