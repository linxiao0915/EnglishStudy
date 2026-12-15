# One-click setup script for EnglishStudy (Windows PowerShell 5.1+)
param(
    [switch]$SkipModels,
    [switch]$NoPause
)

$ErrorActionPreference = "Stop"
$exitCode = 0

try {
    $RootDir = Split-Path -Parent $PSScriptRoot
    Set-Location $RootDir

    Write-Host "[1/5] Preparing Python virtual environment..." -ForegroundColor Cyan
    $VenvPython = Join-Path $RootDir "backend\.venv\Scripts\python.exe"
    if (-not (Test-Path $VenvPython)) {
        python -m venv (Join-Path $RootDir "backend\.venv")
        if ($LASTEXITCODE -ne 0) { throw "Failed to create Python venv (exit $LASTEXITCODE)." }
    }
    & $VenvPython -m pip install -r (Join-Path $RootDir "backend\requirements.txt") -q
    if ($LASTEXITCODE -ne 0) { throw "Failed to install Python dependencies (exit $LASTEXITCODE)." }

    Write-Host "[2/5] Installing and building frontend..." -ForegroundColor Cyan
    Push-Location (Join-Path $RootDir "frontend")
    try {
        npm ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw "npm install failed (exit $LASTEXITCODE)." }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Frontend build failed (exit $LASTEXITCODE)." }
    } finally {
        Pop-Location
    }

    Write-Host "[3/5] Ensuring offline neural TTS & ASR models..." -ForegroundColor Cyan
    if (-not $SkipModels) {
        & $VenvPython (Join-Path $RootDir "scripts\download_offline_models.py")
    }
    if ($LASTEXITCODE -ne 0) { Write-Host "Warning: offline model download skipped; cloud TTS is disabled by default." -ForegroundColor Yellow }

    Write-Host "[4/5] Checking offline pack audio..." -ForegroundColor Cyan
    & $VenvPython (Join-Path $RootDir "scripts\prepare_audio.py") --packs-dir (Join-Path $RootDir "content\packs") --engine auto
    if ($LASTEXITCODE -ne 0) { throw "Audio preparation failed (exit $LASTEXITCODE)." }

    Write-Host "[5/5] Initializing SQLite database, dictionary, and importing lesson packs..." -ForegroundColor Cyan
    $env:PYTHONPATH = Join-Path $RootDir "backend"
    & $VenvPython -c "from app.main import create_app; create_app(); print('Database and packs ready.')"
    if ($LASTEXITCODE -ne 0) { throw "Database initialization failed (exit $LASTEXITCODE)." }

    Write-Host ""
    Write-Host "Setup complete! Run .\scripts\start.ps1 to launch." -ForegroundColor Green
} catch {
    $exitCode = 1
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "SETUP FAILED:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
} finally {
    if (-not $NoPause) {
        Write-Host ""
        Read-Host "Press Enter to close this window"
    }
}

exit $exitCode
