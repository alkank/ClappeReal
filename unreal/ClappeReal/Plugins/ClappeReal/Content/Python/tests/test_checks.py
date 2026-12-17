import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clappereal.checks import (  # noqa: E402
    ClappeRealError,
    check_export,
    check_generation,
    check_ingest,
    pick_view,
)


class IngestTests(unittest.TestCase):
    def test_success_returns_asset_path(self):
        self.assertEqual(check_ingest("", "/Game/CD_x.CD_x"), "/Game/CD_x.CD_x")

    def test_failure_raises_with_reason(self):
        with self.assertRaisesRegex(ClappeRealError, "no codec"):
            check_ingest("[IngestFailed] no codec", "")

    def test_cancel_is_reported_as_cancel(self):
        with self.assertRaisesRegex(ClappeRealError, "canceled"):
            check_ingest("[Canceled] user", "")

    def test_missing_path_without_error_raises(self):
        with self.assertRaises(ClappeRealError):
            check_ingest("", "")


class ViewTests(unittest.TestCase):
    def test_first_view_is_used(self):
        self.assertEqual(pick_view([3, 5], body_available=True, frame_count=144), 3)

    def test_no_view_raises(self):
        with self.assertRaisesRegex(ClappeRealError, "camera"):
            pick_view([], body_available=True, frame_count=144)

    def test_body_solve_unavailable_raises(self):
        with self.assertRaisesRegex(ClappeRealError, "[Bb]ody"):
            pick_view([0], body_available=False, frame_count=144)

    def test_zero_frames_raises(self):
        with self.assertRaisesRegex(ClappeRealError, "frames"):
            pick_view([0], body_available=True, frame_count=0)


class GenerationTests(unittest.TestCase):
    def test_full_result_has_no_warnings(self):
        self.assertEqual(check_generation("", "Produced", 144, 144), [])

    def test_partial_result_warns_with_counts(self):
        warnings = check_generation("", "PartiallyProduced", 143, 144)
        self.assertTrue(any("143/144" in w for w in warnings))

    def test_no_valid_data_raises(self):
        with self.assertRaisesRegex(ClappeRealError, "animation"):
            check_generation("", "NoValidAnimationData", 0, 144)

    def test_zero_body_frames_raises_even_if_produced(self):
        with self.assertRaisesRegex(ClappeRealError, "animation"):
            check_generation("", "Produced", 0, 144)

    def test_gpu_memory_error_gets_hint(self):
        with self.assertRaisesRegex(ClappeRealError, "GPU"):
            check_generation("D3D12: out of memory", "", 0, 144)

    def test_other_error_is_passed_through(self):
        with self.assertRaisesRegex(ClappeRealError, "model failed to load"):
            check_generation("model failed to load", "", 0, 144)


class ExportTests(unittest.TestCase):
    def test_success_passes(self):
        check_export("None", "", 143)
        check_export("NONE", "", 143)

    def test_error_code_raises(self):
        with self.assertRaisesRegex(ClappeRealError, "AssetExists"):
            check_export("AssetExists", "already exists", 0)

    def test_zero_frames_raises(self):
        with self.assertRaises(ClappeRealError):
            check_export("None", "", 0)


if __name__ == "__main__":
    unittest.main()
