import os
import unittest
from datetime import datetime

from clappereal import jobs

PY = r"C:\cr\scene\.venv\Scripts\python.exe"


class JobsTests(unittest.TestCase):
    def test_arguments_keep_path_whole(self):
        args = jobs.stage1_args(PY, r"C:\My Clips\take[1] ç.mp4", "C:\\out\\")
        self.assertEqual(args, [PY, "-m", "clappereal_scene.combined", r"C:\My Clips\take[1] ç.mp4", "C:\\out\\", "--motion"])

    def test_cover_args(self):
        self.assertEqual(jobs.cover_args(PY, "v.mp4", 12, "a.png", "c.jpg"),
                         [PY, "-m", "clappereal_scene.cover", "v.mp4", "12", "a.png", "c.jpg"])

    def test_out_dir_stem_rule(self):
        now = datetime(2026, 12, 18, 10, 15, 0)
        self.assertEqual(jobs.out_dir(r"C:\Out", r"D:\v\My Clip (final).mp4", now),
                         os.path.join(r"C:\Out", "My_Clip_final_20261218_101500"))
        self.assertTrue(os.path.basename(jobs.out_dir(r"C:\Out", "ççç.mp4", now)).startswith("video_"))

    def test_summary_lists(self):
        text = jobs.summary_text({"ok": True, "warnings": ["missing", "something_new"], "total_s": 270.5,
                                  "timings_s": {"reconstruct": 60, "motion_pose": 52}},
                                 "seraph_20261218_101500", r"C:\out\cover.jpg", {"height_m": 1.75, "sized": True},
                                 ["missing"])
        for line in ("Warning: the performer was not found in some frames", "Warning: something_new",
                     "Measured height: 1.75 m", r"Cover: C:\out\cover.jpg",
                     "Done in 270.5 s (reconstruct 60 s, motion_pose 52 s).", "Scene: seraph_20261218_101500"):
            self.assertIn(line, text)
        self.assertEqual(text.count("the performer was not found"), 1)
        self.assertNotIn("not used for sizing", text)

    def test_summary_notes_a_converted_video_first(self):
        text = jobs.summary_text({"ok": True, "prepared": {"note": "the clip was cut"}, "warnings": ["missing"]},
                                 "a", None, None, [])
        self.assertTrue(text.startswith("Note: the clip was cut\nWarning: "))

    def test_clip_for_is_the_clip_stage1_used(self):
        self.assertEqual(jobs.clip_for({"video": r"C:\out\seraph.mp4"}, r"D:\v\seraph.mp4"), r"C:\out\seraph.mp4")
        self.assertEqual(jobs.clip_for({}, r"D:\v\seraph.mp4"), r"D:\v\seraph.mp4")

    def test_summary_failure(self):
        self.assertEqual(jobs.summary_text({"ok": False, "error": "No person found in the shot"}, None, None, None, []),
                         "ClappeReal: No person found in the shot")

    def test_summary_motion_failed_names_error(self):
        text = jobs.summary_text({"ok": True, "warnings": ["motion_failed"], "motion_error": "CUDA out of memory"},
                                 "a", None, None, [])
        self.assertIn("Warning: the body motion could not be made; the scene is built without it", text)
        self.assertIn("Motion error: CUDA out of memory", text)

    def test_free_gpu_mb(self):
        self.assertEqual(jobs.free_gpu_mb("1544 MiB, 6144 MiB\n"), 4600)
        self.assertIsNone(jobs.free_gpu_mb(""))
        self.assertIsNone(jobs.free_gpu_mb("garbage"))

    def test_check_folder(self):
        self.assertIn("File > ClappeReal > Settings", jobs.check_folder(""))
        self.assertIn("scene/pyproject.toml is missing", jobs.check_folder(os.path.dirname(__file__)))
        repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.assertIsNone(jobs.check_folder(repo))  # this clone has scene/.venv
        self.assertEqual(jobs.python_exe("C:/cr"), os.path.join("C:/cr", "scene", ".venv", "Scripts", "python.exe"))
