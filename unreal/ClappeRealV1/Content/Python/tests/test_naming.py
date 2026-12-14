import os
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal.naming import run_names, validate_video  # noqa: E402


class ValidateVideoTests(unittest.TestCase):
    def test_missing_file_raises(self):
        with self.assertRaises(ValueError):
            validate_video("C:/yok/boyle-bir-video.mp4")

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


class RunNamesTests(unittest.TestCase):
    def test_names_are_timestamped(self):
        names = run_names("C:/v/kol adim.mp4", datetime(2026, 12, 14, 9, 5, 7))
        base = "/Game/ClappeReal/kol_adim_20261214_090507"
        self.assertEqual(names.animation, base + "/A_kol_adim")
        self.assertEqual(names.capture_data, base + "/CD_kol_adim")
        self.assertEqual(names.performance, base + "/PERF_kol_adim")
        self.assertEqual(names.sequence, base + "/LS_kol_adim")
        self.assertEqual(names.level, base + "/MAP_kol_adim")
        self.assertEqual(names.folder, base)
        self.assertEqual(names.take, "kol_adim_20261214_090507")

    def test_two_runs_differ(self):
        a = run_names("C:/v/klip.mp4", datetime(2026, 12, 14, 9, 0, 0))
        b = run_names("C:/v/klip.mp4", datetime(2026, 12, 14, 9, 0, 1))
        self.assertNotEqual(a.sequence, b.sequence)

    def test_unsafe_characters_are_replaced(self):
        names = run_names("C:/v/Çekim #1 (son).mov", datetime(2026, 1, 2, 3, 4, 5))
        self.assertRegex(names.take, r"^[A-Za-z0-9_]+$")


if __name__ == "__main__":
    unittest.main()
