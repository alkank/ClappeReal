import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal.character_math import (BONE_CHAINS, MANNEQUIN_HEIGHT_M, MANNEQUIN_M, bone_scales,  # noqa: E402
                                       contact_check, face_check, planted, try_face)


def _character(sized=True):
    return {"sized": sized, "segments": {
        "thigh": {"length_m": 0.442, "used": True},
        "forearm": {"length_m": None, "used": False, "reason": "seen in 2 frames"},
    }}


class BoneScaleTests(unittest.TestCase):
    def test_bone_scales_only_for_used_segments(self):
        scales = bone_scales(_character(), {"thigh": 0.402, "forearm": 0.2235})
        self.assertAlmostEqual(scales["calf_l"], 0.442 / 0.402, places=4)
        self.assertAlmostEqual(scales["calf_r"], 0.442 / 0.402, places=4)
        self.assertNotIn("hand_l", scales)

    def test_mannequin_lengths_cover_every_chain(self):
        self.assertEqual(set(MANNEQUIN_M), set(BONE_CHAINS))
        self.assertAlmostEqual(MANNEQUIN_M["thigh"], 0.3905)
        self.assertAlmostEqual(MANNEQUIN_HEIGHT_M, 1.68)

    def test_unsized_character_has_no_bone_scales(self):
        self.assertEqual(bone_scales(_character(sized=False), {"thigh": 0.402}), {})


class FaceTests(unittest.TestCase):
    def test_face_failure_leaves_head_still(self):
        def broken():
            raise RuntimeError("Exporting A_face failed: PARTIAL")
        anim, warning = try_face(broken)
        self.assertIsNone(anim)
        self.assertIn("PARTIAL", warning)
        self.assertIn("left still", warning)

    def test_face_success_passes_through(self):
        self.assertEqual(try_face(lambda: "A_face"), ("A_face", None))


class ContactTests(unittest.TestCase):
    def test_planted_needs_lower_and_slow(self):
        n = 5
        still = [(0.0, 0.0)] * n
        moving = [(50.0 * i / 30.0, 0.0) for i in range(n)]  # 50 cm/s at 30 fps
        self.assertTrue(all(planted([2.0] * n, still, [10.0] * n, 30.0)))
        self.assertFalse(any(planted([2.0] * n, moving, [10.0] * n, 30.0)))
        self.assertFalse(any(planted([10.0] * n, still, [2.0] * n, 30.0)))

    def test_contact_check_passes_when_no_worse(self):
        mask = [True, True, False]
        ok = contact_check([3.0, -3.0, 40.0], [3.5, 3.5, 40.0], mask)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["frames"], 2)
        self.assertAlmostEqual(ok["mannequin_cm"], 3.0)
        self.assertAlmostEqual(ok["sized_cm"], 3.5)
        self.assertFalse(contact_check([3.0, 3.0, 40.0], [5.0, 5.0, 40.0], mask)["ok"])
        none = contact_check([3.0], [9.0], [False])
        self.assertTrue(none["ok"])
        self.assertEqual(none["frames"], 0)


class FaceCheckTests(unittest.TestCase):
    def test_face_check_below_half_leaves_face_still(self):
        low = face_check(60, 143)
        self.assertFalse(low["ok"])
        self.assertIn("60 of 143", low["reason"])
        self.assertTrue(face_check(124, 143)["ok"])


if __name__ == "__main__":
    unittest.main()
