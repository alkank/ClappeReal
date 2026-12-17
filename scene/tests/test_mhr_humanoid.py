import unittest

import numpy as np

from clappereal_scene import mhr_humanoid as mh
from clappereal_scene import motion_math as mm


def _rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def _angle(q):
    return np.degrees(2 * np.arccos(min(1.0, abs(q[0]))))


def _random_rest(seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(mh.JOINT_COUNT):
        q = rng.normal(size=4)
        out.append(mm.matrix_from_quat(q / np.linalg.norm(q)))
    return np.array(out)


class ToHumanoidTest(unittest.TestCase):
    def test_mhr_zero_pose_is_identity(self):
        rest = _random_rest()
        out = mh.to_humanoid(rest, rest)
        self.assertEqual(out.shape, (21, 4))
        np.testing.assert_allclose(np.abs(out[:, 0]), 1, atol=1e-9)

    def test_mhr_elbow_bend_maps_to_lower_arm(self):
        rest = _random_rest(1)
        pose = rest.copy()
        bend = _rot("z", 90)
        for joint in ("l_lowarm", "l_wrist"):  # the wrist inherits the elbow in world space
            i = mh.MHR_INDEX[joint]
            pose[i] = bend @ rest[i]
        out = mh.to_humanoid(pose, rest)
        for name, q in zip(mm.BONES, out):
            expected = 90 if name in ("LeftLowerArm", "LeftHand") else 0
            self.assertAlmostEqual(_angle(q), expected, places=6, msg=name)


class TPoseTest(unittest.TestCase):
    def _rest_positions(self):
        pos = np.zeros((mh.JOINT_COUNT, 3))
        pos[:, 1] = 1.0
        # an A-pose left arm: shoulder at (0.2, 1.4), elbow 45° down and out, wrist and hand further along
        for name, xy in {"l_clavicle": (0.03, 1.4), "l_uparm": (0.2, 1.4), "l_lowarm": (0.4, 1.2),
                         "l_wrist": (0.6, 1.0), "l_middle1": (0.7, 0.9)}.items():
            pos[mh.MHR_INDEX[name], :2] = xy
        return pos

    def test_corrections_turn_a_pose_arm_level(self):
        pos = self._rest_positions()
        Q = mh.t_pose_corrections(pos)
        self.assertEqual(Q.shape, (21, 3, 3))
        upper = mm.BONES.index("LeftUpperArm")
        d = pos[mh.MHR_INDEX["l_lowarm"]] - pos[mh.MHR_INDEX["l_uparm"]]
        np.testing.assert_allclose(Q[upper] @ (d / np.linalg.norm(d)), (1, 0, 0), atol=1e-9)
        np.testing.assert_allclose(Q[mm.BONES.index("Hips")], np.eye(3))

    def test_world_delta_facing_camera_is_half_turn(self):
        # camera at the origin looking along scene +y; an MHR body with no rotation faces the camera
        keys = [{"frame": 0, "position": [0, 0, 1], "forward": [0, 1, 0], "up": [0, 0, 1], "focal_mm": 30}]
        C, _ = mm.camera_at(keys, 0)
        deltas = np.tile([1.0, 0, 0, 0], (21, 1))
        out = mh.world_deltas(deltas, C, np.tile(np.eye(3), (21, 1, 1)))
        R = mm.matrix_from_quat(out[0])
        np.testing.assert_allclose(R @ [0, 1, 0], (0, -1, 0), atol=1e-9)  # facing the camera
        np.testing.assert_allclose(R @ [0, 0, 1], (0, 0, 1), atol=1e-9)  # still upright


if __name__ == "__main__":
    unittest.main()
