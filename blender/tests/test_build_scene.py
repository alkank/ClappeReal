import math
import unittest

import bpy
from mathutils import Vector

from clappereal import build_scene
from common import FIXTURE, fixture_copy


def _vec(test, a, b, places=4):
    for x, y in zip(a, b):
        test.assertAlmostEqual(x, y, places=places)


class BuildSceneTests(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_camera_rotation_looks_along_forward(self):
        m = build_scene.camera_rotation((0, 1, 0), (0, 0, 1)).to_matrix()
        _vec(self, m @ Vector((0, 0, -1)), (0, 1, 0))  # Blender cameras look down local -Z
        _vec(self, m @ Vector((0, 1, 0)), (0, 0, 1))   # local +Y is up
        m = build_scene.camera_rotation((1, 0, 0), (0, 0, 1)).to_matrix()
        _vec(self, m @ Vector((0, 0, -1)), (1, 0, 0))

    def test_build_fixture_creates_room_camera(self):
        r = build_scene.build(FIXTURE, "sample")
        s = r.scene
        self.assertEqual(len(s.collection.children["Room"].objects), 3)
        cam = s.objects["Film_Camera"]
        self.assertIs(s.camera, cam)
        self.assertEqual((s.frame_start, s.frame_end), (1, 4))
        self.assertEqual(s.render.fps, 24)
        self.assertEqual((s.render.resolution_x, s.render.resolution_y), (64, 48))
        s.frame_set(4)  # clip frame 13
        self.assertAlmostEqual(cam.matrix_world.translation.x, 0.3, places=3)
        s.frame_set(1)
        _vec(self, cam.matrix_world.to_3x3() @ Vector((0, 0, -1)), (0, 1, 0))
        self.assertAlmostEqual(cam.data.lens, 30.0, places=3)
        self.assertEqual(cam.data.sensor_fit, "VERTICAL")
        self.assertAlmostEqual(cam.data.sensor_height, 24.0)
        self.assertEqual(r.cover_frame, 10)

    def test_floor_offset_lowers_camera_at_motion_frames(self):
        def edit(name, data):
            if name == "motion.json":
                for f in data["frames"]:
                    f["floor_offset"] = 0.2
            return data
        s = build_scene.build(fixture_copy(edit), "sample").scene
        cam = s.objects["Film_Camera"]
        for blender_frame in (1, 2, 3, 4):
            s.frame_set(blender_frame)
            self.assertAlmostEqual(cam.matrix_world.translation.z, 1.3, places=3)
        s.frame_set(2)  # clip frame 11: a third of the way from x 0 to 0.3
        self.assertAlmostEqual(cam.matrix_world.translation.x, 0.1, places=3)

    def test_part_yaw_turns_counter_clockwise_about_z(self):
        def edit(name, data):
            if name == "scene.json":
                data["parts"][1]["yaw_deg"] = 30
            return data
        s = build_scene.build(fixture_copy(edit), "sample").scene
        cube = s.collection.children["Room"].objects[1]
        self.assertAlmostEqual(cube.rotation_euler.z, math.radians(30), places=5)

    def test_fractional_fps_uses_fps_base(self):
        def edit(name, data):
            if name == "scene.json":
                data["clip"]["fps"] = 23.976
            return data
        s = build_scene.build(fixture_copy(edit), "sample").scene
        self.assertEqual(s.render.fps, 24)
        self.assertAlmostEqual(s.render.fps / s.render.fps_base, 23.976, places=4)

    def test_build_twice_keeps_user_scene(self):
        user = bpy.context.window.scene if bpy.context.window else bpy.context.scene
        bpy.ops.mesh.primitive_cube_add()
        before = len(user.objects)
        a = build_scene.build(FIXTURE, "sample")
        b = build_scene.build(FIXTURE, "sample")
        self.assertIn(user.name, bpy.data.scenes)
        self.assertEqual(len(user.objects), before)
        self.assertNotEqual(a.scene.name, b.scene.name)
        self.assertTrue(a.scene.name.startswith("sample_"))


class EditableRoomTests(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_each_part_has_its_own_mesh_at_its_size(self):
        a = build_scene.build(FIXTURE, "sample").scene
        b = build_scene.build(FIXTURE, "sample").scene
        parts = [o for s in (a, b) for c in s.collection.children for o in c.objects]
        self.assertEqual(len(parts), 6)
        self.assertEqual(len({o.data.name for o in parts}), 6)  # editing one box moves no other
        for o in parts:
            _vec(self, o.scale, (1, 1, 1))
        size = build_scene.files.load_scene(FIXTURE + "/scene.json")["parts"][0]["size"]
        _vec(self, a.collection.children[0].objects[0].dimensions, size)
