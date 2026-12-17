import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

import bpy

import clappereal
from clappereal import cover, ops, runner
from common import REPO, fixture_copy


def _alive(pid: int) -> bool:
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    return str(pid) in out


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="clappereal_run_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _wait(self, job, seconds=20):
        end = time.time() + seconds
        while time.time() < end:
            code = job.poll()
            if code is not None:
                return code
            time.sleep(0.1)
        self.fail("process did not finish")

    def test_runner_logs_utf8_and_exit_code(self):
        log = os.path.join(self.tmp, "stage1.log")
        job = runner.Stage1()
        job.start([sys.executable, "-c", "print('ç ok', flush=True); raise SystemExit(3)"], self.tmp, log)
        self.assertEqual(self._wait(job), 3)
        with open(log, encoding="utf-8") as fh:
            self.assertIn("ç ok", fh.read())
        self.assertEqual(job.last_line(), "ç ok")

    def test_cancel_kills_tree_and_removes_out(self):
        out = os.path.join(self.tmp, "out")
        os.makedirs(out)
        pid_file = os.path.join(self.tmp, "child.pid")
        code = ("import subprocess, sys, time\n"
                f"c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                f"open({pid_file!r}, 'w').write(str(c.pid))\n"
                "time.sleep(60)\n")
        job = runner.Stage1()
        job.start([sys.executable, "-c", code], self.tmp, os.path.join(out, "stage1.log"))
        end = time.time() + 15
        while not os.path.exists(pid_file) and time.time() < end:
            time.sleep(0.1)
        child = int(open(pid_file).read())
        job.cancel()
        ops.cancel_cleanup(out)
        time.sleep(1)
        self.assertFalse(_alive(job.pid))
        self.assertFalse(_alive(child))
        self.assertFalse(os.path.exists(out))


class StopActiveTests(RunnerTests):
    def _start(self):
        out = os.path.join(self.tmp, "out")
        os.makedirs(out)
        job = runner.Stage1()
        job.start([sys.executable, "-c", "import time; time.sleep(60)"], self.tmp, os.path.join(out, "stage1.log"))
        ops.track(job, out)
        return job, out

    def test_loading_a_file_stops_the_run(self):
        job, out = self._start()
        ops.on_load_pre(None)
        time.sleep(1)
        self.assertFalse(_alive(job.pid))
        self.assertFalse(os.path.exists(out))
        self.assertFalse(ops.CLAPPEREAL_OT_start_run.running)

    def test_cancel_run_operator_stops_the_run(self):
        clappereal.register()
        try:
            job, out = self._start()
            self.assertEqual(bpy.ops.clappereal.cancel_run(), {"FINISHED"})
            time.sleep(1)
            self.assertFalse(_alive(job.pid))
            self.assertFalse(os.path.exists(out))
            self.assertIn(ops.on_load_pre, bpy.app.handlers.load_pre)
        finally:
            clappereal.unregister()
        self.assertNotIn(ops.on_load_pre, bpy.app.handlers.load_pre)


class CoverAndRunTests(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_cover_renders_png_at_film_size(self):
        from clappereal import build_scene
        out = fixture_copy()
        r = build_scene.build(out, "sample")
        png = os.path.join(out, "v.png")
        cover.render(r.scene, r.cover_frame, png)
        img = bpy.data.images.load(png)
        self.assertEqual(tuple(img.size), (64, 48))

    def test_finish_run_builds_and_summarizes(self):
        out = fixture_copy()
        with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as fh:
            json.dump({"ok": True, "warnings": ["missing"], "total_s": 12.5, "timings_s": {"motion_pose": 3}}, fh)
        # the video does not exist, so stage 1's cover step fails: a warning, not a failed run
        text, cover_path, scene = ops.finish_run(REPO, os.path.join(out, "nope.mp4"), out, "sample")
        self.assertIn("Character", scene.objects)
        self.assertIsNone(cover_path)
        self.assertIn("Warning: the performer was not found in some frames", text)
        self.assertIn("Warning: no cover:", text)
        self.assertIn("Scene: " + scene.name, text)

    def test_menu_registered(self):
        clappereal.register()
        try:
            for op in ("whole_scene", "start_run", "setup_stage1", "settings", "summary", "cancel_run"):
                self.assertTrue(hasattr(bpy.ops.clappereal, op), op)
            self.assertTrue(hasattr(bpy.types, "TOPBAR_MT_file_clappereal"))
        finally:
            clappereal.unregister()
