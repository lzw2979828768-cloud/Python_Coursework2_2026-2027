@echo off
rem Quick launcher for the QR Generator desktop app.
rem Double-click to open it, or drag a PNG/JPG onto this file to read that QR code.
setlocal
set "ROOT=%~dp0"
set "APP_DIR=%ROOT%"
set "PYW=%APP_DIR%\.venv\Scripts\pythonw.exe"
set "APP=%APP_DIR%\main_gui.py"

if not exist "%PYW%" goto :missing_env
if not exist "%APP%" goto :missing_app

if not "%~1"=="" (
    start "" /d "%APP_DIR%" "%PYW%" "%APP%" --read-image "%~1"
) else (
    start "" /d "%APP_DIR%" "%PYW%" "%APP%"
)
exit /b 0

:missing_env
echo The Python environment for this project was not found:
echo   %PYW%
echo.
echo Create it once with Python 3.13, then try again:
echo   cd /d "%APP_DIR%"
echo   py -3.13 -m venv .venv
echo   .\.venv\Scripts\python.exe -m pip install -r requirements-gui.txt
echo.
pause
exit /b 1

:missing_app
echo The application entry point was not found:
echo   %APP%
echo.
pause
exit /b 1
