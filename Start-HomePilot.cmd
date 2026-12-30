@echo off
cd /d "%~dp0"
call Prepare-Environment.cmd
if errorlevel 1 (
  pause
  exit /b 1
)
"%LOCALAPPDATA%\HomePilot\venv\Scripts\python.exe" -m homepilot
pause
