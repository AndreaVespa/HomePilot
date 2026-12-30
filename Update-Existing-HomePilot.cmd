@echo off
setlocal
cd /d "%~dp0"
echo HomePilot - aggiornamento in-place
echo Se hai estratto una nuova copia, indica la cartella della vecchia HomePilot con .venv.
set /p "TARGET=Percorso cartella HomePilot esistente: "
set "TARGET=%TARGET:"=%"
if not defined TARGET goto failed
for %%I in ("%TARGET%") do set "TARGET=%%~fI"
if not exist "%TARGET%\homepilot\__init__.py" (
  echo Cartella HomePilot non trovata.
  goto failed
)
if not exist "%TARGET%\.venv\Scripts\python.exe" (
  echo La cartella indicata non contiene un ambiente Python gia installato.
  goto failed
)
if /I "%TARGET%\"=="%~dp0" (
  echo Sei gia nella cartella aggiornata.
  pause
  exit /b 0
)
echo Copio i file applicativi senza modificare .venv, dati salvati o Ollama.
robocopy "%~dp0homepilot" "%TARGET%\homepilot" /E /XD __pycache__ /NJH /NJS /NP
if errorlevel 8 goto failed
for %%F in (Start-HomePilot.cmd Setup-Windows.cmd Install-Ollama.cmd Update-Existing-HomePilot.cmd requirements.txt README.md) do (
    copy /Y "%~dp0%%F" "%TARGET%\%%F" >nul || goto failed
)
echo Aggiornamento completato. Avvia Start-HomePilot.cmd dalla cartella originale.
echo Nota: aggiorna il codice sorgente, non modifica eventuali commit Git.
pause
exit /b 0
:failed
echo Aggiornamento non completato.
pause
exit /b 1
