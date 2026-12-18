import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal import jobs  # noqa: E402

VIDEO = "C:/My Clips/take[1] ç.mp4"
SAVED = "C:/proj/Saved/ClappeReal"
TIME = "20261217_101010"


class JobsTest(unittest.TestCase):
    def test_stem_matches_the_scripts(self):
        self.assertEqual(jobs.stem(VIDEO), "take_1")
        self.assertEqual(jobs.stem("C:/a/---.mp4"), "video")
        self.assertEqual(jobs.stem("C:/a/clip.mp4"), "clip")

    def test_out_dirs(self):
        self.assertEqual(jobs.out_dir(SAVED, "C:/a/clip.mp4", "scene", TIME), f"{SAVED}/clip_{TIME}_combined")
        self.assertEqual(jobs.out_dir(SAVED, "C:/a/clip.mp4", "room", TIME), f"{SAVED}/clip_{TIME}_scene")
        self.assertEqual(jobs.out_dir(SAVED, "C:/a/clip.mp4", "character", TIME), f"{SAVED}/clip_{TIME}_character")

    def test_stage1_command_keeps_the_path_whole(self):
        cmd = jobs.stage1_command("scene", "C:/py.exe", VIDEO, "C:/out")
        self.assertEqual(cmd, ["C:/py.exe", "-m", "clappereal_scene.combined", VIDEO, "C:/out", "--frames", "12"])
        self.assertEqual(jobs.stage1_command("room", "p", VIDEO, "o")[2], "clappereal_scene")
        self.assertEqual(jobs.stage1_command("character", "p", VIDEO, "o", frames=8)[2:], [
            "clappereal_scene.character", VIDEO, "o", "--frames", "8"])

    def test_animation_has_no_stage1(self):
        self.assertIsNone(jobs.stage1_command("animation", "p", VIDEO, "o"))

    def test_requests_match_the_scripts(self):
        out = "C:\\proj\\Saved\\ClappeReal\\clip_x"
        self.assertEqual(jobs.request_for("scene", VIDEO, out, TIME, True), {
            "video": VIDEO, "combined": "C:/proj/Saved/ClappeReal/clip_x/result.json", "time": TIME, "keep_open": True})
        self.assertEqual(jobs.request_for("room", VIDEO, out, TIME, False), {
            "video": VIDEO, "scene": "C:/proj/Saved/ClappeReal/clip_x/scene.json",
            "result": "C:/proj/Saved/ClappeReal/clip_x/result.json", "time": TIME, "keep_open": False})
        self.assertEqual(jobs.request_for("character", VIDEO, out, TIME, True), {
            "video": VIDEO, "character": "C:/proj/Saved/ClappeReal/clip_x/character.json",
            "result": "C:/proj/Saved/ClappeReal/clip_x/result.json", "time": TIME, "keep_open": True})

    def test_restart_command_keeps_the_path_whole(self):
        cmd = jobs.restart_command("C:/c/scripts/run-scene.ps1", VIDEO, "C:/My Proj/P.uproject",
                                   "C:/Program Files/Epic Games/UE_5.9", 4242)
        self.assertEqual(cmd, ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               "C:/c/scripts/run-scene.ps1", "-Video", VIDEO, "-Project", "C:/My Proj/P.uproject",
                               "-Engine", "C:/Program Files/Epic Games/UE_5.9", "-EditorPid", "4242", "-KeepOpen"])

    def test_engine_root_from_engine_dir(self):
        self.assertEqual(jobs.engine_root("C:/Program Files/Epic Games/UE_5.9/Engine/"), "C:/Program Files/Epic Games/UE_5.9")
        self.assertEqual(jobs.engine_root("D:\\UE\\Engine"), "D:/UE")

    def test_cover_command(self):
        self.assertEqual(jobs.cover_command("p", VIDEO, 3, "u.png", "c.jpg"),
                         ["p", "-m", "clappereal_scene.cover", VIDEO, "3", "u.png", "c.jpg"])

    def test_combined_request_uses_the_clip_stage1_made(self):
        stage1 = {"ok": True, "character": "C:/s/character/character.json", "video": "C:/s/take[1] ç.mp4",
                  "prepared": {"note": "take[1] ç.mp4 (AV01, 1:46.6) was cut to its longest shot"}}
        r = jobs.combined_request({"video": VIDEO, "combined": "C:/s/result.json", "time": TIME}, stage1)
        self.assertEqual(r["video"], "C:/s/take[1] ç.mp4")
        self.assertEqual(r["result"], "C:/s/result.json")
        self.assertEqual(r["character"], "C:/s/character/character.json")
        self.assertEqual(r["video_note"], "take[1] ç.mp4 (AV01, 1:46.6) was cut to its longest shot")
        self.assertEqual(jobs.stem(r["video"]), jobs.stem(VIDEO))

    def test_combined_request_keeps_the_picked_video_from_an_older_stage1(self):
        r = jobs.combined_request({"video": VIDEO, "combined": "C:/s/result.json"}, {"ok": True})
        self.assertEqual(r["video"], VIDEO)
        self.assertEqual(r["character"], "")
        self.assertEqual(r["video_note"], "")

    def test_summary_text_shows_the_video_note_first(self):
        r = {"ok": True, "video_note": "the clip was cut", "warnings": ["w"], "total_s": 1, "timings_s": {}}
        self.assertTrue(jobs.summary_text(r).startswith("Note: the clip was cut\nWarning: w"))

    def test_summary_text(self):
        r = {"ok": True, "kind": "combined", "measurements": {"height_cm": 178}, "warnings": ["w one", "w two"],
             "placed": {"found": True, "frame": 3}, "timings_s": {"ingest": 8.0, "solve": 300.0}, "total_s": 524.0,
             "level": "/Game/ClappeReal/x/MAP_x", "cover_unreal": "C:/u.png"}
        text = jobs.summary_text(r, cover="C:/out/cover.jpg")
        for part in ("frame 3", "w one", "w two", "524", "height_cm", "MAP_x", "C:/out/cover.jpg"):
            self.assertIn(part, text)
        failed = jobs.summary_text({"ok": False, "error": "no body was tracked", "warnings": ["x"]})
        self.assertEqual(failed, "ClappeReal: no body was tracked")

    def test_summary_text_placed_in_front(self):
        r = {"ok": True, "placed": {"found": False, "frame": 0}, "warnings": [], "timings_s": {}, "total_s": 1}
        self.assertIn("in front of the camera", jobs.summary_text(r))

    def test_file_filter(self):
        self.assertEqual(jobs.file_filter(), "Video (*.avi;*.mkv;*.mov;*.mp4)\0*.avi;*.mkv;*.mov;*.mp4\0\0")


if __name__ == "__main__":
    unittest.main()
