$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$frontend = Join-Path $root "frontend"

$healthUrl = "http://127.0.0.1:8000/health"

try {
    $health = Invoke-RestMethod $healthUrl -TimeoutSec 3
    Write-Host "Existing backend is healthy. Reusing it." -ForegroundColor Green
}
catch {
    Write-Host "Starting backend..." -ForegroundColor Cyan

    $logs = Join-Path $root "logs"
    New-Item -ItemType Directory -Path $logs -Force | Out-Null

    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"

    $backend = Start-Process `
        -FilePath $python `
        -ArgumentList @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000") `
        -WorkingDirectory $root `
        -RedirectStandardOutput (Join-Path $logs "backend_$stamp.log") `
        -RedirectStandardError (Join-Path $logs "backend_error_$stamp.log") `
        -PassThru

    Start-Sleep -Seconds 3

    try {
        $health = Invoke-RestMethod $healthUrl -TimeoutSec 5
    }
    catch {
        throw "Backend failed to become healthy. Check the logs folder."
    }
}

Write-Host "Backend: http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "API docs: http://127.0.0.1:8000/docs"

Write-Host "`nStarting frontend..." -ForegroundColor Cyan

Push-Location $frontend
try {
    npm run dev -- --host 127.0.0.1
}
finally {
    Pop-Location
}
