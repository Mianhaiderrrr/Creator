$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$launcher = Join-Path $root "start_creatorstudio.ps1"
if (-not (Test-Path $launcher)) { throw "CreatorStudio AI launcher not found: $launcher" }
$taskName = "CreatorStudio AI Local Services"
$powerShell = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$userId = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$launcher`" -NoBrowser"
$action = New-ScheduledTaskAction -Execute $powerShell -Argument $arguments -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $userId
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "Starts CreatorStudio AI local backend and frontend without opening a browser." -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Host "Installed current-user startup task: $taskName" -ForegroundColor Green
Write-Host "CreatorStudio AI services are starting in the background now and will also start at Windows sign-in." -ForegroundColor Cyan
Write-Host "No administrator privileges or paid services are required." -ForegroundColor Gray
