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

try {
    Invoke-RestMethod $backendUrl -TimeoutSec 2 | Out-Null
} catch {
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
        Invoke-RestMethod $backendUrl -TimeoutSec 2 | Out-Null
        $backendReady = $true
        break
    } catch {
        Start-Sleep -Seconds 1
    }
}
if (-not $backendReady) {
    throw "Backend did not become healthy. Check the logs folder."
}

try {
    $response = Invoke-WebRequest $frontendUrl -TimeoutSec 2
    if ($response.StatusCode -lt 200 -or $response.StatusCode -ge 500) {
        throw "Frontend returned an unhealthy status."
    }
} catch {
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
        $response = Invoke-WebRequest $frontendUrl -TimeoutSec 2
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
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

Start-Process $frontendUrl
