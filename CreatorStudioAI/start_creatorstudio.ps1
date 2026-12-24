param([switch]$NoBrowser)

$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$frontend = Join-Path $root "frontend"
$nodeModules = Join-Path $frontend "node_modules"
$logs = Join-Path $root "logs"
$backendUrl = "http://127.0.0.1:8000/health"
$frontendUrl = "http://127.0.0.1:5173"

if (-not (Test-Path $python)) {
    throw "CreatorStudio AI Python environment was not found at $python. Run the project setup first."
}
& $python -c "import fastapi, uvicorn" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "The project's .venv is missing FastAPI or Uvicorn. Install the backend requirements before launching."
}
if (-not (Test-Path (Join-Path $frontend "package.json"))) {
    throw "Frontend package.json was not found."
}
if (-not (Test-Path $nodeModules)) {
    throw "Frontend dependencies are missing. Open a terminal in frontend and run npm ci once."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "Node.js/npm is required but was not found on PATH."
}

New-Item -ItemType Directory -Path $logs -Force | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"

$backendReady = $false
try {
    $rootInfo = Invoke-RestMethod "http://127.0.0.1:8000/" -TimeoutSec 2
    if ($rootInfo.app -eq "CreatorStudio AI") { $backendReady = $true }
} catch {}
if (-not $backendReady) {
    Start-Process -FilePath $python `
        -ArgumentList @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000") `
        -WorkingDirectory $root `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "backend_$stamp.log") `
        -RedirectStandardError (Join-Path $logs "backend_error_$stamp.log") | Out-Null
}

$backendReady = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    try {
        $rootInfo = Invoke-RestMethod "http://127.0.0.1:8000/" -TimeoutSec 2
        if ($rootInfo.app -eq "CreatorStudio AI") {
            $backendReady = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 1
    }
}
if (-not $backendReady) {
    throw "Backend did not become healthy. Check the logs folder."
}

$frontendReady = $false
try {
    $response = Invoke-WebRequest $frontendUrl -TimeoutSec 2 -UseBasicParsing
    if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400 -and $response.Content -match "<title>CreatorStudio AI</title>") {
        $frontendReady = $true
    }
} catch {}
if (-not $frontendReady) {
    Start-Process -FilePath "cmd.exe" `
        -ArgumentList @("/c", "npm run dev -- --host 127.0.0.1 --strictPort") `
        -WorkingDirectory $frontend `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "frontend_$stamp.log") `
        -RedirectStandardError (Join-Path $logs "frontend_error_$stamp.log") | Out-Null
}

$frontendReady = $false
for ($attempt = 0; $attempt -lt 45; $attempt++) {
    try {
        $response = Invoke-WebRequest $frontendUrl -TimeoutSec 2 -UseBasicParsing
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400 -and $response.Content -match "<title>CreatorStudio AI</title>") {
            $frontendReady = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 1
    }
}
if (-not $frontendReady) {
    throw "Frontend did not become ready. Check the logs folder."
}

if (-not $NoBrowser) {
    Start-Process $frontendUrl
}
