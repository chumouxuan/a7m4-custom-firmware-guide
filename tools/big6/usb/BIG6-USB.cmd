@echo off
setlocal
rem ===========================================================================
rem  BIG6 on a Sony A7 IV - one click (Windows)
rem
rem  Sends Arcane Lantern's "Big 6" step to the camera over USB.
rem  RAM only: a cold boot (battery out for 10 seconds) restores stock.
rem
rem  The step, its libraries and the open gate test kit are Arcane Lantern's work:
rem    https://github.com/ArcaneLantern   GPL-3.0-only with additional terms (NOTICE)
rem  This launcher and the driver handling around it are ours; the kit is unmodified.
rem ===========================================================================
cd /d "%~dp0"

rem --- ask for administrator once, in this same window ----------------------
net session >nul 2>&1
if errorlevel 1 (
  echo Requesting administrator rights ^(accept the UAC prompt^) ...
  powershell.exe -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b 0
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0big6-usb.ps1" %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo [exit %RC%] - read the messages above.
pause
exit /b %RC%
