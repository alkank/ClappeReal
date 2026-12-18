import copy
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal_scene.geometry import CameraPose  # noqa: E402
from clappereal_scene.scene_file import build_scene, validate, write_scene  # noqa: E402
from clappereal_scene.walls import Part  # noqa: E402

CAM = CameraPose(4, np.array([0, 0, 1.13]), np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]), 447.7, 448.8, 258, 146, 518, 294)
BENCH = Part("bench_0", "object", "bench", np.array([1.4, 3.0, 0.22]), np.array([0.65, 0.35, 0.45]),
             seen_in_frames=5, estimated=["down to floor"])
CLIP = {"video": "C:/clips/seraph.mp4", "fps": 23.976, "frame_count": 144, "frames_used": [4], "shot": [4, 143]}


def _scene():
    return build_scene(CLIP, [BENCH], [CAM], {"bench_0": {"score": 0.8, "metric": "iou", "pass": True}})


class BuildSceneTests(unittest.TestCase):
    def test_valid_scene(self):
        s = _scene()
        self.assertEqual(validate(s), [])
        self.assertEqual(s["version"], 1)
        f = s["camera"]["frames"][0]
        self.assertAlmostEqual(f["focal_mm"], 31.1, delta=0.1)
        np.testing.assert_allclose(f["forward"], [0, 1, 0], atol=1e-9)
        np.testing.assert_allclose(f["up"], [0, 0, 1], atol=1e-9)
        self.assertAlmostEqual(s["camera"]["sensor_height_mm"], 36 * 294 / 518)
        self.assertEqual(s["parts"][0]["estimated"], ["down to floor"])

    def test_json_round_trip(self):
        s = _scene()
        self.assertEqual(json.loads(json.dumps(s)), s)


class ValidateTests(unittest.TestCase):
    def test_duplicate_names(self):
        s = _scene()
        s["parts"].append(copy.deepcopy(s["parts"][0]))
        self.assertEqual(len(validate(s)), 1)

    def test_unknown_kind(self):
        s = _scene()
        s["parts"][0]["kind"] = "blob"
        self.assertEqual(len(validate(s)), 1)

    def test_zero_size(self):
        s = _scene()
        s["parts"][0]["size"][1] = 0
        self.assertEqual(len(validate(s)), 1)

    def test_write_refuses_an_invalid_scene(self):
        s = _scene()
        s["camera"]["frames"] = []
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            write_scene(os.path.join(d, "scene.json"), s)

    def test_scene_without_performer_is_valid(self):
        self.assertEqual(validate(_scene()), [])

    def test_bad_performer_is_rejected(self):
        s = _scene()
        s["performer"] = {"frame": 0, "position": [1, 2], "facing": [0, 1, 0]}
        errors = validate(s)
        self.assertEqual(len(errors), 1)
        self.assertIn("performer", errors[0])


    def test_performer_that_is_not_an_object_is_rejected(self):
        s = _scene()
        s["performer"] = [1, 2, 0]
        self.assertEqual(len(validate(s)), 1)

    def test_performer_frame_true_is_rejected(self):
        s = _scene()
        s["performer"] = {"frame": True, "position": [1, 2, 0], "facing": [0, 1, 0]}
        self.assertEqual(len(validate(s)), 1)
    def test_performer_track_is_valid(self):
        s = _scene()
        s["performer"] = {"frame": 0, "position": [1, 2, 0], "facing": [0, 1, 0],
                          "track": [{"frame": 0, "position": [1, 2, 0]}, {"frame": 9, "position": [1, 1.5, 0]}]}
        self.assertEqual(validate(s), [])

    def test_bad_performer_track_is_rejected(self):
        s = _scene()
        s["performer"] = {"frame": 0, "position": [1, 2, 0], "facing": [0, 1, 0],
                          "track": [{"frame": 9, "position": [1, 2, 0]}, {"frame": 3, "position": [1, 2]}]}
        errors = validate(s)
        self.assertEqual(len(errors), 1)
        self.assertIn("track", errors[0])


if __name__ == "__main__":
    unittest.main()
