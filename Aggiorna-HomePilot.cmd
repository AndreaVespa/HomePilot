@echo off
setlocal
cd /d "%~dp0"
echo Chiudi la finestra HomePilot e il suo terminale prima di aggiornare.
git remote get-url origin >nul 2>nul
if errorlevel 1 (
  echo Repository non collegato. Avvia Collega-GitHub.cmd una volta.
  pause
  exit /b 1
)
git pull --ff-only
if errorlevel 1 (
  echo Aggiornamento non applicato. Nessuna modifica forzata.
  pause
  exit /b 1
)
call Start-HomePilot.cmd
