@echo off
setlocal
rem Restore this PC's normal USB mass-storage driver (USBSTOR) for the camera,
rem removing the WinUSB bindings the BIG6 toolkit installed for 054C:0DA5 / 054C:0336.
cd /d "%~dp0"
net session >nul 2>&1
if errorlevel 1 (
  echo Requesting administrator rights ^(accept the UAC prompt^) ...
  powershell.exe -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b 0
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0restore-usb.ps1" %*
echo.
pause
exit /b %ERRORLEVEL%
