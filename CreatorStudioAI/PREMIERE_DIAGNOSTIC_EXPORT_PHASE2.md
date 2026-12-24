# Premiere Diagnostic Export — Phase 2 Integration Contract

## Status

Design and compatibility contract for the next implementation increment. This document does not claim that Premiere or Media Encoder has been invoked or tested on the target Windows installation.

## Verified foundation

- The read-only frame analyzer is in `quality_control/frame_inspector.py`.
- The real FFmpeg/FFprobe integration tests pass on the target machine (reported by the user).
- The existing CEP extension is under `premiere_automation/cep_extension/`.
- The existing host adapter uses ExtendScript and the panel calls it through `cep_bridge.js`.
- Premiere host compatibility declared in the CEP manifest is Premiere Pro 23.x / CEP 11.
- The working project and sequence construction safeguards must remain unchanged.

## Supported Adobe export API surface

The Premiere Pro Scripting Guide documents:

- `app.encoder.launchEncoder()`
- `app.encoder.encodeSequence(sequence, outputPath, presetPath, workArea, removeUponCompletion)`
- `app.encoder.startBatch()`
- Encoder event binding through `app.encoder.bind(eventName, callback)`

The API returns a queue job ID from `encodeSequence`; a non-empty ID is evidence that a job was queued, **not** evidence that encoding completed. The integration must bind completion, error, and cancellation events and correlate callbacks to the returned job ID. It must not infer completion from file existence alone.

References:
- https://ppro-scripting.docsforadobe.dev/general/encoder/
- https://ppro-scripting.docsforadobe.dev/sequence/sequence/
- Adobe CEP sample event wiring: https://github.com/Adobe-CEP/Samples/blob/master/PProPanel/jsx/PremierePro.jsx

## Required workflow

1. Read and retain the exact sequence identity (sequence ID and name) when the user explicitly starts diagnostics. Do not silently switch to whichever sequence becomes active later.
2. Require a saved, non-Auto-Save Premiere project.
3. Ask the user to select an existing local `.epr` preset. Verify that the selected file exists and do not guess a preset location or change its settings.
4. Ask the user to select a diagnostics parent folder. Create a dedicated child folder named `CreatorStudioAI_Diagnostics`; do not write to the source-media, project, or final-delivery folder by default.
5. Generate a collision-resistant output name from a sanitized sequence label and unique run ID. Refuse to overwrite any existing file.
6. Queue the exact captured sequence through Media Encoder. Record the returned queue ID, sequence identity, preset path, output path, run ID, and timestamps.
7. Bind and record queued, progress (if supported), completed, failed, and cancelled events. Treat unknown/missing events as an unresolved job, not success.
8. On completion event, verify the expected output exists and its size/mtime remain stable across multiple checks before analysis.
9. Run FFprobe metadata validation and the full FFmpeg decode. Reject incomplete, zero-byte, truncated, or malformed output.
10. Run the frame inspector and save a JSON report beside the diagnostic render. Findings remain candidates for visual review; no edits are made.
11. Show the sequence ID, output location, export status, frame count, and findings in the CEP panel.
12. Keep a bounded job history. If Premiere/CEP restarts before a terminal event is recorded, mark the job `UNKNOWN_AFTER_RESTART`; never convert it to completed based on a leftover file.

## Safety and non-destructive requirements

- No sequence edits, clip moves, track toggles, work-area changes, in/out changes, effect changes, or project mutations are permitted during diagnostic export.
- Do not save the project as a side effect of diagnostics.
- Never overwrite a source, project, approved export, or previous diagnostic render.
- No automatic repair or deletion. A repair must be a separate, user-approved, reversible proposal.
- A returned queue ID, a visible AME queue item, or an output file appearing is not by itself proof of successful completion.
- The actual Premiere 23.2.0.69 + installed Media Encoder pair must pass acceptance tests before the panel presents the feature as verified.

## Implementation sequence

### Phase 2A — CEP queue and event capture
- Add an explicit `Render Diagnostic Copy` action.
- Capture sequence ID/name and project path; reject missing sequence or unsaved/Auto-Save project.
- Use native preset and output-folder pickers.
- Bind encoder terminal events and maintain per-job state in the host.
- Add read-only status lookup keyed by exact queue ID.
- Add mocked ExtendScript tests for invalid project, missing sequence, invalid preset, output collision, queue failure, completion, error, cancellation, and unknown job ID.

### Phase 2B — backend file verification
- Add a dedicated diagnostic job record and strict state machine.
- Restrict accepted output paths to the explicitly selected diagnostics root; normalize Windows paths and reject traversal/reparse surprises.
- Verify file stability and run FFprobe/full decode in a bounded worker.
- Persist the report and evidence without modifying user media or project files.

### Phase 2C — panel evidence and real acceptance
- Display queue state separately from inspection state.
- Display exact sequence identity, frame index/time, measured luma/freeze evidence, and adjacent-frame previews.
- Validate with a known short Premiere sequence containing a deliberate seven-frame gap and a dark-but-valid shot.
- Confirm that the original sequence/project hash and timeline state are unchanged before and after the diagnostic run.

## Phase 2A implementation status (initial increment)

The current branch now includes an initial CEP-only implementation:
- A panel action captures the currently active sequence and requires a saved, non-Auto-Save project.
- The user selects an existing .epr preset and a parent diagnostics folder; output is placed in a dedicated child folder with a unique name and is never intentionally overwritten.
- The host queues the captured sequence with Media Encoder and binds queued, progress, completion, error, and cancellation callbacks.
- The panel can manually refresh the host's in-memory queue state.
- A mocked ExtendScript host test covers queue acceptance, sequence identity, event correlation, completion state, cancellation, invalid prerequisites, and no project save.

This is **not yet a verified end-to-end diagnostic workflow**. The job state is currently in-memory and is lost if Premiere/CEP restarts. The panel's completion event is not yet proof that the output file is complete, stable, readable, or fully decoded. No backend verification, persistent job history, automated inspection launch, or adjacent-frame visual evidence UI is included yet. The actual Premiere Pro 23.2.0.69 + installed Media Encoder pair must pass the manual acceptance test before this feature can be called operational.

### Remaining work
- Phase 2B: durable backend job record, strict output-root validation, stable-file verification, FFprobe metadata checks, full decode, and frame inspector invocation.
- Phase 2C: persistent history, visual evidence/contact sheets, exact frame timestamps, and real Premiere/AME acceptance tests.

