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
$pythonCheck = 'import ast; from pathlib import Path; ast.parse(Path(r"' + $mainPath + '").read_text(encoding="utf-8-sig")); print("Backend Python syntax: PASS")'
& $python.Source -c $pythonCheck
if ($LASTEXITCODE -ne 0) { throw "Backend Python syntax check failed." }

$node = Get-Command node -ErrorAction Stop
& $node.Source --check $panelPath
if ($LASTEXITCODE -ne 0) { throw "CEP panel JavaScript syntax check failed." }
Write-Host "CEP panel JavaScript syntax: PASS" -ForegroundColor Green

$hostCheck = 'const fs=require("fs"); new Function(fs.readFileSync(process.argv[1],"utf8")); console.log("ExtendScript host syntax: PASS");'
& $node.Source -e $hostCheck $hostPath
if ($LASTEXITCODE -ne 0) { throw "ExtendScript host syntax check failed." }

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
    'allow_origins=["http://localhost:5173", "null"]'
)) {
    if (-not $backend.Contains($marker)) {
        throw "Backend Premiere bridge marker is missing: $marker"
    }
}
Write-Host "Premiere backend bridge routes and local CORS: PASS" -ForegroundColor Green

Write-Host ""
Write-Host "All local static checks passed. Restart the FastAPI backend and Premiere Pro to load the updated bridge." -ForegroundColor Cyan
