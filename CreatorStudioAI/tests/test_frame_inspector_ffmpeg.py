"""Optional real-FFmpeg integration tests for the sequence frame inspector.

Run from the repository root:
    python -m unittest CreatorStudioAI.tests.test_frame_inspector_ffmpeg -v

The tests skip when FFmpeg/FFprobe are not installed. They create temporary synthetic
videos only; no user media or Premiere project is accessed.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from CreatorStudioAI.quality_control.frame_inspector import inspect_render


FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


@unittest.skipUnless(FFMPEG and FFPROBE, "FFmpeg and FFprobe are required")
class FrameInspectorFFmpegIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="csai_frame_inspector_")
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _render(self, name: str, source: str, *, frames: int = 55) -> Path:
        output = self.root / name
        command = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", source,
            "-vf", "format=gray",
            "-frames:v", str(frames),
            "-c:v", "ffv1", "-an", str(output),
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output.is_file())
        self.assertGreater(output.stat().st_size, 0)
        return output

    def test_real_ffmpeg_decode_finds_seven_frame_black_flash(self) -> None:
        # A 24 fps synthetic clip with black frames 24 through 30 inclusive.
        source = (
            "color=c=white:s=32x32:r=24:d=3,"
            "drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:"
            "enable='between(n,24,30)'"
        )
        video = self._render("seven_frame_flash.mkv", source)
        report = inspect_render(video, ffmpeg=FFMPEG, ffprobe=FFPROBE, timeout_seconds=60)

        self.assertTrue(report["decode"]["full_video_decode_completed"])
        self.assertEqual(report["frame_count"], 55)
        findings = [item for item in report["findings"] if item["type"] == "near_black_run"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["start_frame"], 24)
        self.assertEqual(findings[0]["end_frame_inclusive"], 30)
        self.assertEqual(findings[0]["evidence"]["frame_count"], 7)
        self.assertAlmostEqual(findings[0]["duration_seconds"], 7 / 24, places=6)

    def test_real_ffmpeg_decode_does_not_flag_dim_gray_video(self) -> None:
        video = self._render("dim_gray.mkv", "color=c=0x101010:s=32x32:r=24:d=3")
        report = inspect_render(video, ffmpeg=FFMPEG, ffprobe=FFPROBE, timeout_seconds=60)

        self.assertTrue(report["decode"]["full_video_decode_completed"])
        self.assertEqual(report["frame_count"], 55)
        self.assertEqual(report["summary"]["near_black_candidate_runs"], 0)


if __name__ == "__main__":
    unittest.main()
