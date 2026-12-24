$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$launcher = Join-Path $root "start_creatorstudio.ps1"
if (-not (Test-Path $launcher)) {
    throw "Launcher script not found: $launcher"
}

$desktop = [Environment]::GetFolderPath("Desktop")
if (-not (Test-Path $desktop)) {
    throw "Could not locate the current user's Desktop folder."
}

$shortcutPath = Join-Path $desktop "CreatorStudio AI.lnk"
$powerShell = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $powerShell
$shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$launcher`""
$shortcut.WorkingDirectory = $root
$shortcut.Description = "Start CreatorStudio AI local backend and frontend"
$shortcut.WindowStyle = 7
$shortcut.Save()

Write-Host "Desktop shortcut created: $shortcutPath" -ForegroundColor Green
Write-Host "Double-click CreatorStudio AI to start the local services and open the workspace."
