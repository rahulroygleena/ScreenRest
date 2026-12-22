@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run Start_ScreenRest.bat once first, then quit ScreenRest using its tray menu.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install pyinstaller
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name ScreenRest --icon "assets\ScreenRest.ico" --add-data "assets;assets" screenrest.py
if errorlevel 1 goto fail
echo Built dist\ScreenRest.exe. Keep it in a permanent folder before enabling startup.
pause
exit /b 0
:fail
echo Build failed. Read the error above.
pause
exit /b 1
