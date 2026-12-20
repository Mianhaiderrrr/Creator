$ErrorActionPreference = "Stop"
$skillsPath = Join-Path $PSScriptRoot ".claude\skills"
if (-not (Test-Path $skillsPath)) { throw "Skills folder not found: $skillsPath" }
$count = (Get-ChildItem $skillsPath -Directory).Count
if ($count -lt 51) { throw "Expected at least 51 skills; found $count" }
Write-Host "CreatorStudio AI skill library found. Skills: $count" -ForegroundColor Green
Write-Host "No paid APIs or dependencies were installed."
