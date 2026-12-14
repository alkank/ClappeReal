import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal.stats import StepClock, markdown_row, parse_nvidia_smi  # noqa: E402


class ParseNvidiaSmiTests(unittest.TestCase):
    def test_reads_name_memory_and_driver(self):
        gpus = parse_nvidia_smi("NVIDIA GeForce RTX 3060 Laptop GPU, 6144, 621.47\n")
        self.assertEqual(gpus, [{"name": "NVIDIA GeForce RTX 3060 Laptop GPU", "vram_mb": 6144, "driver": "621.47"}])

    def test_several_gpus_and_blank_lines(self):
        gpus = parse_nvidia_smi("A, 8192, 1\n\nB, 24576, 1\n")
        self.assertEqual([g["name"] for g in gpus], ["A", "B"])

    def test_garbage_gives_empty_list(self):
        self.assertEqual(parse_nvidia_smi("command not found"), [])


class StepClockTests(unittest.TestCase):
    def test_laps_measure_each_step_and_total(self):
        ticks = iter([100.0, 112.5, 400.0, 401.0])
        clock = StepClock(now=lambda: next(ticks))
        clock.lap("ingest")
        clock.lap("body_solve")
        clock.lap("export")
        self.assertEqual(clock.timings, {"ingest": 12.5, "body_solve": 287.5, "export": 1.0})
        self.assertEqual(clock.total, 301.0)


class MarkdownRowTests(unittest.TestCase):
    def test_row_shows_clip_steps_and_total_in_minutes(self):
        run = {
            "take": "clip_20261214_174417",
            "target": "/MetaHumanBodyTracker/SKM_Body.SKM_Body",
            "clip": {"frames": 144, "fps": 24.0, "seconds": 6.0},
            "timings_s": {"ingest": 20.0, "body_solve": 330.0, "export": 4.0, "scene": 3.0},
            "total_s": 357.0,
            "body_frames": 143,
            "machine": {"cpu": "CPU X", "ram_gb": 16, "gpus": [{"name": "GPU Y", "vram_mb": 6144}]},
        }
        row = markdown_row(run)
        for part in ("clip_20261214_174417", "SKM_Body", "6.0 s", "143/144", "0:20", "5:30", "5:57", "GPU Y 6 GB", "16 GB"):
            self.assertIn(part, row)
        self.assertTrue(row.startswith("|") and row.endswith("|"))


if __name__ == "__main__":
    unittest.main()
