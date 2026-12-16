"""The whole stage 1 with fake models (no GPU): a tiny real video, the synthetic room as point maps."""
import json
import os
import shutil
import sys
import tempfile
import unittest

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from clappereal_scene.pipeline import run  # noqa: E402
from room import BENCH_Y, room  # noqa: E402

K = np.array([[450.0, 0, 259], [0, 450, 146], [0, 0, 1]])


def _fake_reconstruct(with_floor=True):
    pts, _ = room(with_floor=with_floor)

    def reconstruct(images):
        return [{"pts": pts[None].astype(np.float32), "mask": np.ones((1, len(pts)), bool), "cam2world": np.eye(4),
                 "K": K, "image": np.zeros((1, len(pts), 3), np.uint8)} for _ in images]
    return reconstruct, pts


class _FakeSegmenter:
    def __init__(self, found):
        self.found = found

    def __call__(self):  # the pipeline builds the segmenter after reconstruction
        return self

    def find(self, image_rgb, names):
        return list(self.found)


class _OnceSegmenter(_FakeSegmenter):
    """Finds its objects in the first frame only."""

    def find(self, image_rgb, names):
        found, self.found = list(self.found), []
        return found


class PipelineTests(unittest.TestCase):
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

    def _result_file(self):
        with open(os.path.join(self.out, "result.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def test_room_with_a_bench(self):
        reconstruct, pts = _fake_reconstruct()
        bench = (np.isclose(pts[:, 1], BENCH_Y) & (pts[:, 2] < 3.5))[None]  # the bench top only, not the wall row
        result = run(self.video, self.out, frames=3,
                     stages={"reconstruct": reconstruct, "segmenter": _FakeSegmenter([("bench", 0.6, bench)])})
        self.assertTrue(result["ok"], result.get("error"))
        with open(os.path.join(self.out, "scene.json"), encoding="utf-8") as fh:
            names = [p["name"] for p in json.load(fh)["parts"]]
        for n in ("floor", "wall_back", "bench_0"):
            self.assertIn(n, names)
        self.assertTrue(self._result_file()["ok"])
        self.assertEqual(set(result["timings_s"]), {"shot", "reconstruct", "align", "walls", "objects", "checks", "write"})
        self.assertTrue(os.path.isfile(os.path.join(self.out, "overlay.jpg")))
        self.assertEqual(np.asarray(result["alignment"]["R"]).shape, (3, 3))
        self.assertEqual(len(result["alignment"]["t"]), 3)

    def test_object_in_one_frame_only_is_not_built(self):
        reconstruct, pts = _fake_reconstruct()
        bench = (np.isclose(pts[:, 1], BENCH_Y) & (pts[:, 2] < 3.5))[None]
        result = run(self.video, self.out, frames=3,
                     stages={"reconstruct": reconstruct, "segmenter": _OnceSegmenter([("bench", 0.6, bench)])})
        self.assertTrue(result["ok"], result.get("error"))
        with open(os.path.join(self.out, "scene.json"), encoding="utf-8") as fh:
            scene = json.load(fh)
        self.assertNotIn("object", [p["kind"] for p in scene["parts"]])
        self.assertEqual(scene["clip"]["frame_count"], 6)  # decoded frames

    def test_unknown_frame_rate_fails_clearly(self):
        from unittest import mock
        from clappereal_scene import shots
        reconstruct, _ = _fake_reconstruct()
        with mock.patch.object(shots, "video_info", return_value=(0.0, 6, (48, 64))):
            result = run(self.video, self.out, frames=3, stages={"reconstruct": reconstruct, "segmenter": _FakeSegmenter([])})
        self.assertFalse(result["ok"])
        self.assertIn("frame rate", result["error"])

    def test_no_floor_fails_clearly(self):
        reconstruct, _ = _fake_reconstruct(with_floor=False)
        result = run(self.video, self.out, frames=3, stages={"reconstruct": reconstruct, "segmenter": _FakeSegmenter([])})
        self.assertFalse(result["ok"])
        self.assertTrue(result["error"].startswith("No floor found"), result["error"])
        self.assertFalse(self._result_file()["ok"])
        self.assertFalse(os.path.exists(os.path.join(self.out, "scene.json")))

    def test_no_furniture_still_builds_the_room(self):
        reconstruct, _ = _fake_reconstruct()
        result = run(self.video, self.out, frames=3, stages={"reconstruct": reconstruct, "segmenter": _FakeSegmenter([])})
        self.assertTrue(result["ok"], result.get("error"))
        with open(os.path.join(self.out, "scene.json"), encoding="utf-8") as fh:
            kinds = [p["kind"] for p in json.load(fh)["parts"]]
        self.assertNotIn("object", kinds)
        self.assertIn("floor", kinds)


if __name__ == "__main__":
    unittest.main()
