[CmdletBinding()]
param([switch]$Install)

$ErrorActionPreference = "Stop"
$source = Join-Path $PSScriptRoot "cep_extension"
$destination = Join-Path $env:APPDATA "Adobe\CEP\extensions\CreatorStudioAI"
$registryPath = "HKCU:\Software\Adobe\CSXS.11"

if (-not (Test-Path (Join-Path $source "CSXS\manifest.xml"))) {
    throw "CEP extension source is incomplete: $source"
}

Write-Host "CreatorStudio AI - Premiere CEP panel installer" -ForegroundColor Cyan
Write-Host "Premiere target: 23.x / CEP 11"
Write-Host "Source: $source"
Write-Host "Destination: $destination"
Write-Host "This panel currently performs a read-only connection test."

if (-not $Install) {
    Write-Host "Dry run only. Re-run with -Install to copy the panel and enable unsigned CEP 11 development extensions." -ForegroundColor Yellow
    exit 0
}

New-Item -ItemType Directory -Force -Path (Split-Path $destination -Parent) | Out-Null
if (Test-Path $destination) {
    $backup = "$destination.backup_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
    Copy-Item -LiteralPath $destination -Destination $backup -Recurse
    Write-Host "Existing extension backed up to: $backup" -ForegroundColor Yellow
    Remove-Item -LiteralPath $destination -Recurse -Force
}
Copy-Item -LiteralPath $source -Destination $destination -Recurse -Force

New-Item -Path $registryPath -Force | Out-Null
$previous = (Get-ItemProperty -Path $registryPath -Name PlayerDebugMode -ErrorAction SilentlyContinue).PlayerDebugMode
New-ItemProperty -Path $registryPath -Name PlayerDebugMode -PropertyType String -Value "1" -Force | Out-Null

$reportDir = Join-Path (Split-Path $PSScriptRoot -Parent) "reports"
New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
[ordered]@{
    installed_at = (Get-Date).ToString("o")
    extension_path = $destination
    premiere_target = "23.x"
    cep_runtime = "11"
    player_debug_mode_previous = $previous
    player_debug_mode_current = "1"
    restart_required = $true
} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $reportDir "cep_install.json") -Encoding UTF8

Write-Host "Panel installed. Close and reopen Premiere Pro, then look under Window > Extensions (Legacy) > CreatorStudio AI." -ForegroundColor Green
Write-Host "Unsigned CEP development mode was enabled for the current Windows user under CSXS.11 only." -ForegroundColor Yellow
