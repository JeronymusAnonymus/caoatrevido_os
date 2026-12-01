@echo off
setlocal

set "PYTHON_EXE="
for /f "delims=" %%P in ('where python 2^>nul') do (
    "%%P" -c "import tkinter" >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON_EXE=%%P"
        goto :verify
    )
)

where winget >nul 2>nul
if errorlevel 1 (
    echo Python with Tkinter is missing, and winget is unavailable.
    echo Install Python 3.12 from python.org with Tcl/Tk support, then run this installer again.
    pause
    exit /b 1
)

echo Installing Python 3.12 with its bundled Tkinter support...
winget install --id Python.Python.3.12 --exact --scope user --silent --accept-package-agreements --accept-source-agreements
if errorlevel 1 (
    echo Python installation failed. Check winget and try again.
    pause
    exit /b 1
)

set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PYTHON_EXE%" (
    echo Python was installed, but its executable was not found at:
    echo "%PYTHON_EXE%"
    echo Open a new command window and run this installer again.
    pause
    exit /b 1
)

:verify
"%PYTHON_EXE%" -c "import tkinter, sqlite3, urllib.request, webbrowser; print('Python and Tkinter are ready.')"
if errorlevel 1 (
    echo Tkinter verification failed. Reinstall Python with Tcl/Tk support enabled.
    pause
    exit /b 1
)

echo No pip packages are required. Run C_A_OS.bat to start the app.
pause
