import os
import shutil
import sys
import tempfile
import unittest

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal_scene.prepare import clip_range, codec_of, needs_clip, note, prepare  # noqa: E402
from clappereal_scene.shots import video_info  # noqa: E402

FPS = 24.0


def _write(path: str, fourcc: str, shots: list[tuple[int, int]]) -> None:
    """One solid grey per shot: (frames, grey level)."""
    w = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*fourcc), FPS, (64, 48))
    assert w.isOpened(), fourcc
    for frames, level in shots:
        for _ in range(frames):
            w.write(np.full((48, 64, 3), level, np.uint8))
    w.release()


class NeedsClipTests(unittest.TestCase):
    def test_short_h264_is_used_as_it_is(self):
        self.assertFalse(needs_clip("h264", 144, 24.0, 10.0))
        self.assertFalse(needs_clip("avc1", 240, 24.0, 10.0))

    def test_av1_is_converted(self):
        self.assertTrue(needs_clip("av01", 144, 24.0, 10.0))

    def test_long_h264_is_cut(self):
        self.assertTrue(needs_clip("h264", 2556, 23.976, 10.0))

    def test_unknown_frame_rate_is_converted(self):
        self.assertTrue(needs_clip("h264", 144, 0.0, 10.0))


class ClipRangeTests(unittest.TestCase):
    def test_longest_shot_when_it_fits(self):
        self.assertEqual(clip_range([20, 80], 110, 24.0, 10.0), (20, 79))

    def test_longest_shot_is_capped_from_its_start(self):
        self.assertEqual(clip_range([20, 80], 110, 24.0, 1.0), (20, 43))

    def test_no_cut_long_clip_keeps_the_first_seconds(self):
        self.assertEqual(clip_range([], 2556, 23.976, 10.0), (0, 239))


class NoteTests(unittest.TestCase):
    def test_says_what_was_used(self):
        text = note({"source": "C:/clips/Seraph's Test.mp4", "codec": "av01", "seconds": 106.6,
                     "start_s": 25.0, "end_s": 31.0})
        self.assertIn("Seraph's Test.mp4", text)
        self.assertIn("AV01", text)
        self.assertIn("0:25.0-0:31.0", text)
        self.assertIn("H.264", text)


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.out = os.path.join(self.tmp, "run")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_short_h264_passes_through(self):
        src = os.path.join(self.tmp, "short.mp4")
        _write(src, "avc1", [(30, 90)])
        if codec_of(src) not in ("h264", "avc1"):
            self.skipTest("this OpenCV build writes no H.264")
        r = prepare(src, self.out)
        self.assertEqual(r["video"], src)
        self.assertIsNone(r["prepared"])

    def test_other_codec_becomes_h264_longest_shot_with_the_same_stem(self):
        src = os.path.join(self.tmp, "seraph [take 1] ğ.mp4")
        _write(src, "mp4v", [(20, 30), (60, 200), (30, 100)])
        r = prepare(src, self.out, max_seconds=1.0)
        self.assertEqual(os.path.dirname(r["video"]), self.out)
        self.assertEqual(os.path.basename(r["video"]), "seraph [take 1] ğ.mp4")
        self.assertIn(codec_of(r["video"]), ("h264", "avc1"))
        self.assertEqual(video_info(r["video"])[1], 24)
        p = r["prepared"]
        self.assertEqual(p["source"], src)
        self.assertEqual(p["codec"], codec_of(src))
        self.assertNotIn(p["codec"], ("h264", "avc1"))
        self.assertEqual((p["start_frame"], p["end_frame"]), (20, 43))
        self.assertAlmostEqual(p["start_s"], 20 / FPS, places=2)
        self.assertTrue(os.path.isfile(src))  # the user's file is left alone


if __name__ == "__main__":
    unittest.main()
