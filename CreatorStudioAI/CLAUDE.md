# CreatorStudio AI — Project Rules

## Mission
Build a local-first AI Editing Director for gaming recordings, streams, vlogs, podcasts, motion graphics, and short-form video.

## Zero-cost policy
- No paid APIs, metered cloud services, or required subscriptions.
- Prefer local tools and free coding agents. Verify current licensing and model terms before adding dependencies.
- Do not assume that a free model or binary is commercially permissive.

## Safety and media integrity
- Never modify original footage.
- Use non-destructive edit decision lists (EDLs), project manifests, proxies, and versioned outputs.
- Ask before overwriting, exporting final deliverables, or performing live OBS actions.
- Keep credentials and local service secrets out of source control.

## Hardware target
Windows laptop, Intel Core i7, 16 GB RAM, Intel integrated graphics.
Prefer CPU-compatible workflows, proxies, 540p/720p previews, and one heavy AI/render job at a time.
Do not promise real-time heavy effects or guaranteed 1080p60 rendering.

## Architecture direction
- Frontend: React + TypeScript + Vite
- Backend: Python + FastAPI
- Media: FFmpeg/FFprobe
- Metadata: SQLite
- Analysis candidates: local Whisper-compatible transcription, PySceneDetect, OpenCV, librosa
- Desktop wrapper: Tauri (evaluate later)
- Integrations: Premiere UXP where supported; CapCut organised handoff until official timeline APIs are verified; OBS WebSocket for live production.

## Phase 1
1. Local media import
2. FFprobe metadata inspection
3. Local transcription interface
4. Scene detection
5. Highlight suggestions
6. Non-destructive EDL
7. Basic dashboard and preview

## Development rules
- Inspect the machine and installed versions before installing packages.
- Pin compatible dependency versions.
- Test each feature before proceeding.
- Keep setup instructions beginner-friendly and Windows PowerShell compatible.
- Read relevant specialist skills in `.claude/skills/` before implementing a task.
