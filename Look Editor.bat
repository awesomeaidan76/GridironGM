@echo off
title Gridiron GM Look Editor
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo Run Play.bat once first. It sets up what the Look Editor needs.
    pause
    exit /b 1
)

"venv\Scripts\python.exe" look_editor.py
if errorlevel 1 (
    echo.
    echo The Look Editor closed with an error. The reason is above.
    pause
)
