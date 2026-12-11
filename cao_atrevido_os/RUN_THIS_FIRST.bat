@echo off
setlocal

powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0RUN_THIS_FIRST.ps1"
if errorlevel 1 (
    echo.
    echo The C_A OS setup assistant could not start or did not complete.
    pause
    exit /b 1
)
exit /b 0
