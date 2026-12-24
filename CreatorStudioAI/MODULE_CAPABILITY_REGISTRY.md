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


## G. Recovered original 109-module product blueprint

The original blueprint has now been recovered from prior project planning records. The following is the preservation baseline. The numbered names and group assignments below are the original scope; they are not inferred from the skill directory list.

**Status note:** every module below is marked **Not individually audited** until its exact implementation path, API/UI wiring, dependencies and acceptance tests have been traced. This avoids confusing a similarly named skill with a completed product feature.

### Original modules 1–70

| # | Original group | Module | Initial implementation status |
|---:|---|---|---|
| 001 | Core system | Video Import | Not individually audited |
| 002 | Core system | Media Management | Not individually audited |
| 003 | Core system | Metadata | Not individually audited |
| 004 | Core system | Video Player | Not individually audited |
| 005 | Core system | Transcription | Not individually audited |
| 006 | Core system | Aspect Ratio | Not individually audited |
| 007 | Core system | Premiere Export | Not individually audited |
| 008 | Core system | Project Management | Not individually audited |
| 009 | Reference and learning system | Reference Library | Not individually audited |
| 010 | Reference and learning system | Reference Categories | Not individually audited |
| 011 | Reference and learning system | Duplicate Detection | Not individually audited |
| 012 | Reference and learning system | Reference Analyzer | Not individually audited |
| 013 | Reference and learning system | OCR Intelligence | Not individually audited |
| 014 | Reference and learning system | Visual Intelligence | Not individually audited |
| 015 | Reference and learning system | Motion Graphics Analysis | Not individually audited |
| 016 | Reference and learning system | Transition Intelligence | Not individually audited |
| 017 | Reference and learning system | Reference Strategy Learning | Not individually audited |
| 018 | Reference and learning system | Multi-reference Learning | Not individually audited |
| 019 | Reference and learning system | Creator Style Profiles | Not individually audited |
| 020 | AI Director and editing engine | AI Director | Not individually audited |
| 021 | AI Director and editing engine | Content Understanding | Not individually audited |
| 022 | AI Director and editing engine | Story Intelligence | Not individually audited |
| 023 | AI Director and editing engine | Editing Planner | Not individually audited |
| 024 | AI Director and editing engine | Smart Cutting | Not individually audited |
| 025 | AI Director and editing engine | Professional Pacing | Not individually audited |
| 026 | AI Director and editing engine | B-roll Intelligence | Not individually audited |
| 027 | AI Director and editing engine | Audio Intelligence | Not individually audited |
| 028 | AI Director and editing engine | Color Intelligence | Not individually audited |
| 029 | AI Director and editing engine | Motion Graphics Engine | Not individually audited |
| 030 | AI Director and editing engine | Professional Editing Styles | Not individually audited |
| 031 | Shorts and content repurposing | Long-video Analysis | Not individually audited |
| 032 | Shorts and content repurposing | Highlight Detection | Not individually audited |
| 033 | Shorts and content repurposing | Hook Detection | Not individually audited |
| 034 | Shorts and content repurposing | Context Analysis | Not individually audited |
| 035 | Shorts and content repurposing | Smart Clipping | Not individually audited |
| 036 | Shorts and content repurposing | Vertical Reframing | Not individually audited |
| 037 | Shorts and content repurposing | Speaker Tracking | Not individually audited |
| 038 | Shorts and content repurposing | Shorts Captions | Not individually audited |
| 039 | Shorts and content repurposing | Batch Generation | Not individually audited |
| 040 | Shorts and content repurposing | Shorts Quality Control | Not individually audited |
| 041 | Niche intelligence | Automatic Niche Detection | Not individually audited |
| 042 | Niche intelligence | Niche-specific Editing Strategies | Not individually audited |
| 043 | Niche intelligence | Mixed-Niche Understanding | Not individually audited |
| 044 | Niche intelligence | Style Mixing System | Not individually audited |
| 045 | Prompt system | Prompt Editor | Not individually audited |
| 046 | Prompt system | Natural-language Understanding | Not individually audited |
| 047 | Prompt system | Prompt-to-Editing-Plan | Not individually audited |
| 048 | Prompt system | Multi-reference Prompt Matching | Not individually audited |
| 049 | Prompt system | Voice Instructions | Not individually audited |
| 050 | Multilingual intelligence | Automatic Language Detection | Not individually audited |
| 051 | Multilingual intelligence | Multilingual Understanding | Not individually audited |
| 052 | Multilingual intelligence | Mixed-language Recognition | Not individually audited |
| 053 | Multilingual intelligence | Translation | Not individually audited |
| 054 | Multilingual intelligence | Bilingual Subtitles | Not individually audited |
| 055 | Multilingual intelligence | Urdu Right-to-left Rendering | Not individually audited |
| 056 | Multilingual intelligence | Multilingual Shorts | Not individually audited |
| 057 | Approval and control system | Approval Manager | Not individually audited |
| 058 | Approval and control system | Editing Plan Review | Not individually audited |
| 059 | Approval and control system | System Validation | Not individually audited |
| 060 | Approval and control system | Execution Permissions | Not individually audited |
| 061 | Approval and control system | Editing History | Not individually audited |
| 062 | Approval and control system | Revision Manager | Not individually audited |
| 063 | Self-learning system | Knowledge Database | Not individually audited |
| 064 | Self-learning system | Skill Discovery | Not individually audited |
| 065 | Self-learning system | Skill Inspection | Not individually audited |
| 066 | Self-learning system | Isolated Skill Testing | Not individually audited |
| 067 | Self-learning system | Performance Evaluation | Not individually audited |
| 068 | Self-learning system | User Feedback Learning | Not individually audited |
| 069 | Self-learning system | Strategy Improvement | Not individually audited |
| 070 | Self-learning system | Learning Dashboard | Not individually audited |

