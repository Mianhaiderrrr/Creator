$checks = @("git", "node", "npm", "python", "ffmpeg", "ffprobe")
foreach ($name in $checks) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) {
        Write-Host ("[OK] {0}: {1}" -f $name, $cmd.Source) -ForegroundColor Green
    } else {
        Write-Host ("[MISSING] {0}" -f $name) -ForegroundColor Yellow
    }
}
$skillsPath = Join-Path $PSScriptRoot ".claude\skills"
if (Test-Path $skillsPath) {
    Write-Host ("[OK] Skills: {0}" -f (Get-ChildItem $skillsPath -Directory).Count) -ForegroundColor Green
}
