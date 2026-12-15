# Consistent cold backup script (stops server first, then archives DB + recordings + packs + SHA256 manifest)
param(
    [string]$Output = "",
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

    & (Join-Path $PSScriptRoot "stop.ps1") -NoPause

    $cliArgs = @((Join-Path $PSScriptRoot "backup_cli.py"), "backup")
    if ($Output) {
        $cliArgs += @("--output", $Output)
    }

    & $VenvPython @cliArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Backup failed with exit code $LASTEXITCODE."
    }
    Write-Host "Backup completed successfully." -ForegroundColor Green
} catch {
    $exitCode = 1
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "BACKUP FAILED:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
} finally {
    if (-not $NoPause) {
        Write-Host ""
        Read-Host "Press Enter to close this window"
    }
}

exit $exitCode