### Additions 71–109

| # | Addition group | Module | Initial implementation status |
|---:|---|---|---|
| 071 | Unified raw/reference workflow | Unified Project Workspace | Not individually audited |
| 072 | Unified raw/reference workflow | Raw Footage Intelligence | Not individually audited |
| 073 | Unified raw/reference workflow | Reference Footage Intelligence | Not individually audited |
| 074 | Unified raw/reference workflow | Cross-Video Style Comparison | Not individually audited |
| 075 | Unified raw/reference workflow | Reference-to-Footage Matching | Not individually audited |
| 076 | Unified raw/reference workflow | Natural-language Editing Brief | Not individually audited |
| 077 | Unified raw/reference workflow | Prompt Context Manager | Not individually audited |
| 078 | Professional editing intelligence | Intelligent Clip Placement | Not individually audited |
| 079 | Professional editing intelligence | Visual Storytelling Engine | Not individually audited |
| 080 | Professional editing intelligence | Motion Graphics Placement Intelligence | Not individually audited |
| 081 | Professional editing intelligence | Animation Style Matching | Not individually audited |
| 082 | Professional editing intelligence | B-roll Selection and Placement | Not individually audited |
| 083 | Professional editing intelligence | Dynamic Timeline Composition | Not individually audited |
| 084 | Professional editing intelligence | Reference-based Editing Adaptation | Not individually audited |
| 085 | Premiere Pro automation | Premiere Pro Automation Bridge | Not individually audited |
| 086 | Premiere Pro automation | Premiere Project Manager | Not individually audited |
| 087 | Premiere Pro automation | Premiere Media Import | Not individually audited |
| 088 | Premiere Pro automation | Timeline Compiler | Not individually audited |
| 089 | Premiere Pro automation | Timeline Execution Engine | Not individually audited |
| 090 | Premiere Pro automation | Motion Graphics Integration | Not individually audited |
| 091 | Premiere Pro automation | Effects and Transitions Executor | Not individually audited |
| 092 | Premiere Pro automation | Premiere Export Controller | Not individually audited |
| 093 | Premiere Pro automation | Premiere Automation Verification | Not individually audited |
| 094 | Premiere Pro automation | Timeline Recovery System | Not individually audited |
| 095 | Self-learning and free-resource discovery | GitHub Skill Researcher | Not individually audited |
| 096 | Self-learning and free-resource discovery | Free Resource Researcher | Not individually audited |
| 097 | Self-learning and free-resource discovery | License and Dependency Inspector | Not individually audited |
| 098 | Self-learning and free-resource discovery | Editing Technique Extractor | Not individually audited |
| 099 | Self-learning and free-resource discovery | Motion Graphics Skill Library | Not individually audited |
| 100 | Self-learning and free-resource discovery | Editing Skill Integration | Not individually audited |
| 101 | Self-learning and free-resource discovery | Skill Version Management | Not individually audited |
| 102 | Self-learning and free-resource discovery | Continuous Editing Evaluation | Not individually audited |
| 103 | Video quality and professional delivery | Original Quality Preservation | Not individually audited |
| 104 | Video quality and professional delivery | Source Media Integrity | Not individually audited |
| 105 | Video quality and professional delivery | Timeline Quality Inspection | Not individually audited |
| 106 | Video quality and professional delivery | Audio-Video Synchronization | Not individually audited |
| 107 | Video quality and professional delivery | Graphics and Caption Verification | Not individually audited |
| 108 | Video quality and professional delivery | Export Quality Validation | Not individually audited |
| 109 | Video quality and professional delivery | Final Project Verification | Not individually audited |

### H. Reconciliation rules and immediate next actions

- The 109 original and added modules above are the immutable product-scope baseline. New capabilities may be added as separately numbered extensions; do not replace baseline modules.
- The 53 specialist skill directories are a separate implementation/instruction inventory. They are not a substitute for the 109 product modules.
- The next audit pass must map each of the 109 rows to concrete repository paths, exact frontend controls, API endpoints, backend functions, workers, dependencies, tests and runtime evidence.
- A module may map to multiple files and multiple skills. A single skill may support multiple modules. Record these as many-to-many relationships.
- Where a module has no code, mark it **Absent**; where only a skill document exists, mark it **Instruction-only**; where code exists but integration is incomplete, mark it **Prototype** or **Integrated** as evidence supports.
- Do not mark any module **Verified** based only on file existence, historical test output, a successful build, or a documentation claim. Require current acceptance tests and target-machine end-to-end evidence.


