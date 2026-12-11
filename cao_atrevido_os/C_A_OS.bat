@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
    echo Python with Tkinter is not installed. Run RUN_THIS_FIRST.bat first.
    pause
    exit /b 1
)
start "" pythonw "%~dp0main.py"