import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from clappereal_scene.geometry import NoFloorError, camera_in_world, floor_plane, world_alignment  # noqa: E402
from room import BENCH_Y, FLOOR_Y, WALL_Z, YAW_DEG, room  # noqa: E402

ORIGIN = np.zeros(3)


def _angle_deg(a, b):
    return np.degrees(np.arccos(np.clip(np.dot(a, b) / np.linalg.norm(a) / np.linalg.norm(b), -1, 1)))


class FloorPlaneTests(unittest.TestCase):
    def test_floor_is_found_below_the_camera(self):
        pts, nrm = room()
        n, d = floor_plane(pts, nrm)
        self.assertLess(_angle_deg(n, [0, -1, 0]), 1.0)
        self.assertAlmostEqual(abs(d), FLOOR_Y, delta=0.01)

    def test_no_horizontal_points_raises(self):
        pts, nrm = room(with_floor=False)
        with self.assertRaises(NoFloorError) as ctx:
            floor_plane(pts, nrm)
        self.assertTrue(str(ctx.exception).startswith("No floor found"))


class WorldAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.pts, self.nrm = room()
        self.a = world_alignment(self.pts, self.nrm, ORIGIN)
        self.w = self.a.apply(self.pts)

    def test_floor_is_at_zero(self):
        floor = self.w[np.isclose(self.pts @ [0, 1, 0], FLOOR_Y) & (self.nrm[:, 1] < -0.9)]
        self.assertLess(np.abs(floor[:, 2]).max(), 0.01)

    def test_bench_top_height(self):
        bench = self.w[np.isclose(self.pts[:, 1], BENCH_Y)]
        self.assertAlmostEqual(float(bench[:, 2].mean()), FLOOR_Y - BENCH_Y, delta=0.01)

    def test_camera_is_above_the_origin(self):
        np.testing.assert_allclose(self.a.apply(ORIGIN[None])[0], [0, 0, FLOOR_Y], atol=0.01)

    def test_back_wall_is_axis_aligned_in_front(self):
        wall = self.w[np.abs(self.nrm[:, 1]) < 0.1]
        self.assertLess(wall[:, 1].std(), 0.01)
        self.assertGreater(wall[:, 1].mean(), 0)
        self.assertAlmostEqual(float(wall[:, 1].mean()), WALL_Z, delta=0.05)


class CameraInWorldTests(unittest.TestCase):
    def test_identity_camera(self):
        pts, nrm = room()
        a = world_alignment(pts, nrm, ORIGIN)
        K = np.array([[450.0, 0, 259], [0, 450, 146], [0, 0, 1]])
        cam = camera_in_world(np.eye(4), K, (294, 518), 4, a)
        np.testing.assert_allclose(cam.position, [0, 0, FLOOR_Y], atol=0.01)
        fwd = cam.rotation @ [0, 0, 1]
        self.assertLess(abs(fwd[2]), 0.02)  # level
        self.assertAlmostEqual(_angle_deg(fwd, [0, 1, 0]), YAW_DEG, delta=1.0)  # the room is turned by YAW_DEG
        self.assertEqual((cam.width, cam.height, cam.frame), (518, 294, 4))
        self.assertEqual(cam.fx, 450.0)


if __name__ == "__main__":
    unittest.main()
