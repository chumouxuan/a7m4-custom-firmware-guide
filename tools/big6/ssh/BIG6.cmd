@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0big6.ps1" (
  echo [ERROR] big6.ps1 not found next to this file.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0big6.ps1"
if errorlevel 1 pause
endlocal
