# CreatorStudio AI — Premiere CEP Bridge Audit

Audit branch: `premiere-bridge-audit`  
Audited base: `timeline-forensics-phase2`  
Scope: CEP manifest, panel-to-host calls, host-side ExtendScript, backend route integration, and existing automated host tests.  
Method: static source inspection. No live Premiere session or target Windows runtime was available to this audit.

## 1. Executive result

The Premiere bridge is a real, partially integrated CEP workflow, not merely an instruction folder. It can connect to Premiere, read project state, import media into the Project panel, request approved-job manifests from FastAPI, create a new sequence from approved ranges, record execution history, and perform read-only structural recovery inspection.

It is **not yet a complete autonomous Premiere quality inspector**. Its current verification checks project-item counts and timing on the first exposed video/audio tracks. It does not inspect rendered/composited pixels, black frames, freezes, frame corruption, source-to-timeline media identity, all tracks, effect/opacity state, or audio/video sync at the rendered-output level.

No source media or Premiere project was modified by this audit.

## 2. Component and action trace

| Layer | File / action | Finding |
|---|---|---|
| CEP manifest | `premiere_automation/cep_extension/CSXS/manifest.xml` | Targets Premiere Pro 23.0–23.x, CEP 11; loads `index.html` and `host.jsx` |
| CEP bridge | `cep_bridge.js` | Thin wrapper around Adobe `__adobe_cep__.evalScript`; opens local Studio URL; no network/Node access enabled |
| Panel | `panel.js` | Connect, import media, list approved jobs, inspect recovery, build approved timeline, record/read execution history |
| Host adapter | `host.jsx` | Project status, native media import, media-path lookup, sequence construction, track timing checks, read-only recovery |
| Backend | `main.py` | Approved-job list, timeline manifest, execution-history write/read, project restore and Premiere export routes |
| Existing tests | `tests/test_premiere_host.js` | Node VM harness mocks Premiere APIs and exercises host logic; not a live Premiere integration test |
| Static verifier | `premiere_automation/verify_premiere_bridge.ps1` | Python compile, JS syntax, XML manifest and route/CORS marker checks; explicitly not a live Premiere test |

### Panel-to-host calls

- Connection: harmless `1+1` ExtendScript ping, then `$._CreatorStudioAI.getStatus()`.
- Media import: `$._CreatorStudioAI.importMedia()`; imports selected assets into the Project panel only, not the timeline.
- Approved build: fetches `GET /premiere/jobs/{job_id}/manifest`, validates job identity, review counts, range bounds/order, prompts the user, then calls `buildApprovedSequence()`.
- Recovery inspection: fetches the same manifest, calls `inspectRecovery()`; the host function is read-only.
- Execution history: panel posts to `POST /premiere/execution-history` and reads `GET /premiere/execution-history/{job_id}`.

### Host-side functions found

`getStatus`, `importMedia`, `_findProjectItem`, `_getFrameToleranceSeconds`, `_verifyTrackTimeline`, `_findSequenceByName`, `_findGeneratedSubclips`, `inspectRecovery`, `_buildApprovedSequenceInternal`, and guarded `buildApprovedSequence`.

## 3. Existing safeguards confirmed in source

- Requires a saved working project; refuses Auto-Save paths before import/build/inspection.
- Creates a **new** sequence; it does not intentionally overwrite or delete existing sequences or original source media.
- Requires a UUID-shaped job ID and validates range count, positive durations, chronological order and non-overlap.
- Limits the sequence build to 500 kept ranges.
- Resolves ProjectItems using Premiere media-path search plus exact normalized-path verification, with recursive fallback. It does not depend on ProjectItem.type being a string.
- Uses deterministic sequence and generated-subclip names to make retries detectable.
- Stops if a matching sequence already exists or if generated subclips from a prior incomplete attempt are found.
- Does not automatically delete partial subclips after a failure; it reports that manual inspection is required.
- Verifies expected clip counts and contiguous start/end timing on the first video track and, when source audio exists, the first audio track.
- Uses sequence timebase for a sub-frame timing tolerance.
- Attempts to activate and save the created sequence; save/verification warnings are reported separately.
- Serializes overlapping build requests in the host runtime.
- Recovery inspection does not create, rename, move or delete Premiere project items.
- Panel checks the backend job/manifest identity and requires every suggestion to be reviewed before building.

## 4. Important verification boundary

The UI's phrase “Timeline quality inspection” currently refers to **structural timeline inspection**, not visual QC of the sequence output.

The host's `_verifyTrackTimeline()` checks:
- expected number of clips;
- exposed clip start and end times;
- contiguous timeline placement;
- duration derived from the approved source tick ranges.

It does **not** currently check:
- actual source media path and source in/out for every timeline clip after creation;
- all video/audio tracks, nested sequences, multicam, adjustment layers or overlays;
- opacity, blend modes, transitions, effects, keyframes or compositing;
- decoded sequence frames for black/frozen/duplicate/corrupt frames;
- audio waveform continuity, loudness, clipping, phase or A/V sync;
- rendered export integrity or playback.

Consequently, a structurally clean result cannot rule out a seven-frame black gap, a dark-but-valid shot, a frozen composite, or a broken overlay. The seven-frame black interval previously observed by the user requires inspection of the **actual sequence composite**, ideally via a temporary diagnostic export or a supported frame-render path, then frame-by-frame analysis. A source-file blackdetect result is not a substitute.

## 5. Test review and change in this branch

