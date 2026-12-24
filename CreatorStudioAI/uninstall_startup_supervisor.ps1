$ErrorActionPreference = "Stop"
$taskName = "CreatorStudio AI Local Services"
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($task) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Host "Removed startup task: $taskName" -ForegroundColor Green
} else {
    Write-Host "Startup task is not installed: $taskName" -ForegroundColor Yellow
}
