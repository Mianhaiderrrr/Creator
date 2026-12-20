---
name: video-transcription
description: Transcribe speech locally with a configured local Whisper-compatible engine. Preserve timestamps and mark uncertain words.
---

# Video Transcription

Transcribe speech locally with a configured local Whisper-compatible engine. Preserve timestamps and mark uncertain words.

## Rules
- Work locally by default; do not call paid APIs or upload footage.
- Treat source media as read-only. Use proxies, temporary files, and versioned project files.
- Return a concise plan, inputs used, timestamps/settings, output paths, and known limitations.
- Ask for approval before destructive changes, overwrites, final exports, or live production actions.
- If a required tool or capability is unavailable, say so and offer a safe fallback.

## Output contract
1. Goal and assumptions
2. Proposed actions
3. Non-destructive edit/timeline data
4. Preview or validation steps
5. Risks, limitations, and approval needed
