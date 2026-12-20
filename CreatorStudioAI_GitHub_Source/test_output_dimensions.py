from pathlib import Path
import sys

SCRIPTS = (
    Path(__file__).parent
    / ".claude"
    / "skills"
    / "ai-video-editor"
    / "ai-video-editor"
    / "scripts"
)
sys.path.insert(0, str(SCRIPTS))

from common import output_dimensions  # noqa: E402


def test_landscape_1080p():
    assert output_dimensions(1920, 1080) == (1920, 1080)


def test_landscape_720p_is_not_upscaled():
    assert output_dimensions(1280, 720) == (1280, 720)


def test_portrait_full_hd_keeps_9_16():
    assert output_dimensions(1080, 1920) == (1080, 1920)


def test_portrait_720_source_is_not_upscaled():
    assert output_dimensions(720, 1280) == (720, 1280)


def test_square_keeps_square():
    assert output_dimensions(1080, 1080) == (1080, 1080)


def test_explicit_height_preserves_source_ratio():
    width, height = output_dimensions(1080, 1920, 1080)
    assert height == 1080
    assert abs(width / height - 1080 / 1920) < 0.003


def test_ultrawide_preserves_source_ratio():
    width, height = output_dimensions(2560, 1080)
    assert height == 1080
    assert abs(width / height - 2560 / 1080) < 0.002
