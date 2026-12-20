# CreatorStudio AI

Local-first AI-assisted video editing workspace for Windows. The project combines a React + TypeScript editor, FastAPI backend, FFmpeg media processing, local Whisper transcription, a human-approved edit-decision workflow, a reference-video library, Premiere XML export, and specialist editing workflows.

## Core principles

- Local processing; no paid API or subscription is required by the core workflow.
- Original footage is preserved. Edits are planned and reviewed before rendering.
- AI scene descriptions and visual evidence are suggestions, not proof of scene meaning.
- No semantic cut is applied without the user's approval.
- CPU-first compatibility for Windows laptops; long videos and AI analysis may take time.

## Requirements

- Windows 10/11
- Python 3.12
- Node.js and npm compatible with the Vite version in `frontend/package.json`
- FFmpeg and FFprobe on PATH
- Internet access for initial package/model downloads only; runtime media processing is local

## Install

Open PowerShell in the project root and run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install.ps1
.\verify.ps1
```

The installer creates:
- `.venv` for FastAPI backend and tests
- `video_env` for Whisper, NumPy, Playwright, captions and editing scripts
- `frontend/node_modules` for the React/Vite interface

The installer also installs Playwright Chromium for the local motion-graphics renderer. It does not download large AI model weights.

## Start

```powershell
.\run.ps1
```

The backend runs at `http://127.0.0.1:8000`; Vite serves the frontend at `http://127.0.0.1:5173`.

## Optional Florence-2 visual analysis

Run:

```powershell
.\setup-vision.ps1
```

This creates `vision_env` and installs the CPU ONNX dependencies. The four quantized ONNX model files must already be placed in `models/florence2`:

- `vision_encoder_quantized.onnx`
- `embed_tokens_quantized.onnx`
- `encoder_model_quantized.onnx`
- `decoder_model_quantized.onnx`

Model weights are not included in this source repository. Verify their provenance and licence before using or redistributing them. Florence captions remain unverified evidence; the system must not treat them as automatic editing instructions.

## Main project layout

- `main.py` — FastAPI application and API endpoints
- `frontend/src/App.tsx` — primary editor interface
- `frontend/src/Director.tsx` — AI Director controls
- `frontend/src/api.ts` — frontend/backend API client
- `.claude/skills/ai-video-editor/ai-video-editor/scripts/` — transcription, silence/mistake planning, cut rendering, captions and motion-graphics rendering
- `.claude/skills/ai-video-editor/ai-video-editor/engine/` — graphics preview/render engine
- `tools/` — Florence-2 workers, scene classification, sampling and continuity utilities
- `.claude/skills/` — specialist workflow library
- `projects/` — project data, test reports and local edit plans
- `backups/` — historical snapshots; not runtime entry points

## Important scripts

- `install.ps1` — create environments, install dependencies, install Chromium and build the frontend
- `verify.ps1` — check required commands, Python environments, frontend build and optional Florence weights
- `run.ps1` — launch backend and frontend
- `setup-vision.ps1` — install optional Florence-2 dependencies

## Tests

Backend endpoint tests:

```powershell
.\.venv\Scripts\python.exe -m pytest test_decision_endpoint.py test_render_endpoint.py -q
```

Aspect-ratio helper tests:

```powershell
.\video_env\Scripts\python.exe -m pytest test_output_dimensions.py -q
```

Scene-sampling historical scripts may reference a specific local test-project path. They are evidence/diagnostics, not portable CI tests.

## Known limitations — do not mistake these for completed features

- The Florence-2 ONNX weights are not committed in this repository; visual analysis requires the four local files listed above.
- Machine-generated visual captions are not human verification and do not authorize cuts.
- Automatic semantic narrative preservation, robust repetition/retake understanding, B-roll sourcing, beat-aware music editing, and advanced speaker-aware pacing still require further implementation and validation.
- The Premiere XML exporter is a handoff path; it is not a substitute for testing in the target Premiere Pro version.
- The 51+ specialist skill folders are workflow instructions, not 51 independently executable application modules.
- Motion-graphics layouts should be visually checked for each aspect ratio and style, especially portrait compositions.

## Data and privacy

Media, transcripts, project state, and renders are stored locally in project folders. Do not commit private media, API keys, credentials, or personal information. Review the repository's `.gitignore` before pushing local assets.
