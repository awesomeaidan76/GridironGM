@echo off
title Build the Gridiron GM app
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo Run Play.bat once first. It sets up what the build needs.
    pause
    exit /b 1
)

"venv\Scripts\python.exe" -m pip install PyQt6 pyinstaller
if errorlevel 1 (
    echo.
    echo The build tools failed to install. Check your internet connection and try again.
    pause
    exit /b 1
)

"venv\Scripts\python.exe" tools\build_app.py
if errorlevel 1 (
    echo.
    echo The app was not built. The reason is above.
    pause
    exit /b 1
)
start "" "dist"
pause
