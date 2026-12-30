@echo off
setlocal
cd /d "%~dp0"
echo HomePilot - Configurazione Ollama locale
echo.
echo Il download del modello Qwen 3 4B richiede Internet e alcuni GB di spazio.
echo Nessun account o chiave API necessari.
echo.
rem Configure user-level Ollama settings before starting the server.
powershell.exe -NoProfile -Command "[Environment]::SetEnvironmentVariable('OLLAMA_NO_CLOUD','1','User'); [Environment]::SetEnvironmentVariable('OLLAMA_HOST','127.0.0.1:11434','User')"
if errorlevel 1 goto failed
set "OLLAMA_NO_CLOUD=1"
set "OLLAMA_HOST=127.0.0.1:11434"
set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if exist "%OLLAMA_EXE%" goto installed
for %%I in (ollama.exe) do set "OLLAMA_FOUND=%%~$PATH:I"
if defined OLLAMA_FOUND (
    set "OLLAMA_EXE=%OLLAMA_FOUND%"
    goto installed
)
where winget >nul 2>nul
if errorlevel 1 (
    echo WinGet non disponibile. Installa App Installer dal Microsoft Store.
    goto failed
)
echo Installazione del pacchetto ufficiale Ollama tramite WinGet...
winget install --id Ollama.Ollama --exact --source winget --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto failed
if not exist "%OLLAMA_EXE%" (
    echo Ollama installato ma eseguibile non trovato nel percorso standard.
    echo Riapri questo script dopo aver riavviato Windows o aggiunto Ollama al PATH.
    goto failed
)
:installed
echo Verifica server Ollama...
rem Do not terminate an existing user's Ollama process.
powershell.exe -NoProfile -Command "try { $null=Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 3; exit 0 } catch { exit 1 }"
if not errorlevel 1 goto ready
start "HomePilot - Ollama server locale" "%OLLAMA_EXE%" serve
powershell.exe -NoProfile -Command "for($i=0;$i -lt 30;$i++){try{$null=Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 2; exit 0}catch{Start-Sleep -Seconds 2}}; exit 1"
if errorlevel 1 goto failed
:ready
echo Download o verifica di qwen3:4b...
"%OLLAMA_EXE%" pull qwen3:4b
if errorlevel 1 goto failed
echo.
echo Verifico modello scaricato localmente...
powershell.exe -NoProfile -Command "$m=(Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5).models | Where-Object { $_.name -eq 'qwen3:4b' -and $_.size -gt 100000000 -and -not $_.remote_host -and -not $_.remote_model }; if(-not $m){exit 1}; Write-Host ('Modello locale: '+$m.name); exit 0"
if errorlevel 1 goto failed
echo.
echo COMPLETATO. In HomePilot scegli Ollama - Qwen 3 4B e Genera proposta.
echo Se Ollama era gia in esecuzione, chiudilo dalla tray e riaprilo affinche le nuove impostazioni cloud abbiano effetto.
pause
exit /b 0
:failed
echo.
echo Installazione o verifica non completata. Leggi il messaggio precedente.
pause
exit /b 1
