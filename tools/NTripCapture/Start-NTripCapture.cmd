@echo off
where pwsh.exe >nul 2>&1
if errorlevel 1 (
    powershell.exe -NoLogo -NoProfile -File "%~dp0NTripCapture.ps1" %*
) else (
    pwsh.exe -NoLogo -NoProfile -File "%~dp0NTripCapture.ps1" %*
)
if errorlevel 1 echo Capture could not start or stopped with an error. See the message above.
pause
