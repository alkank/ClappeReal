import json
import os
import shutil
import tempfile
import unittest

import numpy as np

from clappereal_scene import mhr_humanoid as mh
from clappereal_scene import motion
from clappereal_scene import motion_math as mm

SCENE = {"version": 1, "clip": {"video": "v.mp4", "fps": 24.0, "frame_count": 12, "frames_used": [2, 9], "shot": [2, 9],
                                "size": [48, 64]},
         "units": "m", "axes": "z up", "parts": [], "checks": {},
         "camera": {"sensor_width_mm": 36.0, "sensor_height_mm": 27.0,
                    "frames": [{"frame": 2, "position": [0, 0, 1.5], "forward": [0, 1, 0], "up": [0, 0, 1], "focal_mm": 30.0},
                               {"frame": 9, "position": [0.5, 0, 1.5], "forward": [0, 1, 0], "up": [0, 0, 1], "focal_mm": 30.0}]},
         "performer": {"frame": 2, "position": [0, 3, 0], "facing": [0, -1, 0]}}


class FakeDetector:
    def __init__(self, boxes=None):
        self.boxes, self.closed = boxes, False

    def people(self, image_rgb):
        return [[20, 4, 44, 46]]

    def close(self):
        self.closed = True


class FakeBody:
    def __init__(self, error=None):
        self.error, self.calls, self.closed = error, 0, False
        rng = np.random.default_rng(3)
        self.rest_positions = rng.normal(size=(mh.JOINT_COUNT, 3))
        self.rest_positions[:, 1] = np.abs(self.rest_positions[:, 1])  # above the floor
        self.rest_positions[mh.MHR_INDEX["root"]] = (0, 0.92, 0)  # hips at hip height, feet near the floor
        for name, y in (("l_foot", 0.07), ("l_ball", 0.02), ("r_foot", 0.07), ("r_ball", 0.02)):
            self.rest_positions[mh.MHR_INDEX[name], 1] = y
        self.rest_rots = np.tile(np.eye(3), (mh.JOINT_COUNT, 1, 1))

    def load(self):
        if self.error:
            raise self.error

    def rest(self):
        return self.rest_rots, self.rest_positions

    def pose(self, image_rgb, box, K):
        self.calls += 1
        joints = self.rest_positions * [1, -1, -1] + [0, 0, 3.0]  # MHR → camera, 3 m ahead
        return {"global_rots": self.rest_rots, "joints": joints, "keypoints_2d": np.zeros((70, 2))}

    def close(self):
        self.closed = True


class GatedRepoError(Exception):
    """Stands in for huggingface_hub's error of the same name."""


class TrackTest(unittest.TestCase):
    def test_track_keeps_same_person(self):
        a, b = [10, 10, 30, 60], [60, 10, 80, 60]
        per_frame = {0: [a], 1: [a], 2: [b, a], 3: [[11, 10, 31, 60], b], 4: [b, [12, 10, 32, 60]]}
        boxes, missing = motion.track(per_frame, first=a)
        self.assertEqual(missing, [])
        for f in per_frame:
            self.assertLess(boxes[f][0], 20, f)

    def test_track_marks_lost_frames_missing(self):
        a = [10, 10, 30, 60]
        per_frame = {0: [a], 1: [], 2: [[60, 10, 80, 60]], 3: [[10, 10, 30, 60]]}
        boxes, missing = motion.track(per_frame, first=a)
        self.assertEqual(missing, [1, 2])
        self.assertIn(3, boxes)


    def test_track_skips_a_larger_box_crossing_in_front(self):
        a = [100, 100, 200, 400]
        passer = [80, 80, 300, 450]  # IoU with a is 0.37, but more than twice its size
        per_frame = {0: [a], 1: [passer], 2: [passer], 3: [[102, 100, 202, 400]]}
        boxes, missing = motion.track(per_frame, first=a)
        self.assertEqual(missing, [1, 2])
        self.assertEqual(boxes[3][0], 102)

