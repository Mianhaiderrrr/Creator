# CreatorStudio AI — Premiere Pro 23.x CEP adapter

Compatibility adapter for the detected Premiere Pro 23.2.0 installation (CEP 11). It is isolated from the AI planner and future UXP adapter.

## Current milestones

- Load a dockable CreatorStudio AI panel in Premiere Pro 23.x.
- Verify CEP-to-ExtendScript transport with a harmless `1+1` call.
- Read the active project, project path, active sequence, and Premiere version.
- Detect projects opened from an Auto-Save folder and block media import into those recovery files.
- Import user-selected source media into the active project's root bin after an explicit panel click and native file-picker selection.
- Do not create a sequence or place media on the timeline.

## Media import behavior

The **Import Media to Project** action opens Premiere's native multi-select file dialog and calls:

```jsx
app.project.importFiles(filePaths, false, app.project.rootItem, false)
```

Warning dialogs are not suppressed. Media is imported into the Project panel only; no timeline edits are performed. The panel accepts common video, audio, and image extensions and reports Premiere's result.

Before importing, save a normal working project with **File > Save As**. The extension checks the active project's path and disables the import button when the path contains `Auto-Save`. This prevents importing into a recovery/auto-save project.

## Install

From the repository root in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
& ".\CreatorStudioAI\premiere_automation\install_cep_panel.ps1" -Install
```

Close and reopen Premiere Pro after installation. Open **Window > Extensions (Legacy) > CreatorStudio AI** and click **Connect to Premiere**.

## Compatibility and safety boundaries

This adapter targets Premiere Pro 23.x via CEP/ExtendScript. The media import operation is user-triggered and isolated from the approval/planning engine. It does not create sequences, alter clips, save projects, or render. The next milestone is to connect the backend's approved editing-plan decisions to a validated Premiere operation queue.

Keep the CEP adapter isolated so a future UXP adapter can replace it without changing the AI planner.
