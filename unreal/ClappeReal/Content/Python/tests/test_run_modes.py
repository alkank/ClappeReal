import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal.run_modes import choose_mode, free_memory_mib  # noqa: E402


class FreeMemoryTest(unittest.TestCase):
    def test_free_memory_first_gpu(self):
        self.assertEqual(free_memory_mib("5120, 1024\n300, 7800\n"), 1024)

    def test_free_memory_unreadable(self):
        for text in ("", "N/A, N/A", "nvidia-smi has failed"):
            self.assertIsNone(free_memory_mib(text))


class ChooseModeTest(unittest.TestCase):
    def test_keep_open_when_it_fits(self):
        self.assertEqual(choose_mode("auto", 4000, peak_mib=3000, margin_mib=512)[0], "keep_open")

    def test_restart_when_it_does_not_fit(self):
        mode, reason = choose_mode("auto", 3200, peak_mib=3000, margin_mib=512)
        self.assertEqual(mode, "restart")
        self.assertIn("3200", reason)

    def test_unknown_free_memory_restarts(self):
        self.assertEqual(choose_mode("auto", None)[0], "restart")

    def test_setting_overrides_auto(self):
        self.assertEqual(choose_mode("keep_open", 10)[0], "keep_open")
        self.assertEqual(choose_mode("restart", 99999)[0], "restart")


if __name__ == "__main__":
    unittest.main()
