@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=%LOCALAPPDATA%\HomePilot\venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo Ambiente locale assente. Esegui Setup-Windows.cmd una volta.
  pause
  exit /b 1
)
"%PYTHON%" -m homepilot --diagnose
echo.
echo Copia qui il risultato se il collegamento non funziona.
pause
