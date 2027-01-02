@echo off
setlocal
REM Run the Civitai Download Manager application

REM Change to the directory of this batch file
cd /d "%~dp0civitai-manager"

REM Launch the application with Python (ensure Python is on your PATH)
python main.py --new-style%*
set "result=%errorlevel%"

REM Keep a double-click launch open after exit.
if "%~1"=="" pause
exit /b %result%
