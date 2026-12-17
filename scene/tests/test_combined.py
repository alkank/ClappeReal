import json
import os
import shutil
import tempfile
import unittest

import numpy as np

from clappereal_scene.character import KEYPOINTS
from clappereal_scene.combined import WARNINGS, run

SCENE = {"version": 1, "clip": {"video": "v.mp4", "fps": 24.0, "frame_count": 30, "frames_used": [0, 11],
                                "shot": [0, 29]},
         "units": "m", "axes": "z up", "parts": [], "checks": {},
         "camera": {"sensor_width_mm": 36.0, "sensor_height_mm": 20.25,
                    "frames": [{"frame": 0, "position": [0, 0, 1.8], "forward": [0, 1, 0], "up": [0, 0, 1],
                                "focal_mm": 20.0}]}}


def _kp():
    out = np.full((len(KEYPOINTS), 3), np.nan)
    for name, xyz in {"left_hip": (1.0, 3, 0.9), "right_hip": (1.2, 3, 0.9),
                      "left_ankle": (1.0, 3, 0.05), "right_ankle": (1.2, 3, 0.05)}.items():
        out[KEYPOINTS.index(name)] = xyz
    return [[None if np.isnan(v) else v for v in row] for row in out.tolist()]


class _Fakes:
    def __init__(self, keypoints, character_ok=True):
        self.keypoints, self.character_ok = keypoints, character_ok
        self.reconstructs, self.views_seen = 0, []

    def reconstruct(self, images):
        self.reconstructs += 1
        return [{"id": i} for i in range(len(images))]

    def run_scene(self, video, out_dir, frames=12, stages=None):
        self.views_seen.append(stages["reconstruct"]([0, 1]))
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "scene.json"), "w", encoding="utf-8") as fh:
            json.dump(SCENE, fh)
        return {"ok": True, "error": None, "scene": os.path.join(out_dir, "scene.json"), "flagged": [],
                "timings_s": {"reconstruct": 1.0}, "total_s": 1.0,
                "alignment": {"R": np.eye(3).tolist(), "t": [0, 0, 0]}}

    def run_character(self, video, out_dir, frames=12, stages=None):
        self.views_seen.append(stages["reconstruct"]([0, 1]))
        if not self.character_ok:
            return {"ok": False, "error": "No person found: the performer must be visible in the clip",
                    "timings_s": {}, "total_s": 0.5, "warnings": []}
        os.makedirs(out_dir, exist_ok=True)
        return {"ok": True, "error": None, "character": os.path.join(out_dir, "character.json"), "warnings": [],
                "timings_s": {"pose": 2.0}, "total_s": 2.0, "frames_used": [0, 11], "keypoints_3d": self.keypoints}


class CombinedRunTests(unittest.TestCase):
    def setUp(self):
        self.out = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.out, ignore_errors=True)

    def _run(self, fakes):
        return run("v.mp4", self.out, frames=2, stages={"reconstruct": fakes.reconstruct},
                   run_scene=fakes.run_scene, run_character=fakes.run_character)

    def _scene(self):
        with open(os.path.join(self.out, "scene.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def test_reconstructs_once(self):
        fakes = _Fakes([_kp(), None])
        self._run(fakes)
        self.assertEqual(fakes.reconstructs, 1)
        self.assertIs(fakes.views_seen[0], fakes.views_seen[1])

    def test_performer_written_to_scene(self):
        result = self._run(_Fakes([_kp(), None]))
        self.assertTrue(result["ok"], result.get("error"))
        performer = self._scene()["performer"]
        self.assertEqual(performer["position"][2], 0.0)
        self.assertEqual(performer["frame"], 0)
        self.assertEqual(result["performer"], performer)
        self.assertTrue(result["character"].replace("\\", "/").endswith("character/character.json"))

    def test_missing_performer_warns(self):
        result = self._run(_Fakes([None, None]))
        self.assertTrue(result["ok"])
        self.assertNotIn("performer", self._scene())
        self.assertEqual(result["warnings"], ["performer"])
        self.assertIn("in front of the camera", WARNINGS["performer"])

    def test_character_failure_fails_run(self):
        result = self._run(_Fakes(None, character_ok=False))
        self.assertFalse(result["ok"])
        self.assertTrue(result["error"].startswith("No person found"))
        with open(os.path.join(self.out, "result.json"), encoding="utf-8") as fh:
            self.assertFalse(json.load(fh)["ok"])


class CombinedMotionTests(unittest.TestCase):
    def setUp(self):
        self.out = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.out, ignore_errors=True)

    def _run(self, moved=None, check_motion=lambda: None, **kw):
        fakes = _Fakes([_kp(), None])
        calls = []

        def run_motion(video, out_dir, scene_path, stages=None):
            calls.append(scene_path)
            return moved or {"ok": True, "error": None, "motion": os.path.join(out_dir, "motion.json"),
                             "warnings": ["missing"], "timings_s": {"pose": 3.0}, "total_s": 3.0}

        def run_scene(*a, **k):
            calls.append("scene")
            return fakes.run_scene(*a, **k)
        r = run("v.mp4", self.out, frames=2, stages={"reconstruct": fakes.reconstruct}, run_scene=run_scene,
                run_character=fakes.run_character, run_motion=run_motion, check_motion=check_motion, **kw)
        with open(os.path.join(self.out, "result.json"), encoding="utf-8") as fh:
            return r, json.load(fh), calls

    def test_combined_motion_flag(self):
        r, saved, calls = self._run(motion=True)
        self.assertTrue(r["ok"], r["error"])
        self.assertEqual(saved["motion"], os.path.join(self.out, "motion.json"))
        self.assertEqual(calls, ["scene", os.path.join(self.out, "scene.json")])
        self.assertIn("missing", saved["warnings"])
        self.assertEqual(saved["timings_s"]["motion_pose"], 3.0)

    def test_no_motion_without_flag(self):
        def check():
            raise AssertionError("access is checked only with --motion")
        r, saved, calls = self._run(check_motion=check)
        self.assertNotIn("motion", saved)
        self.assertEqual(calls, ["scene"])

    def test_motion_access_is_checked_before_stage_1(self):
        def check():
            raise RuntimeError("SAM 3D Body needs Hugging Face access")
        r, saved, calls = self._run(motion=True, check_motion=check)
        self.assertFalse(r["ok"])
        self.assertIn("Hugging Face access", saved["error"])
        self.assertEqual(calls, [])

    def test_motion_failure_keeps_the_scene(self):
        moved = {"ok": False, "error": "CUDA out of memory", "motion": None, "warnings": [], "timings_s": {"detect": 1.0}}
        r, saved, calls = self._run(motion=True, moved=moved)
        self.assertTrue(r["ok"], r["error"])
        self.assertEqual(saved["scene"], os.path.join(self.out, "scene.json"))
        self.assertNotIn("motion", saved)
        self.assertIn("motion_failed", saved["warnings"])
        self.assertEqual(saved["motion_error"], "CUDA out of memory")


if __name__ == "__main__":
    unittest.main()
