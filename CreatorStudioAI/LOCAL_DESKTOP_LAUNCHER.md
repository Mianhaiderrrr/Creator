# CreatorStudio AI — one-click Windows launcher

The desktop launcher starts the local FastAPI backend and Vite frontend, waits for both health checks, and opens the workspace in the default browser. It does not require paid APIs or cloud services.

## Prerequisites

- Windows PowerShell 5.1 or newer.
- The project's `.venv` with FastAPI and Uvicorn installed.
- Node.js/npm and the frontend dependencies installed in `frontend/node_modules`.
- FFmpeg/FFprobe and local models remain managed by the existing project setup.

The launcher intentionally does not install packages or download models automatically.

## Install the desktop shortcut

From the CreatorStudioAI project folder, run once:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install_desktop_shortcut.ps1
```

This creates **CreatorStudio AI.lnk** on the current user's Desktop. Double-click it to start the services and open:

`http://127.0.0.1:5173`

## Automatic startup for the Premiere panel

To avoid opening PowerShell or starting the frontend/backend manually, run this one-time setup from the project folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\\install_startup_supervisor.ps1
```

It registers a current-user Windows Task Scheduler task that starts the backend and Vite frontend in the background when you sign in. It does not open a browser. When the Premiere panel opens, it checks backend readiness, automatically attempts the Premiere connection, and loads approved jobs when both sides are ready. Use **Open Full Studio** in the panel only when you want the full browser workspace.

Remove the automatic startup task with:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\\uninstall_startup_supervisor.ps1
```

This is sign-in startup, not a CEP panel launching operating-system processes. If you stop the services after sign-in, the panel reports that the backend is unavailable; sign out/in or use the existing desktop launcher to recover. The one-time setup must be run by the Windows user who uses Premiere.

## Startup behavior

- Reuses a backend only when the root endpoint identifies CreatorStudio AI.
- Otherwise starts Uvicorn bound only to loopback.
- Checks that the project's Python environment can import FastAPI and Uvicorn before startup.
- Reuses a frontend only when its page title identifies CreatorStudio AI.
- Otherwise starts Vite in strict-port mode.
- Waits for both services before opening the browser.
- Writes service output to the project's `logs` folder.
- Stops with an actionable error if prerequisites are missing or a service fails to start.

## Project library behavior

CreatorStudio AI can save project snapshots into the local `projects/studio_projects` folder and list, open, or delete those records. Snapshots store project configuration and review metadata, not source video bytes or a native Premiere `.prproj` file. Reopening restores supported settings; source media and transcription/editing sessions must be loaded or regenerated. Review decisions are retained in the saved record but are not automatically reattached to a newly generated plan.

## Current limitation

This is the first single-shortcut startup milestone, not a packaged installer. The project still needs its Python environment and Node dependencies prepared once. The launcher does not yet provide a native desktop window, automatic update mechanism, or coordinated shutdown control. Keep the project folder in place after creating the shortcut because the shortcut points to the launcher script in that folder.
