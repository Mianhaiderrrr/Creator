$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Require-Command([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "$Name was not found on PATH. Install it, reopen PowerShell, and run this script again."
    }
}

Require-Command "python"
Require-Command "node"
Require-Command "npm"

$nodeVersionText = node -p "process.versions.node"
$nodeVersion = [version]$nodeVersionText
$nodeSupported = (($nodeVersion.Major -eq 20 -and $nodeVersion -ge [version]"20.19.0") -or ($nodeVersion.Major -ge 22 -and $nodeVersion -ge [version]"22.12.0"))
if (-not $nodeSupported) {
    throw "Vite 8 requires Node 20.19+ or 22.12+. Detected: $nodeVersionText"
}

$pythonVersion = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0 -or $pythonVersion -ne "3.12") {
    throw "Python 3.12 is required for the tested local environments. Detected: $pythonVersion"
}

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    python -m venv .venv
}
$backendPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $backendPython -m pip install --upgrade pip
& $backendPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Backend dependency installation failed." }

if (-not (Test-Path ".\video_env\Scripts\python.exe")) {
    python -m venv video_env
}
$videoPython = Join-Path $PSScriptRoot "video_env\Scripts\python.exe"
& $videoPython -m pip install --upgrade pip
& $videoPython -m pip install -r .claude\skills\ai-video-editor\ai-video-editor\requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Video-processing dependency installation failed." }
& $videoPython -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw "Playwright Chromium installation failed." }

Push-Location frontend
try {
    npm install
    if ($LASTEXITCODE -ne 0) { throw "Frontend dependency installation failed." }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }
}
finally {
    Pop-Location
}

Write-Host ""
Write-Host "CreatorStudio AI core dependencies installed." -ForegroundColor Green
Write-Host "Next: verify FFmpeg/FFprobe with .\verify.ps1, then start with .\run.ps1."
Write-Host "Optional Florence-2 environment: .\setup-vision.ps1 (local ONNX weights are not downloaded)."
