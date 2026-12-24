# Autonomous Quality Intelligence — Phase 1

Local-first, read-only technical inspection using FFmpeg and ffprobe. No paid APIs, cloud services, or media modifications.

## Checks
- Black intervals and black frames using FFmpeg blackdetect.
- Possible frozen video using freezedetect.
- Audio silence using silencedetect.
- Stream metadata: duration, codecs, frame rate, dimensions and audio presence.

## Run (PowerShell, repository root)
    python -m CreatorStudioAI.quality_control.qc_engine "C:\path\to\video.mp4" --output "qc-report.json"

Thresholds can be adjusted with --black-min-duration (default 0.02s), --freeze-min-duration (1.0s), --silence-min-duration (0.5s), and --silence-noise-db (-50dB). Use --ffmpeg and --ffprobe to specify executable paths.

## Safety and interpretation
The scanner never changes source media, Premiere projects or timelines. Intentional fades/title cards can be flagged as black; intentional still shots as freezes; intentional pauses as silence. The report labels confidence and timestamps.

A technical_scan_clean result means only that these configured file-level checks found no intervals. It does not prove editorial quality, Premiere timeline integrity, A/V synchronization, source integrity or export correctness.

## Next integration phases
1. Connect scanner to FastAPI job records and expose reports in the UI.
2. Add Premiere CEP timeline gap/overlap inspection and source-to-timeline mapping.
3. Inspect rendered outputs independently and compare with source/approved decisions.
4. Add transcript continuity and scene/context analysis.
5. Add confidence-gated repair proposals, then a full independent rescan. Never silently alter approved source ranges.
6. Add synthetic fixtures with known defects and Windows/FFmpeg integration tests.
