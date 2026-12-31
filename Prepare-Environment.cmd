@echo off
setlocal
cd /d "%~dp0"
set "ENV=%LOCALAPPDATA%\HomePilot\venv"
if not exist "%ENV%\Scripts\python.exe" (
  where py >nul 2>nul || (echo Python Launcher not found. Install Python 3.12. & exit /b 1)
  echo Creating the Python environment, only once: %ENV%
  py -3.12 -m venv "%ENV%" || exit /b 1
)
"%ENV%\Scripts\python.exe" -c "from importlib.metadata import version; assert version('pymobiledevice3') == '11.84.0'; import pymobiledevice3" >nul 2>nul
if errorlevel 1 (
  echo Installing the USB library...
  "%ENV%\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
) else (
  echo Environment ready.
)
exit /b 0
