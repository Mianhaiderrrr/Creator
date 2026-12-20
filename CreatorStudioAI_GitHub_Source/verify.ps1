$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
$failed = $false

function Check-Command([string]$Name) {
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) {
        Write-Host ("[OK] {0}: {1}" -f $Name, $cmd.Source) -ForegroundColor Green
    } else {
        Write-Host ("[MISSING] {0}" -f $Name) -ForegroundColor Red
        $script:failed = $true
    }
}

Check-Command "python"
Check-Command "node"
Check-Command "npm"
Check-Command "ffmpeg"
Check-Command "ffprobe"

if (Test-Path ".\.venv\Scripts\python.exe") {
    & .\.venv\Scripts\python.exe -c "import fastapi, uvicorn, multipart, PIL; print('[OK] Backend Python dependencies')"
    if ($LASTEXITCODE -ne 0) { $failed = $true }
} else {
    Write-Host "[MISSING] .venv backend environment" -ForegroundColor Red
    $failed = $true
}

if (Test-Path ".\video_env\Scripts\python.exe") {
    & .\video_env\Scripts\python.exe -c "import faster_whisper, numpy, PIL, playwright; print('[OK] Video Python dependencies')"
    if ($LASTEXITCODE -ne 0) { $failed = $true }
} else {
    Write-Host "[MISSING] video_env processing environment" -ForegroundColor Red
    $failed = $true
}

if (Test-Path ".\frontend\node_modules") {
    Push-Location frontend
    npm run build
    if ($LASTEXITCODE -ne 0) { $failed = $true }
    Pop-Location
} else {
    Write-Host "[MISSING] frontend/node_modules (run .\install.ps1)" -ForegroundColor Red
    $failed = $true
}

$skillsPath = Join-Path $PSScriptRoot ".claude\skills"
if (Test-Path $skillsPath) {
    $count = (Get-ChildItem $skillsPath -Directory).Count
    Write-Host ("[OK] Specialist skill folders: {0}" -f $count) -ForegroundColor Green
    if ($count -lt 51) { $failed = $true }
}

$modelDir = Join-Path $PSScriptRoot "models\florence2"
$modelFiles = @("vision_encoder_quantized.onnx", "embed_tokens_quantized.onnx", "encoder_model_quantized.onnx", "decoder_model_quantized.onnx")
$missingModels = @($modelFiles | Where-Object { -not (Test-Path (Join-Path $modelDir $_)) })
if ($missingModels.Count -eq 0) {
    Write-Host "[OK] Florence-2 ONNX model weights found." -ForegroundColor Green
} else {
    Write-Host ("[OPTIONAL / MISSING] Florence-2 ONNX weights: {0}" -f ($missingModels -join ", ")) -ForegroundColor Yellow
}

if ($failed) {
    Write-Host "One or more required core checks failed." -ForegroundColor Red
    exit 1
}
Write-Host "Core environment checks passed. This does not replace video render/quality tests." -ForegroundColor Green
