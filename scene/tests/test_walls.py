import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal_scene.geometry import CameraPose  # noqa: E402
from clappereal_scene.walls import fit_walls, floor_part, near_face, opening_part  # noqa: E402

# camera 1.13 m up, looking along +y (OpenCV axes: x right, y down, z forward -> world x, -z, y)
CAM = CameraPose(0, np.array([0, 0, 1.13]), np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]), 450, 450, 259, 146, 518, 294)


def _plane_y(y, x0, x1, z0, z1, step=0.02):
    x, z = np.meshgrid(np.arange(x0, x1, step), np.arange(z0, z1, step))
    p = np.c_[x.ravel(), np.full(x.size, y), z.ravel()]
    return p, np.tile([0, -1.0, 0], (len(p), 1))


class FitWallsTests(unittest.TestCase):
    def test_back_wall_extent(self):
        p, n = _plane_y(4.2, -1.6, 3.4, 0, 2.7)
        walls = fit_walls(p, n, [CAM])
        self.assertEqual([w.name for w in walls], ["wall_back"])
        w = walls[0]
        self.assertEqual(w.kind, "wall")
        self.assertAlmostEqual(w.center[0], 0.9, delta=0.05)
        self.assertAlmostEqual(w.size[0], 4.9, delta=0.1)  # 1-99 percentile of a 5 m span
        self.assertAlmostEqual(w.size[2], 2.7, delta=0.05)
        self.assertAlmostEqual(near_face(w), 4.2, delta=0.01)

    def test_plane_behind_the_camera_is_rejected(self):
        p1, n1 = _plane_y(4.2, -1.6, 3.4, 0, 2.7)
        p2, n2 = _plane_y(-1.0, -1.6, 3.4, 0, 2.7)
        walls = fit_walls(np.vstack([p1, p2]), np.vstack([n1, n2]), [CAM])
        self.assertEqual([w.name for w in walls], ["wall_back"])

    def test_parallel_layers_of_one_noisy_wall_merge(self):
        layers = [_plane_y(y, -1.6, 3.4, 0, 2.7, step=0.04) for y in (4.1, 4.2, 4.3)]
        walls = fit_walls(np.vstack([p for p, _ in layers]), np.vstack([n for _, n in layers]), [CAM])
        self.assertEqual([w.name for w in walls], ["wall_back"])
        self.assertAlmostEqual(near_face(walls[0]), 4.2, delta=0.02)


class OpeningTests(unittest.TestCase):
    def setUp(self):
        p, n = _plane_y(4.2, -1.6, 3.4, 0, 2.7)
        self.walls = fit_walls(p, n, [CAM])

    def test_opening_seen_edge_on_is_dropped(self):
        z = np.arange(0.0, 2.0, 0.02)
        pts = np.c_[np.full(z.size, 1.0), np.full(z.size, 4.2), z]  # no width at all
        self.assertIsNone(opening_part(pts, "door", 0, self.walls))

    def test_window_on_the_back_wall(self):
        x, z = np.meshgrid(np.arange(2.6, 3.3, 0.02), np.arange(1.3, 2.2, 0.02))
        pts = np.c_[x.ravel(), np.full(x.size, 4.2), z.ravel()]
        o = opening_part(pts, "window", 0, self.walls)
        self.assertEqual((o.name, o.kind, o.label), ("window_0", "opening", "window"))
        np.testing.assert_allclose(o.center, [2.95, 4.2, 1.75], atol=0.03)

    def test_window_far_from_any_wall_is_dropped(self):
        pts = np.c_[np.full(50, 1.0), np.full(50, 3.2), np.linspace(1, 2, 50)]
        self.assertIsNone(opening_part(pts, "window", 0, self.walls))


class FloorPartTests(unittest.TestCase):
    def test_floor_stops_at_the_back_wall(self):
        p, n = _plane_y(4.2, -1.6, 3.4, 0, 2.7)
        walls = fit_walls(p, n, [CAM])
        x, y = np.meshgrid(np.arange(-1.5, 3.3, 0.05), np.arange(1.0, 5.0, 0.05))
        floor = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
        f = floor_part(floor, walls)
        self.assertEqual((f.name, f.kind), ("floor", "floor"))
        self.assertLessEqual(f.center[1] + f.size[1] / 2, 4.2 + 1e-6)
        self.assertAlmostEqual(f.center[2] + f.size[2] / 2, 0.0, places=6)

    def test_wall_in_front_of_the_floor_does_not_cut_it(self):
        p, n = _plane_y(0.8, -1.6, 3.4, 0, 2.7)  # a "back wall" nearer than every floor point (a misfit)
        walls = fit_walls(p, n, [CAM])
        x, y = np.meshgrid(np.arange(-1.5, 3.3, 0.05), np.arange(1.0, 5.0, 0.05))
        f = floor_part(np.c_[x.ravel(), y.ravel(), np.zeros(x.size)], walls)
        self.assertTrue((f.size > 0).all(), f.size)
        self.assertGreater(f.size[1], 3.5)


if __name__ == "__main__":
    unittest.main()