The existing Node VM host test covers:
- normal sequence creation and save;
- numeric ProjectItem.type compatibility;
- audio/video subclip flags;
- active-sequence mismatch;
- audio/video clip-count and position mismatches;
- idempotent retry and pre-existing sequence handling;
- partial subclip/sequence failures and recovery inspection;
- malformed UUID, invalid/overlapping ranges, missing source, Auto-Save guard and 500-range cap.

**Test defect fixed in this audit branch:** the numeric ProjectItem.type test used a regex matching a literal backslash followed by `n` rather than the newline returned by the host. The assertion now matches the same newline response as the other successful-build tests.

The test file is a mocked host harness. It cannot prove Premiere Pro's real `createSubClip`, `createNewSequenceFromClips`, sequence activation, track indexing, timebase, save behavior, or CEP callback behavior. The PowerShell verifier is static only. Run both on the target Windows machine and still perform a real Premiere test.

## 6. Required next engineering work

1. Add an explicit **sequence-composite diagnostic inspection** path. It must analyze actual rendered frames from the active/new sequence, not only source footage.
2. Correlate every timeline clip to its source ProjectItem and source in/out range where Premiere exposes those properties; report unavailable fields as unverified.
3. Expand track inventory beyond track 0 and identify unsupported track types, nested sequences, transitions and effects rather than silently treating them as clean.
4. Add export/render verification: full decode, frame count/duration, audio stream, A/V sync and frame-level QC.
5. Make QC results evidence-based: timestamp, frame number, measured values, confidence and preview evidence. Dark scenes must not be auto-labelled as black.
6. Keep all repairs reversible. Never delete original clips or source media; create a separate repaired sequence or explicit repair proposal, and re-inspect after changes.
7. Add a real Premiere acceptance test on the supported Premiere 23.x installation, including a known timeline with a deliberate short gap and a dark-but-valid shot to validate false-positive handling.

## 7. Current status

| Capability | Audit status |
|---|---|
| CEP manifest and panel bootstrap | Present; static integration evidenced |
| Premiere connection and project status | Implemented in source; live runtime not re-tested here |
| Project-panel media import | Implemented in source; live runtime not re-tested here |
| Approval-manifest handoff | Implemented in source; backend route exists |
| New approved sequence construction | Implemented in source; mocked host tests exist |
| Structural first-track timing inspection | Implemented in source; mocked host tests exist |
| Read-only recovery inspection | Implemented in source; mocked host tests exist |
| Execution history | Panel/backend wiring present |
| All-track/effect/composite inspection | Not implemented / not verified |
| Actual sequence pixel/frame QC | Not implemented in this bridge |
| Rendered-output QC | Not implemented in this bridge |
| Automatic safe repair | Not implemented; no repair performed by this audit |

**Conclusion:** preserve the current bridge and extend it. The next high-value capability is sequence-composite frame inspection, because it addresses the user's actual black-frame issue while closing the largest gap between structural timeline checks and genuine video quality assurance.


## 8. Sequence-composite diagnostic render — supported implementation direction

The Premiere scripting reference documents two local render paths:

- `Sequence.exportAsMediaDirect(outputPath, presetPath, workAreaType)` renders the sequence directly from Premiere. It is synchronous/blocking while the render completes. The work-area argument supports entire sequence, in/out, or work area. See the [Sequence scripting reference](https://ppro-scripting.docsforadobe.dev/sequence/sequence/).
- `app.encoder.encodeSequence(sequence, outputPath, presetPath, workArea, removeUponCompletion)` queues a sequence render through Adobe Media Encoder and returns a job ID; `app.encoder.launchEncoder()` and `app.encoder.startBatch()` control the local encoder queue. See the [Encoder scripting reference](https://ppro-scripting.docsforadobe.dev/general/encoder/).

**Preferred design:** use the Media Encoder queue for a non-destructive, separately named diagnostic render, because it avoids blocking Premiere for the full duration. The host should return a job ID and output path; the local backend should wait for a completed/stable file, then run FFprobe, full FFmpeg decode and frame-level QC. The direct export method can be a controlled fallback if the queue path is unavailable, with a clear warning that Premiere may be blocked during rendering.

The render must:
1. Target the exact approved sequence by sequence ID/name, not whichever sequence happens to become active later.
2. Use a user-selected or already-verified local `.epr` preset; never guess a preset path or silently change sequence settings.
3. Write only to a dedicated diagnostic output folder, never overwrite the source or final delivery.
4. Preserve the project timeline unchanged; do not set work-area, in/out, mute, track visibility or effect state as a side effect.
5. Report queued, rendering, completed, failed and cancelled states separately. A returned job ID is not proof that rendering completed.
6. Validate file existence, stable size, metadata, complete decode, expected duration/frame count and audio stream before trusting frame analysis.
7. Analyze every decoded frame for black/freeze/duplicate/corruption candidates, but use temporal and visual context to avoid classifying valid dark footage as black.
8. Link every finding to exact sequence timecode/frame number and retain evidence frames and measured values.
9. Never auto-repair based only on a QC flag. Create a reversible repair proposal or separate repaired sequence, then render and inspect again.

**Compatibility note:** the current project uses Premiere Pro 23.2.0.69, which is within the manifest's declared 23.x host range. The scripting guide documents the Encoder APIs and notes an old Mac-only compatibility issue fixed in Premiere 22+. Nevertheless, the actual 23.2 Windows installation must be tested before enabling this path in the product. The API documentation is a capability reference, not proof that this particular machine has a working Media Encoder installation, a suitable preset, or successful export.
