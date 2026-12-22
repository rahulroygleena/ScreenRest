@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run Start_ScreenRest.bat to create the local environment.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" screenrest.py
pause
