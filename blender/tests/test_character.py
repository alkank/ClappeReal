import math
import unittest

import bpy
from mathutils import Quaternion, Vector

from clappereal import build_scene, character
from common import FIXTURE, fixture_copy

FOOT = character.FOOT_HEIGHT


def _vec(test, a, b, places=3):
    for x, y in zip(a, b):
        test.assertAlmostEqual(x, y, places=places)


def _seg(length):
    return {"length_m": length, "used": length is not None}


class LengthsTests(unittest.TestCase):
    def test_lengths_follow_motion_body(self):
        c = {"segments": {"upper_arm": _seg(0.30), "forearm": _seg(None)}}
        l = character.lengths(c, 1.06)
        k = (1.06 - FOOT) / (0.3905 + 0.4256)
        self.assertAlmostEqual(l["upper_arm"], 0.30, places=5)
        self.assertAlmostEqual(l["forearm"], 0.2235 * k, places=5)
        self.assertAlmostEqual(l["neck_head"], 0.1787 * k, places=5)
        self.assertAlmostEqual(FOOT + l["thigh"] + l["shin"], 1.06, places=5)

    def test_lengths_no_motion_keep_mannequin(self):
        self.assertAlmostEqual(character.lengths(None, None)["forearm"], 0.2235, places=6)

    def test_one_leg_segment_measured_fills_the_leg(self):
        l = character.lengths({"segments": {"thigh": _seg(0.45)}}, 0.95)
        self.assertAlmostEqual(l["thigh"], 0.45, places=5)
        self.assertAlmostEqual(FOOT + l["thigh"] + l["shin"], 0.95, places=5)


class CharacterTests(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def _posed(self, arm, name):
        pb = arm.pose.bones[name]
        m = arm.matrix_world @ pb.matrix
        return m.translation.copy(), (m.to_3x3() @ Vector((0, 1, 0))).normalized()

    def test_identity_deltas_give_rest_pose(self):
        s = build_scene.build(FIXTURE, "sample").scene
        arm = s.objects["Character"]
        self.assertEqual(len(arm.pose.bones), 21)
        s.frame_set(2)
        for pb in arm.pose.bones:
            self.assertLess(pb.rotation_quaternion.rotation_difference(Quaternion()).angle, 1e-4, pb.name)
        _, d = self._posed(arm, "LeftLowerArm")
        _vec(self, d, (-1, 0, 0))  # T-pose, left arm along -x

    def test_delta_rotates_world_orientation(self):
        quarter = [math.cos(math.pi / 4), 0, 0, math.sin(math.pi / 4)]  # 90 degrees about +z

        def edit(name, data):
            if name == "motion.json":
                data["frames"][1]["rotations"][data["bones"].index("LeftLowerArm")] = quarter
            return data
        s = build_scene.build(fixture_copy(edit), "sample").scene
        arm = s.objects["Character"]
        s.frame_set(2)  # clip frame 11
        head, d = self._posed(arm, "LeftLowerArm")
        _vec(self, d, (0, -1, 0))
        hand, hand_dir = self._posed(arm, "LeftHand")
        length = arm.data.bones["LeftLowerArm"].length
        _vec(self, hand, head + Vector((0, -1, 0)) * length)  # the hand's position follows the forearm
        _vec(self, hand_dir, (-1, 0, 0))  # its own delta is identity: world orientation stays at rest

    def test_hips_follow_root(self):
        s = build_scene.build(FIXTURE, "sample").scene
        arm = s.objects["Character"]
        for blender_frame, root in ((1, (0, 2.5, 0.9)), (4, (0, 2.35, 0.9))):
            s.frame_set(blender_frame)
            _vec(self, self._posed(arm, "Hips")[0], root)

    def test_no_motion_places_character_at_performer(self):
        out = fixture_copy(lambda name, data: None if name == "motion.json" else data)
        r = build_scene.build(out, "sample")
        arm = r.scene.objects["Character"]
        self.assertIn(build_scene.NO_MOTION_WARNING, r.warnings)
        _vec(self, arm.matrix_world.translation, (0, 2.5, 0))
        _vec(self, arm.matrix_world.to_3x3() @ Vector((0, 1, 0)), (0, -1, 0))  # facing [0, -1, 0]
        self.assertTrue(any(o.parent is arm for o in r.scene.objects))  # gray capsules on the bones

    def test_capsules_are_smooth_shaded(self):
        s = build_scene.build(FIXTURE, "sample").scene
        caps = [o for o in s.objects if o.parent is s.objects["Character"]]
        self.assertEqual(len(caps), 19)  # as Unity: no capsule on the toes
        self.assertTrue(all(all(p.use_smooth for p in o.data.polygons) for o in caps))

    def test_no_performer_stands_in_front_of_camera(self):
        def edit(name, data):
            if name == "scene.json":
                data.pop("performer")
            return None if name == "motion.json" else data
        r = build_scene.build(fixture_copy(edit), "sample")
        self.assertIn(character.NO_PERFORMER_WARNING, r.warnings)
        _vec(self, r.scene.objects["Character"].matrix_world.translation, (0, 3, 0))
