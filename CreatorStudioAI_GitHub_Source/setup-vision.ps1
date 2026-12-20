$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw "Python 3.12 was not found on PATH." }

if (-not (Test-Path ".\vision_env\Scripts\python.exe")) {
    python -m venv vision_env
}

$visionPython = Join-Path $PSScriptRoot "vision_env\Scripts\python.exe"
& $visionPython -m pip install --upgrade pip
& $visionPython -m pip install -r requirements-vision.txt

$modelDir = Join-Path $PSScriptRoot "models\florence2"
$required = @(
    "vision_encoder_quantized.onnx",
    "embed_tokens_quantized.onnx",
    "encoder_model_quantized.onnx",
    "decoder_model_quantized.onnx"
)
$missing = @($required | Where-Object { -not (Test-Path (Join-Path $modelDir $_)) })

if ($missing.Count -gt 0) {
    Write-Warning "Python dependencies are installed, but Florence-2 cannot run yet."
    Write-Warning "Missing local ONNX weights in $modelDir : $($missing -join ', ')"
    Write-Warning "Place the licensed model files there; this script does not download model weights."
} else {
    Write-Host "Florence-2 dependencies and all four ONNX model files are present." -ForegroundColor Green
}
