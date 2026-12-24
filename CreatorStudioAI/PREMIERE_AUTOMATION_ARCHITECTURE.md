# CreatorStudio AI — Premiere Hybrid Automation Architecture

## Product contract

CreatorStudio AI is an approval-first AI editing director. It analyzes media, prepares an explainable editing plan, waits for explicit user approval, and executes approved operations in the user's installed Adobe Premiere Pro. The deliverable is an editable Premiere project plus requested exports.

## Execution authority
- AI analysis proposes edits; it never silently edits the Premiere timeline.
- Only persisted, validated, user-approved decisions may enter the execution queue.
- Premiere Pro is the timeline and project authority.
- FFmpeg is for media inspection, transcription preparation, evidence extraction, and output validation. It is not a substitute for Premiere timeline execution.
- Preserve source media and existing projects. Never overwrite an existing Premiere project by default.

## Subsystems
1. Frontend and AI Director: prompt, media, project, references, review, execution status.
2. Orchestrator: workflow state, job IDs, cancellation, retries, audit log.
3. Media intake: import, metadata, proxy awareness, source identity.
4. Audio intelligence: transcription, language identification, pause/repetition/mistake candidates.
5. Visual intelligence: scene candidates, sampled frames, optional local vision model.
6. Reference intelligence: creator profiles and evidence-backed style guidance.
7. Editing planner: timeline decisions with source timecodes, rationale, confidence, evidence.
8. Approval ledger: approve/reject/modify; immutable approval snapshot and plan hash.
9. Timeline compiler: convert approved source-time decisions into deterministic timeline operations.
10. Premiere automation bridge: CEP/ExtendScript adapter for supported Premiere versions, with capability checks and explicit diagnostics.
11. Premiere project executor: import source media, create a separate sequence from approved ranges, open the sequence, save the project.
12. Quality control and delivery: verify timeline structure, audio/video presence, synchronization, output metadata, decode, and project existence.

## Required state machine

IMPORT -> ANALYZE -> PLAN_READY -> AWAITING_APPROVAL -> APPROVED -> EXECUTING_IN_PREMIERE -> PROJECT_SAVED -> EXPORTING -> VALIDATING -> COMPLETE

No execution is allowed from PLAN_READY or AWAITING_APPROVAL. Failures must retain diagnostics and a safe resume point.

## Implemented Premiere 23.x milestone

The current CEP 11 adapter targets Premiere Pro 23.x and provides:
- A harmless ExtendScript runtime ping and active-project status inspection.
- A native media picker that imports media into the Project panel without placing it on a timeline.
- A loopback backend connection that lists completed jobs with persisted review decisions.
- A server-generated manifest that requires every suggestion to have an explicit decision, validates source/workspace paths and timestamps, snaps ranges to source frames, and converts them to Premiere ticks.
- A user confirmation before the CEP adapter creates a new sequence from kept source subclips.
- Opening and saving the newly created sequence, with warnings when save or visible clip-count verification cannot be confirmed.

This is a native editable-sequence milestone, not a finished export and not proof of every Premiere operation on every workstation. The CEP host reports whether sequence clip-count verification was available. A real live Premiere test is still required after installing/updating the panel on the target PC.

## Known limitations and next verification work
- The current bridge builds a new sequence from approved kept ranges; it does not yet place B-roll, titles, motion graphics, transitions, music, or advanced effects.
- Timeline verification is currently limited to the visible video-track clip count when Premiere exposes it. Audio-track structure, exact source in/out points, sequence settings, sync, and final export quality need stronger verification.
- A partial failure while creating source subclips may leave unused subclips in the Project bin; inspect the Project panel if the host reports a build error.
- The bridge does not yet maintain a durable operation journal, plan hash, idempotent retry token, or automated recovery checkpoint.
- The existing Premiere XML export remains an interchange/fallback path. The frontend XML handoff itself does not remotely control Premiere.
- The current CEP manifest targets Premiere 23.x / CEP 11. Newer Premiere versions require an explicit compatibility test before expanding the supported host range.
- The local one-click launcher starts the backend and frontend, but dependencies require one-time setup; it is not yet a packaged native desktop installer.

## Reliability invariants
- Never execute unapproved edits.
- Never overwrite source files or existing Premiere projects.
- Use a new project/output path for automation tests.
- Validate every source range before invoking Premiere.
- Verify every timeline operation before proceeding; report unavailable verification honestly.
- Log operation ID, plan hash, source media identity, Premiere version, and result as the execution journal is implemented.
- Stop safely if Premiere loses focus, a dialog blocks automation, or observed timeline state differs from expectation.
- A created sequence must be inspected in Premiere before final export.
