# Validated cold restore script (stops server first, rejects corrupted archive without touching current data)
param(
    [string]$Archive = "",
    [switch]$NoPause
)

$ErrorActionPreference = "Stop"
$exitCode = 0

try {
    $RootDir = Split-Path -Parent $PSScriptRoot
    $VenvPython = Join-Path $RootDir "backend\.venv\Scripts\python.exe"
    if (-not (Test-Path $VenvPython)) {
        throw "Backend venv not found. Run .\scripts\setup.ps1 first."
    }

    if (-not $Archive) {
        if ($NoPause) {
            throw "Missing required -Archive parameter."
        }
        $Archive = Read-Host "Enter path to backup .zip archive"
    }
    if (-not $Archive -or -not (Test-Path $Archive)) {
        throw "Backup archive not found: '$Archive'"
    }

    & (Join-Path $PSScriptRoot "stop.ps1") -NoPause

    & $VenvPython (Join-Path $PSScriptRoot "backup_cli.py") restore $Archive
    if ($LASTEXITCODE -ne 0) {
        throw "Restore rejected or failed (exit code $LASTEXITCODE). Existing data was NOT modified."
    }
    Write-Host "Restore completed successfully. Run .\scripts\start.ps1 to launch." -ForegroundColor Green
} catch {
    $exitCode = 1
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "RESTORE FAILED:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
} finally {
    if (-not $NoPause) {
        Write-Host ""
        Read-Host "Press Enter to close this window"
    }
}

exit $exitCode
