# CreatorStudio AI — Premiere Pro 23.x CEP adapter

Compatibility adapter for the detected Premiere Pro 23.2.0 installation (CEP 11). It is isolated from the AI planner and future UXP adapter.

## Current milestone

- Load a dockable CreatorStudio AI panel in Premiere Pro 23.x.
- Verify the CEP-to-ExtendScript transport with a harmless `1+1` call.
- Verify that the manifest-loaded host script is available.
- Read the active project, project path, active sequence, and Premiere version.
- Make no timeline, media, or project changes.

## Important ExtendScript compatibility detail

ExtendScript does not provide `JSON.stringify()` as a native built-in. The host adapter therefore returns a small newline-delimited string, which the CEP panel parses. Do not add JSON serialization to host-side JSX unless a JSON library is explicitly bundled and loaded.

## Install

From the repository root in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
& ".\CreatorStudioAI\premiere_automation\install_cep_panel.ps1"
& ".\CreatorStudioAI\premiere_automation\install_cep_panel.ps1" -Install
```

The first command is a dry run. The second copies the extension to the current user's CEP extensions folder and enables unsigned CEP 11 development extensions for the current Windows user. It backs up an existing folder with the same extension name before replacing it.

Restart Premiere Pro. Open **Window > Extensions (Legacy) > CreatorStudio AI**.

## Troubleshooting

- **Basic ExtendScript test fails:** check that Premiere is fully launched and the panel is running inside Premiere.
- **Host script not loaded:** check `CSXS/manifest.xml` and the `ScriptPath` entry, confirm `host.jsx` exists in the installed extension folder, then restart Premiere.
- **No active project:** open or create a project in Premiere and click Connect again.

## Safety boundary

This milestone is read-only. It does not import media, create sequences, modify clips, save projects, or render. The next milestone will connect a validated, user-approved operation queue to this adapter and verify every Premiere action.

## Compatibility note

Premiere Pro 23.x uses CEP/ExtendScript. Newer Premiere versions use UXP as the forward-looking extension platform. Keep this adapter isolated; do not make the AI planner depend on CEP-specific code.
