@echo off
setlocal
cd /d "%~dp0"
set "ENV=%LOCALAPPDATA%\HomePilot\venv"
if not exist "%ENV%\Scripts\python.exe" (
  where py >nul 2>nul || (echo Python Launcher assente. Installa Python 3.12. & exit /b 1)
  echo Creo l'ambiente stabile, una sola volta: %ENV%
  py -3.12 -m venv "%ENV%" || exit /b 1
)
"%ENV%\Scripts\python.exe" -c "from importlib.metadata import version; assert version('pymobiledevice3') == '11.84.0'; import pymobiledevice3" >nul 2>nul
if errorlevel 1 (
  echo Installazione iniziale o aggiornamento dipendenza...
  "%ENV%\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
) else (
  echo Ambiente locale gia pronto. Nessuna reinstallazione.
)
exit /b 0
