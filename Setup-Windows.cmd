@echo off
cd /d "%~dp0"
call Prepare-Environment.cmd
if errorlevel 1 (
  echo Configurazione non completata.
  pause
  exit /b 1
)
echo Configurazione completata. Avvia Start-HomePilot.cmd.
pause
