import unittest
from CreatorStudioAI.quality_control.frame_inspector import FrameInspectionError, inspect_gray_frames


class FrameInspectorTests(unittest.TestCase):
    def test_seven_frame_black_flash_is_reported_with_exact_frame_span(self):
        white, black = bytes([180] * 16), bytes([0] * 16)
        report = inspect_gray_frames([white, white] + [black] * 7 + [white],
                                     width=4, height=4, fps=24)
        finding = report["findings"][0]
        self.assertEqual(finding["type"], "near_black_run")
        self.assertEqual((finding["start_frame"], finding["end_frame_inclusive"]), (2, 8))
        self.assertAlmostEqual(finding["duration_seconds"], 7 / 24, places=6)
        self.assertEqual(finding["classification"], "candidate_requires_visual_review")
        self.assertFalse(finding["automatic_repair"])

    def test_dark_scene_not_near_black_is_not_flagged(self):
        report = inspect_gray_frames([bytes([12] * 16)] * 2, width=4, height=4, fps=24)
        self.assertEqual(report["summary"]["near_black_candidate_runs"], 0)

    def test_identical_frames_are_only_a_review_candidate(self):
        report = inspect_gray_frames([bytes([90] * 16)] * 25, width=4, height=4, fps=24)
        self.assertEqual(report["summary"]["exact_duplicate_frame_runs"], 1)
        self.assertEqual(report["findings"][0]["type"], "exact_duplicate_frame_run")

    def test_bad_frame_size_fails_closed(self):
        with self.assertRaises(FrameInspectionError):
            inspect_gray_frames([b"short"], width=4, height=4, fps=24)

    def test_empty_stream_fails_closed(self):
        with self.assertRaises(FrameInspectionError):
            inspect_gray_frames([], width=4, height=4, fps=24)


if __name__ == "__main__":
    unittest.main()
