[CmdletBinding()]
param([string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot), [switch]$LaunchPremiere)
$ErrorActionPreference = "Continue"
function Add-Candidate([System.Collections.Generic.List[string]]$List, [string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { return }
    $expanded = [Environment]::ExpandEnvironmentVariables($Path.Trim('"'))
    if (Test-Path -LiteralPath $expanded -PathType Leaf) {
        $resolved = (Resolve-Path -LiteralPath $expanded).Path
        if (-not $List.Contains($resolved)) { $List.Add($resolved) }
    }
}
$candidates = [System.Collections.Generic.List[string]]::new()
$registryRoots = @('HKLM:\SOFTWARE\Adobe\Premiere Pro','HKLM:\SOFTWARE\WOW6432Node\Adobe\Premiere Pro','HKCU:\SOFTWARE\Adobe\Premiere Pro','HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Adobe Premiere Pro.exe','HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Adobe Premiere Pro.exe')
foreach ($root in $registryRoots) {
    if (Test-Path $root) {
        try {
            $item = Get-ItemProperty -Path $root -ErrorAction Stop
            foreach ($prop in @('Path','InstallPath','InstallDir','(default)')) {
                if ($item.PSObject.Properties.Name -contains $prop) {
                    $v = [Environment]::ExpandEnvironmentVariables(([string]$item.$prop).Trim().Trim('"'))
                    if ($v) {
                        try {
                            if (Test-Path -LiteralPath $v -PathType Leaf -ErrorAction Stop) { Add-Candidate $candidates $v }
                            else { Add-Candidate $candidates (Join-Path $v 'Adobe Premiere Pro.exe') }
                        } catch { }
                    }
                }
            }
            foreach ($sub in (Get-ChildItem $root -ErrorAction SilentlyContinue)) {
                $v = [Environment]::ExpandEnvironmentVariables(([string](Get-ItemProperty $sub.PSPath -ErrorAction SilentlyContinue).Path).Trim().Trim('"'))
                if ($v) {
                    try {
                        if (Test-Path -LiteralPath $v -PathType Leaf -ErrorAction Stop) { Add-Candidate $candidates $v }
                        else { Add-Candidate $candidates (Join-Path $v 'Adobe Premiere Pro.exe') }
                    } catch { }
                }
            }
        } catch {}
    }
}
foreach ($root in @("$env:ProgramFiles\Adobe","$env:ProgramFiles(x86)\Adobe")) {
    if (Test-Path $root) {
        Get-ChildItem -LiteralPath $root -Directory -Filter 'Adobe Premiere Pro*' -ErrorAction SilentlyContinue | ForEach-Object { Add-Candidate $candidates (Join-Path $_.FullName 'Adobe Premiere Pro.exe') }
    }
}
$running = Get-Process -Name 'Adobe Premiere Pro' -ErrorAction SilentlyContinue | Select-Object -First 1
$found = @()
foreach ($path in $candidates) {
    $f = Get-Item -LiteralPath $path
    $found += [pscustomobject]@{ executable=$path; file_version=$f.VersionInfo.FileVersion; product_version=$f.VersionInfo.ProductVersion }
}
$python = Get-Command python -ErrorAction SilentlyContinue
$pythonVersion = $null
$modules = @{}
if ($python) {
    $pythonVersion = (& python --version 2>&1 | Out-String).Trim()
    foreach ($m in @('pywinauto','pyautogui','win32com','pytest')) {
        & python -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('$m') else 1)" 2>$null
        $modules[$m] = ($LASTEXITCODE -eq 0)
    }
}
$report = [ordered]@{
    generated_at=(Get-Date).ToString('o'); computer=$env:COMPUTERNAME
    windows=(Get-CimInstance Win32_OperatingSystem).Caption
    premiere_detected=($found.Count -gt 0); premiere_installations=$found
    premiere_running=[bool]$running
    running_process_path=if ($running) { try { $running.Path } catch { $null } } else { $null }
    python_executable=if ($python) { $python.Source } else { $null }
    python_version=$pythonVersion; python_modules=$modules
    project_root=(Resolve-Path $ProjectRoot).Path; launch_requested=[bool]$LaunchPremiere
}
$outDir=Join-Path $ProjectRoot 'reports'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$outFile=Join-Path $outDir 'premiere_diagnostics.json'
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $outFile -Encoding UTF8
$report | ConvertTo-Json -Depth 6
Write-Host ([Environment]::NewLine + "Report saved: $outFile") -ForegroundColor Green
if ($LaunchPremiere -and $found.Count -gt 0 -and -not $running) {
    Start-Process -FilePath $found[0].executable
    Write-Host "Premiere launch requested. This diagnostic does not modify any project." -ForegroundColor Yellow
}
if ($found.Count -eq 0) { Write-Warning "Premiere Pro executable was not found automatically. We need its installed path before enabling automation." }
