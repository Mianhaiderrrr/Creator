[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$mainPath = Join-Path $projectRoot "main.py"
$panelPath = Join-Path $PSScriptRoot "cep_extension\panel.js"
$hostPath = Join-Path $PSScriptRoot "cep_extension\host.jsx"
$manifestPath = Join-Path $PSScriptRoot "cep_extension\CSXS\manifest.xml"

foreach ($path in @($mainPath, $panelPath, $hostPath, $manifestPath)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required bridge file is missing: $path"
    }
}

$python = Get-Command python -ErrorAction Stop
& $python.Source -m py_compile $mainPath
if ($LASTEXITCODE -ne 0) { throw "Backend Python syntax check failed." }
Write-Host "Backend Python syntax: PASS" -ForegroundColor Green

$node = Get-Command node -ErrorAction Stop
& $node.Source --check $panelPath
if ($LASTEXITCODE -ne 0) { throw "CEP panel JavaScript syntax check failed." }

$tempHostPath = Join-Path $env:TEMP ("CreatorStudioAI-host-check-" + [guid]::NewGuid().ToString("N") + ".js")
try {
    Copy-Item -LiteralPath $hostPath -Destination $tempHostPath -Force
    & $node.Source --check $tempHostPath
    if ($LASTEXITCODE -ne 0) { throw "ExtendScript host syntax check failed." }
} finally {
    if (Test-Path -LiteralPath $tempHostPath) {
        Remove-Item -LiteralPath $tempHostPath -Force
    }
}
Write-Host "CEP panel and ExtendScript syntax: PASS" -ForegroundColor Green

try {
    [xml]$manifest = Get-Content -LiteralPath $manifestPath -Raw
    if ($manifest.ExtensionManifest.ExecutionEnvironment.HostList.Host.Name -ne "PPRO") {
        throw "Manifest host is not Premiere Pro."
    }
    Write-Host "CEP manifest XML: PASS" -ForegroundColor Green
} catch {
    throw "CEP manifest validation failed: $($_.Exception.Message)"
}

$backend = Get-Content -LiteralPath $mainPath -Raw
foreach ($marker in @(
    '@app.get("/premiere/approved-jobs")',
    '@app.get("/premiere/jobs/{job_id}/manifest")',
    'allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "null"]'
)) {
    if (-not $backend.Contains($marker)) {
        throw "Backend Premiere bridge marker is missing: $marker"
    }
}
Write-Host "Premiere backend routes and all expected local CORS origins: PASS" -ForegroundColor Green

Write-Host ""
Write-Host "All static checks passed. This does not replace a live Premiere timeline test." -ForegroundColor Cyan
