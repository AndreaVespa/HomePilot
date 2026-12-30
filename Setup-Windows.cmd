@echo off
cd /d "%~dp0"
where py >nul 2>nul || (echo Install Python 3.12 from python.org with Python Launcher. & pause & exit /b 1)
py -3.12 -m venv .venv || (pause & exit /b 1)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || (pause & exit /b 1)
echo Setup complete. Run Start-HomePilot.cmd.
pause
