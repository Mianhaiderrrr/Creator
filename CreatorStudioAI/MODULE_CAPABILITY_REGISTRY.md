# CreatorStudio AI — Module Capability Registry

Registry version: 0.1  
Audit branch: `module-capability-registry`  
Audit basis: Git tree metadata and repository documentation on `timeline-forensics-phase2`.  
Purpose: establish an evidence-based inventory without changing or removing existing modules.

## Audit rules

- **Present** means a file or directory exists in the audited Git tree; it does not mean the feature works.
- **Instruction-only** means a specialist `SKILL.md` exists. It is guidance, not an executable integration by itself.
- **Implemented / partial / unverified** are provisional classifications from repository documentation. They require code-path and local runtime verification before release.
- This registry does **not** claim that all 109 previously planned modules have been individually reconciled. The repository contains a skills manifest claiming 51 skills, while the current tree contains 53 unique specialist skill directories (some have nested duplicate skill documents). The 109-module baseline must be reconciled against the user's original module blueprint before any module is marked missing or removed.
- No source code, media, Premiere project, model weights, or existing pull request was modified by this inventory.

## A. Core application and integration inventory

| Area | Evidence path(s) | Current audit status | Verification still required |
|---|---|---|---|
| React application shell | `CreatorStudioAI/frontend/src/App.tsx` | Present; partial integration | Build, route/tab coverage, user workflows |
| UI styling | `frontend/src/App.css`, `frontend/src/index.css` | Present | Responsive and accessibility checks |
| API client | `frontend/src/api.ts` | Present | Contract coverage against live FastAPI |
| Separate Director component | `frontend/src/Director.tsx` | Present; documentation says not mounted by active App | Confirm imports and route integration |
| FastAPI application | `CreatorStudioAI/main.py` | Present; implemented foundation | Full endpoint, persistence, restart and error-path tests |
| Media ingest / metadata | `main.py` and media workflows | Partial / documentation-described | Validate formats, metadata, safe paths, proxy workflow |
| Transcription | `main.py`, specialist video-transcription skill, editor scripts | Present as workflow | Verify local model availability, Urdu/English accuracy, timestamps |
| Cut planning and rendering | `.claude/skills/ai-video-editor/ai-video-editor/scripts/cut.py` and backend | Present; guarded workflow | Baseline regression and full decode/output checks |
| Captions | `scripts/captions.py` | Present as separate workflow | Integrate editor, timing, styling, export and QC |
| Motion graphics | `scripts/render.py`, `engine/`, `styles/` | Present as separate workflow | Main UI orchestration, preview, compositing and export verification |
| Scene analysis | `tools/scene_sampler.py`, `scene_sampler_v2.py`, `scene_classifier.py`, `scene_continuity.py` | Present; partial | Validate against labelled footage; distinguish candidates from semantic truth |
| Florence-2 | `tools/florence2_worker.py` and related diagnostics | Code present; runtime unverified | Confirm model weights, licence, CPU runtime, reproducible benchmark |
| Premiere CEP bridge | `premiere_automation/cep_extension/` | Present; integration previously tested in part | Current Premiere session, timeline state, track mapping and version checks |
| Timeline QC | `quality_control/qc_engine.py` | Phase 1 source-file scanner | Timeline composite inspection and rendered-output analysis are not covered |
| Startup / desktop launcher | `start_creatorstudio.ps1`, `install_startup_supervisor.ps1`, related scripts | Present | Clean-machine setup, restart, shutdown and port-collision tests |
| Automated tests | `tests/`, `test_*.py` | Present | Run complete suite on supported Windows environment and CI |
| Dependencies | root requirements files and frontend package manifest | Present in repository | Reconcile duplicate environments, pin versions and validate hardware fit |
| Persistent project state | backend project files and manifests | Partial / needs audit | Confirm schema, migrations, crash recovery and backup/restore |

## B. Specialist skill inventory

All entries below are **instruction-library assets**, not proof of an independently working product module. Keep them; map each one to implementation, API, UI, tests and runtime dependencies in subsequent audit passes.

