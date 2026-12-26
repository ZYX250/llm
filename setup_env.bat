@echo off
setlocal
cd /d "%~dp0"

set "PY_CMD="
where py >nul 2>nul
if not errorlevel 1 (
    py -3.11 --version >nul 2>nul
    if not errorlevel 1 set "PY_CMD=py -3.11"
)
if "%PY_CMD%"=="" (
    where python >nul 2>nul
    if not errorlevel 1 set "PY_CMD=python"
)
if "%PY_CMD%"=="" (
    echo [ERR] Python was not found. Please install Python 3.11.9 and add it to PATH.
    pause
    exit /b 1
)

echo [setup] Using %PY_CMD% ...
%PY_CMD% start.py --setup-only
if errorlevel 1 (
    echo.
    echo [ERR] Environment initialization failed. Please read the messages above.
    pause
    exit /b 1
)
echo.
echo [OK] Environment is ready. Run start.py to launch the application.
pause
