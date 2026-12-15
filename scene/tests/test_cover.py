import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import cv2
import numpy as np

from clappereal_scene.cover import GAP, compose


class ComposeTests(unittest.TestCase):
    def test_compose_side_by_side(self):
        film = np.full((100, 200, 3), 50, np.uint8)
        unreal = np.full((50, 80, 3), 200, np.uint8)
        out = compose(film, unreal)
        self.assertEqual(out.shape[0], 438)
        self.assertEqual(out.shape[1], 876 + GAP + 701)  # 200 and 80 wide, both scaled to 438 high
        self.assertEqual(int(out[200, 10, 0]), 50)
        self.assertEqual(int(out[200, -10, 0]), 200)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_cli_writes_jpg(self):
        video = os.path.join(self.dir, "clip.avi")
        w = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"MJPG"), 24, (64, 48))
        for v in (10, 120, 240):
            w.write(np.full((48, 64, 3), v, np.uint8))
        w.release()
        shot = os.path.join(self.dir, "unreal.png")
        cv2.imwrite(shot, np.full((72, 128, 3), 30, np.uint8))
        out = os.path.join(self.dir, "cover.jpg")
        env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(__file__), ".."))
        r = subprocess.run([sys.executable, "-m", "clappereal_scene.cover", video, "1", shot, out],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        img = cv2.imread(out)
        self.assertEqual(img.shape[0], 438)
        self.assertAlmostEqual(int(img[200, 20, 0]), 120, delta=12)  # frame 1, not frame 0


if __name__ == "__main__":
    unittest.main()
