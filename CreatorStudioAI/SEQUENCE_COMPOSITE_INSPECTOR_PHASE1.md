# Sequence Composite Frame Inspector — Phase 1

## Scope

This phase adds a read-only, frame-by-frame analyzer for a diagnostic render file.
It does not invoke Premiere or Adobe Media Encoder, change a sequence, alter media,
or perform repairs. The render must be created separately by a user-approved workflow.

## Why this is separate from timeline verification

A structurally contiguous Premiere track can still render an unintended black flash
because structural track timing is not the same as the final composited pixels.
This inspector analyzes decoded output pixels frame by frame. A seven-frame event
at 24 fps is represented as approximately 0.292 seconds.

## Detection behavior

- Decodes the full video stream to 8-bit grayscale with FFmpeg.
- Computes mean luma and near-black pixel fraction for every frame.
- Groups consecutive near-black candidates and reports frame indices, seconds,
  duration, and metric evidence.
- Detects consecutive byte-identical decoded frames as possible still/freeze runs.
- Reports candidates for visual review only. It never labels a candidate as a confirmed
  defect and never performs or proposes an automatic cut or repair.
- Rejects truncated frames, empty input, invalid dimensions/rates, and frame-limit
  overflow rather than returning a misleading partial-clean result.

Default near-black criteria are deliberately strict: mean luma <= 2.0, at least
99.5% of pixels <= luma 3. A dark scene with meaningful pixel values should not
be treated as black solely because its average brightness is low.

## Current limitations

- This is the analyzer component only. Premiere/AME sequence export, verified preset
  selection, job tracking, diagnostic-output folder enforcement, and UI integration
  are not implemented in this phase.
- It uses average frame rate to map frame indices to seconds. Variable-frame-rate
  output needs per-frame presentation timestamps before exact timecode claims.
- Exact-repeat detection does not catch freezes where encoder noise changes pixels.
- Intentional fades, black cards, and still images can produce candidates.
- The report currently gives frame/hash/metric evidence, not extracted JPEG evidence
  images or an interactive visual contact sheet.

## Safe next integration stage

1. Add a Premiere panel action requiring a saved working project, selected sequence
   identity, and a user-selected existing local preset file.
2. Queue a separate output under a dedicated diagnostics directory; never overwrite
   source or final deliverables.
3. Track the Media Encoder job to actual completion (a returned queue ID is not proof
   of completion), then verify output stability and run ffprobe plus full decode.
4. Run this analyzer and present exact frame/time candidates with adjacent-frame
   visual evidence.
5. Keep findings review-only until target-machine tests establish acceptable
   false-positive and false-negative behavior.

## Tests

Run from the repository root:

```powershell
python -m unittest CreatorStudioAI.tests.test_frame_inspector -v
```

These unit tests validate pure pixel-analysis logic only. They do not validate FFmpeg
integration, Premiere 23.2, Media Encoder, or a real sequence export.
