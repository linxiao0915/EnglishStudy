# One-click start script for EnglishStudy
# Default: localhost only (127.0.0.1:8010).
# Use -LanHttps -Passcode <secret> -CertFile <cert.pem> -KeyFile <key.pem> for family LAN HTTPS.
param(
    [switch]$LanHttps,
    [string]$Passcode = "",
    [string]$CertFile = "",
    [string]$KeyFile = "",
    [int]$Port = 8010,
    [switch]$NoPause
)

$ErrorActionPreference = "Stop"
$exitCode = 0

function Test-PortInUse {
    param([int]$CheckPort)
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $CheckPort)
        $listener.Start()
        $listener.Stop()
        return $false
    } catch {
        return $true
    }
}

try {
    $RootDir = Split-Path -Parent $PSScriptRoot
    $DataDir = Join-Path $RootDir "data"
    $PidFile = Join-Path $DataDir "server.pid"
    $VenvPython = Join-Path $RootDir "backend\.venv\Scripts\python.exe"

    if (-not (Test-Path $VenvPython)) {
        throw "Backend venv not found. Please run .\scripts\setup.ps1 first."
    }
    if (Test-Path $PidFile) {
        $oldPid = Get-Content $PidFile -ErrorAction SilentlyContinue
        if ($oldPid -and (Get-Process -Id $oldPid -ErrorAction SilentlyContinue)) {
            throw "EnglishStudy server is already running (PID $oldPid). Run .\scripts\stop.ps1 first."
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
    if (Test-PortInUse -CheckPort $Port) {
        throw "Port $Port is already in use by another process. Try a different port, e.g.: .\scripts\start.ps1 -Port 8020"
    }

    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

    $env:ENGLISH_STUDY_ROOT = $RootDir
    $env:ENGLISH_STUDY_PORT = "$Port"
    $uvicornArgs = @("-m", "uvicorn", "app.main:app", "--app-dir", (Join-Path $RootDir "backend"), "--port", "$Port")

    if ($LanHttps) {
        if (-not $Passcode) {
            throw "Family passcode is required in -LanHttps mode. Example: .\scripts\start.ps1 -LanHttps -Passcode 'MyHome123'"
        }
        if (-not $CertFile) { $CertFile = Join-Path $RootDir "certs\lan-cert.pem" }
        if (-not $KeyFile) { $KeyFile = Join-Path $RootDir "certs\lan-key.pem" }
        if (-not (Test-Path $CertFile) -or -not (Test-Path $KeyFile)) {
            throw "HTTPS cert/key not found ($CertFile / $KeyFile). See docs\HANDOFF.md to generate trusted LAN cert with mkcert."
        }
        $env:ENGLISH_STUDY_LAN_MODE = "1"
        $env:ENGLISH_STUDY_HOST = "0.0.0.0"
        $env:ENGLISH_STUDY_PASSCODE = $Passcode
        $uvicornArgs += @("--host", "0.0.0.0", "--ssl-certfile", $CertFile, "--ssl-keyfile", $KeyFile)
        $displayUrl = "https://<YOUR_LAN_IP>:$Port"
    } else {
        $env:ENGLISH_STUDY_LAN_MODE = "0"
        $env:ENGLISH_STUDY_HOST = "127.0.0.1"
        $env:ENGLISH_STUDY_PASSCODE = ""
        $uvicornArgs += @("--host", "127.0.0.1")
        $displayUrl = "http://127.0.0.1:$Port"
    }

    $logOut = Join-Path $DataDir "server.stdout.log"
    $logErr = Join-Path $DataDir "server.stderr.log"
    $proc = Start-Process -FilePath $VenvPython -ArgumentList $uvicornArgs -WorkingDirectory $RootDir -RedirectStandardOutput $logOut -RedirectStandardError $logErr -PassThru -WindowStyle Hidden
    Set-Content -Path $PidFile -Value $proc.Id

    Start-Sleep -Seconds 2
    if ($proc.HasExited) {
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
        $errDetail = ""
        if (Test-Path $logErr) {
            $errDetail = (Get-Content $logErr -Tail 25) -join "`n"
        }
        throw "Server exited unexpectedly (code $($proc.ExitCode)).`n$errDetail"
    }

    Write-Host "EnglishStudy started (PID $($proc.Id)) at $displayUrl" -ForegroundColor Green
} catch {
    $exitCode = 1
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Red
    Write-Host "START FAILED:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "========================================" -ForegroundColor Red
} finally {
    if (-not $NoPause) {
        Write-Host ""
        Read-Host "Press Enter to close this window"
    }
}

exit $exitCode