class FloorTest(unittest.TestCase):
    def test_floor_offsets_follow_standing_frames(self):
        lowest = np.array([0.6, 0.6, 0.2, 0.3, 0.4])
        standing = np.array([False, False, True, True, True])
        np.testing.assert_allclose(motion.floor_offsets(lowest, standing), [0.2, 0.2, 0.2, 0.3, 0.4])

    def test_floor_offsets_seated_between_standing_take_nearest(self):
        lowest = np.array([0.1, 0.5, 0.5, 0.5, 0.3])
        standing = np.array([True, False, False, False, True])
        np.testing.assert_allclose(motion.floor_offsets(lowest, standing), [0.1, 0.1, 0.1, 0.3, 0.3])

    def test_floor_offsets_never_standing_use_lowest(self):
        np.testing.assert_allclose(motion.floor_offsets(np.array([0.5, 0.4]), np.array([False, False])), [0.4, 0.4])


class JointErrorTest(unittest.TestCase):
    def test_joint_error_fraction(self):
        detected = np.array([[100.0, 100.0], [120, 140], [90, 200]])
        self.assertAlmostEqual(motion.joint_error(detected + [10, 0], detected, 200.0), 0.05)


class RunTest(unittest.TestCase):
    def setUp(self):
        self.out = tempfile.mkdtemp()
        self.scene = os.path.join(self.out, "scene.json")
        with open(self.scene, "w", encoding="utf-8") as fh:
            json.dump(SCENE, fh)

    def tearDown(self):
        shutil.rmtree(self.out, ignore_errors=True)

    def _stages(self, body):
        return {"frames": lambda video, frames: {f: np.zeros((48, 64, 3), np.uint8) for f in frames},
                "detector": FakeDetector(), "keypoints": None, "body": body}

    def test_run_with_fake_body_model_writes_valid_motion(self):
        body = FakeBody()
        r = motion.run("v.mp4", self.out, self.scene, stages=self._stages(body))
        self.assertTrue(r["ok"], r["error"])
        with open(r["motion"], encoding="utf-8") as fh:
            m = json.load(fh)
        self.assertEqual(mm.validate_motion(m), [])
        self.assertEqual([f["frame"] for f in m["frames"]], list(range(2, 10)))
        self.assertEqual(body.calls, 8)
        self.assertTrue(body.closed)
        self.assertTrue(os.path.exists(os.path.join(self.out, "motion_overlay.jpg")))
        lowest = min(f["root"][2] for f in m["frames"])
        self.assertGreater(lowest, 0)  # grounded: the body stands on the floor, not under it
        self.assertAlmostEqual(m["hip_height_m"], 0.90, places=3)  # rest hips 0.92 above soles at 0.02, scale 1
        for f in m["frames"]:  # the body was lowered by floor_offset: camera 1.5 m up + hips 0.92 m above it, ungrounded
            self.assertAlmostEqual(f["root"][2] + f["floor_offset"], 2.42, places=3)

    def test_run_rejects_an_impossible_shot(self):
        for shot in ([10, 2], [-5, 3], [0, motion.MAX_SHOT_FRAMES + 1]):
            with open(self.scene, "w", encoding="utf-8") as fh:
                json.dump({**SCENE, "clip": {**SCENE["clip"], "shot": shot}}, fh)
            body = FakeBody()
            r = motion.run("v.mp4", self.out, self.scene, stages=self._stages(body))
            self.assertFalse(r["ok"], shot)
            self.assertIn("shot", r["error"])
            self.assertEqual(body.calls, 0)

    def test_run_needs_an_existing_scene_json(self):
        r = motion.run("v.mp4", self.out, os.path.join(self.out, "nope.txt"), stages=self._stages(FakeBody()))
        self.assertFalse(r["ok"])
        self.assertIn("scene.json", r["error"])

    def test_run_reports_missing_access(self):
        r = motion.run("v.mp4", self.out, self.scene, stages=self._stages(FakeBody(error=GatedRepoError("401"))))
        self.assertFalse(r["ok"])
        self.assertIn("hf auth login", r["error"])
        self.assertIn("access", r["warnings"])


if __name__ == "__main__":
    unittest.main()
