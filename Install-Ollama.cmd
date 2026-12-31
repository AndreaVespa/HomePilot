@echo off
setlocal
cd /d "%~dp0"
echo HomePilot - Local AI setup (Ollama)
echo.
echo Downloading the Qwen 3 4B model needs Internet and a few GB of space.
echo No account or API key is needed.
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
    echo WinGet not found. Install App Installer from the Microsoft Store.
    goto failed
)
echo Installing the official Ollama package with WinGet...
winget install --id Ollama.Ollama --exact --source winget --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto failed
if not exist "%OLLAMA_EXE%" (
    echo Ollama was installed but could not be found.
    echo Restart Windows, then run this script again.
    goto failed
)
:installed
echo Checking the Ollama server...
rem Do not terminate an existing user's Ollama process.
powershell.exe -NoProfile -Command "try { $null=Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 3; exit 0 } catch { exit 1 }"
if not errorlevel 1 goto ready
start "HomePilot - Ollama server" "%OLLAMA_EXE%" serve
powershell.exe -NoProfile -Command "for($i=0;$i -lt 30;$i++){try{$null=Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 2; exit 0}catch{Start-Sleep -Seconds 2}}; exit 1"
if errorlevel 1 goto failed
:ready
echo Downloading or checking qwen3:4b...
"%OLLAMA_EXE%" pull qwen3:4b
if errorlevel 1 goto failed
echo.
echo Checking the downloaded model...
powershell.exe -NoProfile -Command "$m=(Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5).models | Where-Object { $_.name -eq 'qwen3:4b' -and $_.size -gt 100000000 -and -not $_.remote_host -and -not $_.remote_model }; if(-not $m){exit 1}; Write-Host ('Local model: '+$m.name); exit 0"
if errorlevel 1 goto failed
echo.
echo DONE. In HomePilot choose Ollama on this PC, then Create proposal.
echo If Ollama was already running, quit it from the system tray and open it again.
pause
exit /b 0
:failed
echo.
echo Setup not completed. Read the message above.
pause
exit /b 1
