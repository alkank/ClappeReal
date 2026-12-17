import unittest

import numpy as np

from clappereal_scene import motion_math as mm


def _key(frame, position, forward, up=(0, 0, 1)):
    return {"frame": frame, "position": list(position), "forward": list(forward), "up": list(up), "focal_mm": 30.0}


def _qz(deg):
    a = np.radians(deg) / 2
    return np.array([np.cos(a), 0, 0, np.sin(a)])


class CameraTest(unittest.TestCase):
    keys = [_key(0, (0, 0, 1), (0, 1, 0)), _key(10, (1, 0, 1), (1, 0, 0))]

    def test_camera_at_hits_keys_and_halfway(self):
        R, p = mm.camera_at(self.keys, 0)
        np.testing.assert_allclose(p, (0, 0, 1))
        np.testing.assert_allclose(R[:, 2], (0, 1, 0), atol=1e-9)  # camera z (forward) in the world
        R, p = mm.camera_at(self.keys, 5)
        np.testing.assert_allclose(p, (0.5, 0, 1))
        half = np.array([1, 1, 0]) / np.sqrt(2)
        np.testing.assert_allclose(R[:, 2], half, atol=1e-9)

    def test_camera_at_clamps_outside_keys(self):
        for frame, key in ((-3, 0), (20, 1)):
            R, p = mm.camera_at(self.keys, frame)
            np.testing.assert_allclose(p, self.keys[key]["position"])
            np.testing.assert_allclose(R[:, 2], self.keys[key]["forward"], atol=1e-9)

    def test_to_world_point_ahead(self):
        R, p = mm.camera_at(self.keys, 0)  # at (0,0,1) looking +y, up +z
        np.testing.assert_allclose(mm.to_world(R, p, [0, 0, 2]), (0, 2, 1), atol=1e-9)
        np.testing.assert_allclose(mm.to_world(R, p, [1, 0, 2]), (1, 2, 1), atol=1e-9)
        np.testing.assert_allclose(mm.to_world(R, p, [0, 1, 2]), (0, 2, 0), atol=1e-9)  # OpenCV y is down


class SmoothTest(unittest.TestCase):
    def test_smooth_removes_spike_keeps_ramp(self):
        ramp = np.linspace(0, 3, 31)[:, None]
        spiky = ramp.copy()
        spiky[15] += 1.0
        out = mm.smooth(spiky, np.zeros(31, bool), window=7)
        self.assertLess(abs(out[15, 0] - ramp[15, 0]), 0.35)
        slope = (out[25, 0] - out[5, 0]) / 20
        self.assertAlmostEqual(slope, 0.1, delta=0.005)

    def test_smooth_fills_missing_with_last_seen(self):
        v = np.array([[0.0], [1.0], [99.0], [99.0], [1.0]])
        missing = np.array([False, False, True, True, False])
        out = mm.smooth(v, missing, window=1)
        np.testing.assert_allclose(out[:, 0], [0, 1, 1, 1, 1])

    def test_smooth_quaternions_sign_flip(self):
        q = _qz(30)
        qs = np.array([q if i % 2 == 0 else -q for i in range(9)])[:, None, :]  # frames x bones x 4
        out = mm.smooth_quaternions(qs, np.zeros(9, bool), window=5)
        self.assertTrue((out[:, 0, 0] > 0).all())
        np.testing.assert_allclose(out[:, 0], np.tile(q, (9, 1)), atol=1e-9)


class GroundTest(unittest.TestCase):
    def test_ground_puts_lower_foot_on_floor(self):
        roots = np.array([[0, 0, 1.0]] * 5)
        out = mm.ground(roots, np.full(5, 0.1))
        np.testing.assert_allclose(out[:, 2], 0.9)
        np.testing.assert_allclose(out[:, :2], 0)


class MotionFileTest(unittest.TestCase):
    def _motion(self, **kw):
        n = len(mm.BONES)
        frames = [3, 4, 5]
        args = dict(fps=24.0, shot=[3, 5], frames=frames, roots=np.zeros((3, 3)),
                    rotations=np.tile([1.0, 0, 0, 0], (3, n, 1)), missing=[], warnings=[])
        args.update(kw)
        return mm.build_motion(**args)

    def test_bones_are_unity_humanoid_names(self):
        self.assertEqual(len(mm.BONES), 21)
        self.assertEqual(mm.BONES[0], "Hips")
        self.assertIn("LeftLowerArm", mm.BONES)

    def test_build_motion_validates(self):
        m = self._motion()
        self.assertEqual(mm.validate_motion(m), [])
        self.assertEqual(m["version"], 1)
        self.assertEqual([f["frame"] for f in m["frames"]], [3, 4, 5])
        self.assertEqual(len(m["frames"][0]["rotations"]), 21)

    def test_validate_motion_names_problems(self):
        m = self._motion()
        m["frames"][1]["rotations"] = m["frames"][1]["rotations"][:5]
        m["frames"][2]["frame"] = 9
        m["frames"][0]["rotations"][0] = [2.0, 0, 0, 0]
        errors = " | ".join(mm.validate_motion(m))
        self.assertIn("frame 4", errors)
        self.assertIn("frame 9", errors)
        self.assertIn("frame 3", errors)


if __name__ == "__main__":
    unittest.main()
