@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo ابتدا install_windows.bat را اجرا کنید.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" market_intelligence.py %*
pause
