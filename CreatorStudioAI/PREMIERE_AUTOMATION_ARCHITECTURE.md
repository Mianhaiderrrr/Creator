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
10. Premiere automation bridge: scripting adapter where supported, Windows UI automation fallback, capability detection, operation queue, verification and recovery.
11. Premiere project executor: open/create project, import media, create sequence, place/trim clips, save project, export.
12. Quality control and delivery: verify timeline, sync, output metadata, decode, and project existence.

## Required state machine

IMPORT -> ANALYZE -> PLAN_READY -> AWAITING_APPROVAL -> APPROVED -> EXECUTING_IN_PREMIERE -> PROJECT_SAVED -> EXPORTING -> VALIDATING -> COMPLETE

No execution is allowed from PLAN_READY or AWAITING_APPROVAL. Failures must retain diagnostics and a safe resume point.

## First implementation milestone

Detect the installed Premiere executable and version, determine whether it is running, and inspect available Python automation dependencies. Do not automate keyboard shortcuts or timeline changes until the actual installed Premiere version and Windows environment are known.

## Existing source to preserve
- FastAPI backend in main.py.
- Existing editing-plan and approval endpoints.
- Existing Premiere XML export as an interchange/fallback path.
- Existing cut.py safeguards, protected ranges, and reviewed pause exceptions.
- Existing React frontend and API.
- Existing media, projects, models, and reference data.

## Known integration gaps
- Existing Premiere export generates an XML interchange file; it does not itself control Premiere.
- Existing render endpoint uses FFmpeg; it is not Premiere timeline execution.
- Frontend AI Director preferences are not all represented in the current API request.
- The Premiere automation bridge and its verification/recovery layer are not yet implemented.
- The installed Premiere version and scripting capabilities must be discovered on the target PC before choosing the primary adapter.

## Reliability invariants
- Never execute unapproved edits.
- Never overwrite source files or existing Premiere projects.
- Use a new project/output path for automation tests.
- Verify every timeline operation before proceeding.
- Log operation ID, plan hash, source media identity, Premiere version, and result.
- Stop safely if Premiere loses focus, a dialog blocks automation, or observed timeline state differs from expectation.

## Implemented milestones — December 2026

- The Premiere Pro 23.x CEP adapter can inspect the active project, import media, list saved jobs, validate that every suggestion has an explicit decision, and build a separate approved timeline from the persisted approval ledger. This is an editable timeline milestone; it is not a finished export.
- The frontend creates a Premiere XML interchange handoff. The handoff must be imported into Premiere, or the user can use the CEP panel to build the native sequence. The frontend does not claim to remotely control Premiere through the XML export action.
- A first Windows one-click launcher is available in `start_creatorstudio.ps1`, with `install_desktop_shortcut.ps1` creating a Desktop shortcut. Python and Node dependencies still require one-time setup; a packaged native desktop installer and coordinated shutdown are future work.
- The local frontend origin `http://127.0.0.1:5173` is explicitly allowed by the loopback-only backend CORS configuration, alongside localhost and CEP's file origin.
