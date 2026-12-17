import os
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal.naming import character_run_names, combined_run_names, run_names, run_time, scene_run_names, validate_video  # noqa: E402,E501


class ValidateVideoTests(unittest.TestCase):
    def test_missing_file_raises(self):
        with self.assertRaises(ValueError):
            validate_video("C:/missing/no-such-video.mp4")

    def test_bad_extension_raises(self):
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            path = f.name
        try:
            with self.assertRaises(ValueError):
                validate_video(path)
        finally:
            os.remove(path)

    def test_valid_video_returns_forward_slash_path(self):
        with tempfile.NamedTemporaryFile(suffix=".MP4", delete=False) as f:
            path = f.name
        try:
            result = validate_video(path)
            self.assertNotIn("\\", result)
            self.assertTrue(os.path.isabs(result))
        finally:
            os.remove(path)


class CombinedRunNamesTests(unittest.TestCase):
    def test_combined_run_names(self):
        names = combined_run_names("C:/v/arm step.mp4", datetime(2026, 12, 14, 9, 5, 7))
        base = "/Game/ClappeReal/arm_step_20261214_090507_combined"
        self.assertEqual((names.take, names.folder), ("arm_step_20261214_090507_combined", base))
        self.assertEqual(names.level, base + "/MAP_arm_step_combined")
        self.assertEqual(names.sequence, base + "/LS_arm_step_combined")


class RunNamesTests(unittest.TestCase):
    def test_names_are_timestamped(self):
        names = run_names("C:/v/arm step.mp4", datetime(2026, 12, 14, 9, 5, 7))
        base = "/Game/ClappeReal/arm_step_20261214_090507"
        self.assertEqual(names.animation, base + "/A_arm_step")
        self.assertEqual(names.capture_data, base + "/CD_arm_step")
        self.assertEqual(names.performance, base + "/PERF_arm_step")
        self.assertEqual(names.sequence, base + "/LS_arm_step")
        self.assertEqual(names.level, base + "/MAP_arm_step")
        self.assertEqual(names.folder, base)
        self.assertEqual(names.take, "arm_step_20261214_090507")

    def test_two_runs_differ(self):
        a = run_names("C:/v/clip.mp4", datetime(2026, 12, 14, 9, 0, 0))
        b = run_names("C:/v/clip.mp4", datetime(2026, 12, 14, 9, 0, 1))
        self.assertNotEqual(a.sequence, b.sequence)

    def test_unsafe_characters_are_replaced(self):
        names = run_names("C:/v/Çekim #1 (son).mov", datetime(2026, 1, 2, 3, 4, 5))
        self.assertRegex(names.take, r"^[A-Za-z0-9_]+$")


class SceneRunNamesTests(unittest.TestCase):
    def test_scene_names(self):
        names = scene_run_names("C:/x/My Clip.mp4", datetime(2026, 12, 14, 18, 0, 0))
        base = "/Game/ClappeReal/My_Clip_20261214_180000_scene"
        self.assertEqual(names.take, "My_Clip_20261214_180000_scene")
        self.assertEqual(names.folder, base)
        self.assertTrue(names.level.endswith("/MAP_My_Clip_scene"))
        self.assertEqual(names.level, base + "/MAP_My_Clip_scene")
        self.assertEqual(names.sequence, base + "/LS_My_Clip_scene")

    def test_character_run_names(self):
        names = character_run_names("C:/x/My Clip.mp4", datetime(2026, 12, 15, 9, 30, 0))
        base = "/Game/ClappeReal/My_Clip_20261215_093000_character"
        self.assertEqual(names.take, "My_Clip_20261215_093000_character")
        self.assertEqual(names.folder, base)
        self.assertEqual(names.sized_mesh, base + "/SKM_sized_My_Clip")
        self.assertEqual(names.capture_data, base + "/CD_My_Clip")
        self.assertEqual(names.performance, base + "/PERF_My_Clip")
        self.assertEqual(names.face_performance, base + "/PERF_face_My_Clip")
        self.assertEqual(names.body_animation, base + "/A_My_Clip")
        self.assertEqual(names.mannequin_animation, base + "/A_mannequin_My_Clip")
        self.assertEqual(names.face_animation, base + "/A_face_My_Clip")
        self.assertEqual(names.sequence, base + "/LS_My_Clip_character")
        self.assertEqual(names.level, base + "/MAP_My_Clip_character")

    def test_the_script_s_timestamp_names_the_run(self):
        names = scene_run_names("C:/x/My Clip.mp4", run_time("20261215_093000"))
        self.assertEqual(names.take, "My_Clip_20261215_093000_scene")

    def test_a_bad_timestamp_raises(self):
        with self.assertRaises(ValueError):
            run_time("yesterday")


if __name__ == "__main__":
    unittest.main()
