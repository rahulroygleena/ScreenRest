@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto check
py -3 -c "import sys; sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
if not errorlevel 1 goto launcher
python -c "import sys; sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto fail
goto check
:launcher
py -3 -m venv .venv
if errorlevel 1 goto fail
:check
".venv\Scripts\python.exe" -c "from PySide6 import QtWidgets, QtGui, QtCore; import sys; sys.exit(QtCore.qVersion().split('.')[0] != '6' or int(QtCore.qVersion().split('.')[1]) < 8)" >nul 2>&1
if not errorlevel 1 goto launch
echo Setting up ScreenRest. First launch requires internet access.
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
:launch
if not exist ".venv\Scripts\pythonw.exe" goto fail
start "" ".venv\Scripts\pythonw.exe" "%~dp0screenrest.py"
if errorlevel 1 goto fail
exit /b 0
:missing
echo Install Python 3.10 or newer from https://www.python.org/downloads/windows/
echo Enable the Python launcher or add Python to PATH during setup.
pause
exit /b 1
:fail
echo ScreenRest could not start. Check the message above or run Debug_ScreenRest.bat.
pause
exit /b 1
