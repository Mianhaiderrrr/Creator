# CreatorStudio AI Free Skill Library

This archive contains 51 specialist workflow skills and project instructions. It is a planning/agent-instruction library, **not a completed editor** and does not install FFmpeg, Python packages, AI models, Premiere Pro, CapCut, or OBS.

## Install
1. Extract this ZIP into `C:\CreatorStudioAI` (merge with the folder you created).
2. Open PowerShell in `C:\CreatorStudioAI`.
3. Run `Set-ExecutionPolicy -Scope Process Bypass`.
4. Run `./install.ps1`.
5. Run `./verify.ps1`.

Use a compatible coding agent that can read `CLAUDE.md` and `.claude/skills/`. If Claude Code is not available at zero cost, use a free local coding agent instead.

## Phase 1 prompt
Read `CLAUDE.md` and inspect the available skills. Build Phase 1: local media import, FFprobe metadata analysis, local speech transcription integration, scene detection, highlight suggestions, non-destructive edit decision lists, and a basic dashboard. Use free local tools only. Do not modify original footage. Test every feature before moving to Phase 2.

## Important
- Premiere integration must use supported, version-checked APIs.
- CapCut support starts with an organised handoff package (media, SRT, graphics, EDL, assembly notes); do not assume unrestricted direct timeline control.
- OBS live actions require explicit confirmation.
- Verify all third-party licences and model terms before use.
