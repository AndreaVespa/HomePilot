@echo off
cd /d "%~dp0"
where py >nul 2>nul || (echo Install Python 3.12 from python.org with Python Launcher. & pause & exit /b 1)
rem Keep the existing environment. Updates must not rebuild it.
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || (pause & exit /b 1)
)
".venv\Scripts\python.exe" -c "import pymobiledevice3; from importlib.metadata import version; assert version('pymobiledevice3') == '11.84.0'" >nul 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (pause & exit /b 1)
) else (
  echo Dipendenze gia installate. Nessuna reinstallazione necessaria.
)
echo Setup complete. Run Start-HomePilot.cmd.
pause