| ID | Skill directory | Capability domain | Status |
|---:|---|---|---|
| 001 | `ai-video-editor` | Core editing workflow | Instruction + scripts present |
| 002 | `animated-captions` | Animated subtitles | Instruction-only |
| 003 | `audio-cleanup` | Noise cleanup | Instruction-only |
| 004 | `audio-loudness-qc` | Loudness / peak QC | Instruction-only |
| 005 | `audio-mixing` | Dialogue, music and effects mix | Instruction-only |
| 006 | `b-roll-director` | B-roll planning | Instruction-only |
| 007 | `beat-sync-editor` | Music beat alignment | Instruction-only |
| 008 | `callout-designer` | Labels and callouts | Instruction-only |
| 009 | `capcut-handoff` | External editor handoff | Instruction-only |
| 010 | `charts-and-infographics` | Data graphics | Instruction-only |
| 011 | `cinematic-finishing` | Final creative finishing | Instruction-only |
| 012 | `colour-correction` | Exposure / white balance | Instruction-only |
| 013 | `colour-grading` | Creative colour look | Instruction-only |
| 014 | `editing-director` | Brief-to-edit planning | Instruction-only |
| 015 | `editing-quality-control` | Editorial / technical QC | Instruction-only |
| 016 | `face-and-object-tracking` | Tracking / reframing | Instruction-only |
| 017 | `fine-cut-editor` | Fine edit / continuity | Instruction-only |
| 018 | `footage-quality-analysis` | Source quality assessment | Instruction-only |
| 019 | `gaming-highlight-editor` | Gaming highlights | Instruction-only |
| 020 | `highlight-detection` | Moment ranking | Instruction-only |
| 021 | `kinetic-typography` | Animated typography | Instruction-only |
| 022 | `logo-animation` | Logo motion | Instruction-only |
| 023 | `lower-thirds-designer` | Speaker / topic graphics | Instruction-only |
| 024 | `motion-graphics-director` | Motion design planning | Instruction-only |
| 025 | `multicam-editor` | Multicam synchronization | Instruction-only |
| 026 | `music-director` | Music selection / placement | Instruction-only |
| 027 | `obs-integration` | OBS integration | Instruction-only |
| 028 | `platform-export-manager` | Delivery presets | Instruction-only |
| 029 | `podcast-editor` | Podcast editing | Instruction-only |
| 030 | `premiere-integration` | Premiere workflow | Instruction + CEP code present |
| 031 | `render-manager` | Render lifecycle | Instruction-only |
| 032 | `rough-cut-editor` | Rough-cut assembly | Instruction-only |
| 033 | `scene-detection` | Shot boundary detection | Instruction + local tools present |
| 034 | `shorts-editor` | Vertical short-form editing | Instruction-only |
| 035 | `shot-matching` | Shot consistency | Instruction-only |
| 036 | `silence-and-retake-removal` | Pause / retake decisions | Instruction + cut workflow present |
| 037 | `sound-effects-designer` | Sound effects | Instruction-only |
| 038 | `speaker-detection` | Speaker diarization | Instruction-only |
| 039 | `stream-clips` | Stream highlight clips | Instruction + nested scripts present |
| 040 | `stream-overlay-designer` | Stream graphics | Instruction-only |
| 041 | `stream-production-director` | Stream production | Instruction-only |
| 042 | `subtitle-quality-control` | Subtitle QC | Instruction-only |
| 043 | `thumbnail-designer` | Thumbnail concepts | Instruction-only |
| 044 | `transition-designer` | Transition design | Instruction-only |
| 045 | `version-and-project-manager` | Project/version control | Instruction-only |
| 046 | `video-ingestion` | Media ingest | Instruction-only |
| 047 | `video-reframing` | Aspect-ratio reframing | Instruction-only |
| 048 | `video-storytelling` | Narrative structure | Instruction-only |
| 049 | `video-transcription` | Speech transcription | Instruction-only |
| 050 | `visual-effects-director` | VFX planning | Instruction-only |
| 051 | `vlog-editor` | Vlog editing | Instruction-only |
| 052 | `voice-enhancement` | Dialogue enhancement | Instruction-only |
| 053 | `youtube-editor` | Long-form YouTube editing | Instruction-only |

## C. Required reconciliation of the 109-module blueprint

The 109-module list is a user-approved product scope and must remain the preservation baseline. It is not safe to infer the other 56 module names from the current skill library. The next audit must recover the original 109-module blueprint from repository history, project documentation or the user's original source list and add one row per module with:

1. Stable module ID and original name.
2. Existing path(s), including aliases or renamed implementations.
3. Product surface: UI, API, worker, Premiere extension, CLI or background service.
4. Required local tools, Python/Node packages, models and licences.
5. Implementation status: absent, instruction-only, prototype, integrated, verified.
6. Dependencies and upstream/downstream module links.
7. Automated tests, test fixtures and acceptance criteria.
8. Hardware/runtime constraints and fallback behaviour.
9. Data safety, reversibility and user-approval requirements.
10. Owner milestone and evidence link.

No module should be deleted, renamed, merged or declared redundant until this reconciliation is complete.

## D. Status vocabulary

- **Absent** — no implementation or instruction asset found in the audited tree.
- **Instruction-only** — workflow guidance exists, but no executable implementation is connected.
- **Prototype** — executable code exists, but integration or correctness is not demonstrated.
- **Integrated** — connected to the product workflow, but acceptance tests are incomplete.
- **Verified** — acceptance tests and target-machine end-to-end checks pass.
- **Blocked** — a named dependency, model, API or hardware requirement prevents execution.

## E. Next audit sequence

1. Recover and reconcile the original 109-module baseline.
2. Trace every frontend tab and control to its API request and backend handler.
3. Trace every backend handler to workers, scripts, state and output artifacts.
4. Map every Premiere panel action to host-side ExtendScript and inspect actual timeline effects.
5. Map every specialist skill to executable code, required dependencies and tests.
6. Build a dependency graph and identify duplicated or incompatible Python environments.
7. Add module-specific acceptance tests and a release dashboard.
8. Implement missing integration in small, reviewable pull requests; preserve original footage and approved edits.

## F. Safety and project integrity

- Preserve the existing 109-module scope and all existing specialist skill assets.
- Keep Premiere Pro as the primary timeline execution authority.
- Preserve source media and approved edit decisions.
- No automatic semantic cut without explicit approval.
- High-confidence technical repairs must be reversible and independently rescanned.
- Do not install large models or GPU-only dependencies without checking target hardware, disk space, licence and fallback.
- Do not merge existing or future pull requests without explicit approval.
