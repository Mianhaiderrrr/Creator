# FFmpeg Integration Tests — Frame Inspector

This follow-on test layer exercises the real `ffprobe` metadata path and FFmpeg
full-frame decode path using generated synthetic video. It complements the fast,
pure-Python unit tests in `test_frame_inspector.py`.

## Run

From the repository root:

```powershell
python -m unittest CreatorStudioAI.tests.test_frame_inspector_ffmpeg -v
```

Both tests are skipped when either `ffmpeg` or `ffprobe` is not on PATH.

## Coverage

- Generate a 24 fps FFV1 test clip with exactly seven black frames embedded in
  white frames; verify the decoded report identifies frames 24–30 inclusive.
- Generate a dim-gray clip; verify the strict near-black detector does not flag it.
- Verify the report records successful full-video decode.

All generated media is placed in a temporary directory and removed by the test
fixture. These tests do not access or modify user footage, Premiere projects,
sequences, or deliverables.

## Limits

Passing these tests verifies the FFmpeg integration against synthetic files only.
It does not verify Adobe Premiere Pro, Media Encoder queue completion, export
presets, composite multi-track behavior, or the user's actual seven-frame event.
