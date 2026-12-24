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

## Startup behavior

- Reuses a backend that already responds at `127.0.0.1:8000/health`.
- Otherwise starts Uvicorn bound only to loopback.
- Reuses an already responding frontend at `127.0.0.1:5173`.
- Otherwise starts Vite in strict-port mode.
- Waits for both services before opening the browser.
- Writes service output to the project's `logs` folder.
- Stops with an actionable error if prerequisites are missing or a service fails to start.

## Current limitation

This is the first single-shortcut startup milestone, not a packaged installer. The project still needs its Python environment and Node dependencies prepared once. The launcher does not yet provide a native desktop window, automatic update mechanism, or coordinated shutdown control. Keep the project folder in place after creating the shortcut because the shortcut points to the launcher script in that folder.
