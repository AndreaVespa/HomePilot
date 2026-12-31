@echo off
powershell.exe -NoProfile -File "%~dp0Install-HomePilot.ps1"
if errorlevel 1 pause
