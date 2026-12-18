import math
import os
import unittest

from clappereal import files
from common import FIXTURE, fixture_copy


class FilesTests(unittest.TestCase):
    def test_fixture_loads(self):
        s = files.load_scene(os.path.join(FIXTURE, "scene.json"))
        self.assertEqual(s["clip"]["shot"], [10, 13])
        self.assertEqual(len(s["parts"]), 3)
        m = files.load_motion(os.path.join(FIXTURE, "motion.json"))
        self.assertEqual(len(m["frames"]), 4)
        self.assertAlmostEqual(m["hip_height_m"], 0.9)
        self.assertIsNotNone(files.load_character(os.path.join(FIXTURE, "character", "character.json")))

    def test_missing_motion_is_none(self):
        self.assertIsNone(files.load_motion(os.path.join(FIXTURE, "nope.json")))
        self.assertIsNone(files.load_character(os.path.join(FIXTURE, "nope.json")))

    def _bad(self, change):
        def edit(name, data):
            if name == "motion.json":
                change(data)
            return data
        return os.path.join(fixture_copy(edit), "motion.json")

    def test_nan_root_is_invalid(self):
        path = self._bad(lambda m: m["frames"][1].__setitem__("root", [math.nan, 0, 0]))
        with self.assertRaises(ValueError):
            files.load_motion(path)

    def test_non_unit_quaternion_is_invalid(self):
        path = self._bad(lambda m: m["frames"][0]["rotations"].__setitem__(3, [2.0, 0, 0, 0]))
        with self.assertRaisesRegex(ValueError, "unit quaternions"):
            files.load_motion(path)

    def test_wrong_bones_invalid(self):
        path = self._bad(lambda m: m["bones"].reverse())
        with self.assertRaisesRegex(ValueError, "21 humanoid bones"):
            files.load_motion(path)
