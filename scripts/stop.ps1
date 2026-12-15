# One-click stop script for EnglishStudy
param(
    [switch]$NoPause
)

$ErrorActionPreference = "Stop"
$exitCode = 0

try {
    $RootDir = Split-Path -Parent $PSScriptRoot
    $PidFile = Join-Path $RootDir "data\server.pid"

    if (-not (Test-Path $PidFile)) {
        Write-Host "No running EnglishStudy server found (pid file missing)." -ForegroundColor Yellow
    } else {
        $targetPid = Get-Content $PidFile -ErrorAction SilentlyContinue
        if ($targetPid) {
            $proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
            if ($proc) {
                Stop-Process -Id $targetPid -Force
                Start-Sleep -Milliseconds 500
                Write-Host "Stopped EnglishStudy server (PID $targetPid)." -ForegroundColor Green
            } else {
                Write-Host "Process $targetPid is no longer running." -ForegroundColor Yellow
            }
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
} catch {
    $exitCode = 1
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "STOP FAILED:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
} finally {
    if (-not $NoPause) {
        Write-Host ""
        Read-Host "Press Enter to close this window"
    }
}

exit $exitCode
