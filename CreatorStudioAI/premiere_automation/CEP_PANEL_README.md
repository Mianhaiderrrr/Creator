# CreatorStudio AI — Premiere Pro 23.x CEP adapter

This is a compatibility adapter for the detected Premiere Pro 23.2.0 installation (CEP 11). It is deliberately isolated from the AI planner and the future UXP adapter.

## Current milestone

- Load a dockable CreatorStudio AI panel in Premiere Pro 23.x.
- Call a read-only ExtendScript function through the CEP host bridge.
- Display the active project, project path, active sequence, and Premiere version.
- Make no timeline, media, or project changes.

## Install

From the repository root in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
& ".\CreatorStudioAI\premiere_automation\install_cep_panel.ps1"
& ".\CreatorStudioAI\premiere_automation\install_cep_panel.ps1" -Install
```

The first command is a dry run. The second copies the extension to the current user's CEP extensions folder and enables unsigned CEP 11 development extensions for the current Windows user. It backs up an existing folder with the same extension name before replacing it.

Restart Premiere Pro. Open **Window > Extensions (Legacy) > CreatorStudio AI**.

## Safety boundary

This milestone is read-only. It does not import media, create sequences, modify clips, save projects, or render. The next milestone will connect a validated, user-approved operation queue to this adapter and verify every Premiere action.

## Compatibility note

Premiere Pro 23.x uses CEP/ExtendScript. Newer Premiere versions use UXP as the forward-looking extension platform. Keep this adapter isolated; do not make the AI planner depend on CEP-specific code.