## I. Frontend-to-backend integration trace — first pass

Audit source: `frontend/src/App.tsx`, `frontend/src/api.ts`, and `main.py` on `timeline-forensics-phase2`. This is static source tracing, not a live runtime test.

### Main workspace navigation

The active App defines nine navigation entries:

| Workspace entry | Current evidence | First-pass assessment |
|---|---|---|
| Media | Main App and `importVideo()` → `POST /import-video`; media serving route exists | Import and media foundation present; full media-bin/editor interactions require further audit |
| AI Director | App passes prompt, reference IDs, pause toggle, intensity and director preference object to `createEditingPlan()` | Request reaches backend; only selected fields currently drive cut-planner execution |
| Motion Graphics | Navigation entry exists; separate `scripts/render.py`, `engine/` and styles are present | Separate renderer; no proven end-to-end main-App orchestration |
| Audio Studio | Navigation entry exists | No dedicated audio editing API family found in the first-pass route inventory |
| Subtitles | Navigation entry exists; `scripts/captions.py` exists | Separate caption workflow; no complete subtitle-editing API family found in first-pass route inventory |
| Color Studio | Navigation entry exists | No dedicated color-grading API family found in first-pass route inventory |
| Export | Main render and Premiere XML export API functions exist | Approved-cut render and Premiere XML handoff present; full delivery presets/QC need further audit |
| Reference Library | Upload/list/analyze API functions and endpoints exist | Main reference lifecycle is wired |
| Projects | Project list/save/get/delete API functions and endpoints exist | Basic project persistence API is wired; full recovery/version semantics require tests |

### API client functions and backend routes

| Frontend API function | Backend route | First-pass result |
|---|---|---|
| `importVideo` | `POST /import-video` | Route match |
| `startTranscription` | `POST /transcribe` | Route match |
| `getTranscriptionJob` | `GET /jobs/{job_id}` | Route match |
| `getTranscript` | `GET /jobs/{job_id}/transcript` | Route match |
| `createEditingPlan` | `POST /jobs/{job_id}/editing-plan` | Route match |
| `saveApprovedEdits` | `POST /jobs/{job_id}/editing-plan/approve` | Route match |
| `exportPremiereXML` | `POST /jobs/{job_id}/premiere-export` | Route match |
| `uploadReference` | `POST /references/import` | Route match |
| `getReferences` | `GET /references` | Route match |
| `analyzeReference` | `POST /references/{reference_id}/analyze` | Route match |
| `renderApprovedVideo` | `POST /jobs/{job_id}/render` | Route match |
| `getLocalDiagnostics` | `GET /diagnostics` | Route match |
| `listStudioProjects` | `GET /projects` | Route match |
| `saveStudioProject` | `POST /projects` | Route match |
| `getStudioProject` | `GET /projects/{project_id}` | Route match |
| `deleteStudioProject` | `DELETE /projects/{project_id}` | Route match |

Additional backend routes found without a matching exported API client function in this first pass include `GET /health`, `GET /media/{filename}`, `GET /premiere/approved-jobs`, Premiere execution-history read/write, `GET /premiere/jobs/{job_id}/manifest`, job restore and edited-video download. Some may be consumed by the CEP extension or other scripts; verify before treating them as orphaned.

### AI Director execution boundary — important finding

The active App passes these fields to the API: `videoType`, `platform`, `style`, `intensity`, `removePauses`, `removeMistakes`, `captions`, `createClips`, and `targetDuration`, plus prompt and reference IDs.

The API client serializes the preference object as `director_preferences`. The backend validates and persists the supported preference keys to `director_brief.json`. However, the inspected `create_editing_plan()` command construction uses the requested pause-removal setting and intensity to run `cut.py`; the other creative preferences are not shown being executed by that cut-planning command. Therefore:

- **Request wiring:** present for the full preference object.
- **Persistence/audit trail:** present for allowed keys.
- **Execution:** only pause removal and intensity are confirmed to affect the current cut-planner invocation.
- **Not yet proven executable:** video type, platform, style, mistake removal, captions, clip creation and target duration.

Do not describe these preferences as fully implemented editing controls until each has a real execution path and a test that proves the resulting plan/output changes as expected.

### First-pass integration priorities

1. Complete an App component audit of every navigation panel, button, form and state transition; distinguish active controls from visual placeholders.
2. Trace all CEP panel actions to backend routes and host JSX functions, including execution-history and timeline-manifest paths.
3. Define typed request/response contracts for each module family; remove silent extra fields and validate unsupported preferences visibly.
4. Add end-to-end tests proving each AI Director preference either executes or is explicitly labelled as saved-only/planned.
5. Build the missing audio, subtitle, color, motion-graphics and delivery workflows as integrated services, reusing existing scripts where suitable.
6. Run the full Windows target-machine verification suite before assigning **Verified** status.
