$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$backendPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $backendPython)) {
    throw "Backend environment missing. Run .\install.ps1 first."
}
if (-not (Test-Path (Join-Path $PSScriptRoot "frontend\node_modules"))) {
    throw "Frontend dependencies missing. Run .\install.ps1 first."
}

$backendArgs = @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000")
Start-Process -FilePath $backendPython -ArgumentList $backendArgs -WorkingDirectory $PSScriptRoot

Push-Location (Join-Path $PSScriptRoot "frontend")
try {
    npm run dev -- --host 127.0.0.1
}
finally {
    Pop-Location
}
