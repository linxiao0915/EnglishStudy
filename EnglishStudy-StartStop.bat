@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

set "ROOT_DIR=%~dp0"
set "PID_FILE=%ROOT_DIR%data\server.pid"
set "URL=http://127.0.0.1:8010"

:MENU
cls
set "STATUS_TEXT=STOPPED"
set "SERVER_PID="
if exist "%PID_FILE%" (
    set /p SERVER_PID=<"%PID_FILE%"
    if defined SERVER_PID (
        powershell -NoProfile -Command "if (Get-Process -Id !SERVER_PID! -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }" >nul 2>&1
        if !errorlevel!==0 (
            set "STATUS_TEXT=RUNNING (PID !SERVER_PID!)"
        )
    )
)

echo ==============================================
echo   EnglishStudy Control Console
echo ==============================================
echo   Status : !STATUS_TEXT!
echo   URL    : %URL%
echo ----------------------------------------------
echo   [1] Start server and open browser
echo   [2] Stop server
echo   [3] Restart server and open browser
echo   [4] Cold backup (DB + recordings + packs)
echo   [0] Exit
echo ==============================================
echo.
set "CHOICE="
set /p "CHOICE=Please select [0-4]: "

if "%CHOICE%"=="1" goto DO_START
if "%CHOICE%"=="2" goto DO_STOP
if "%CHOICE%"=="3" goto DO_RESTART
if "%CHOICE%"=="4" goto DO_BACKUP
if "%CHOICE%"=="0" goto DO_EXIT

echo.
echo [WARN] Invalid choice "%CHOICE%". Please enter 0, 1, 2, 3 or 4.
pause
goto MENU

:DO_START
echo.
echo [INFO] Starting EnglishStudy server...
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%scripts\start.ps1" -NoPause
if !errorlevel!==0 (
    echo [OK] Started at %URL%
    start "" "%URL%"
) else (
    echo [ERROR] Start failed. See details above.
)
echo.
pause
goto MENU

:DO_STOP
echo.
echo [INFO] Stopping EnglishStudy server...
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%scripts\stop.ps1" -NoPause
if !errorlevel!==0 (
    echo [ERROR] Stop failed. See details above.
) else (
    echo [OK] Stopped.
)
echo.
pause
goto MENU

:DO_RESTART
echo.
echo [INFO] Restarting EnglishStudy server...
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%scripts\stop.ps1" -NoPause
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%scripts\start.ps1" -NoPause
if !errorlevel!==0 (
    echo [OK] Restarted at %URL%
    start "" "%URL%"
) else (
    echo [ERROR] Restart failed. See details above.
)
echo.
pause
goto MENU

:DO_BACKUP
echo.
echo [INFO] Running consistent cold backup (will stop server first)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%scripts\backup.ps1" -NoPause
if !errorlevel!==0 (
    echo [OK] Backup saved in data\backups\
) else (
    echo [ERROR] Backup failed. See details above.
)
echo.
pause
goto MENU

:DO_EXIT
exit /b 0
