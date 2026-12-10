@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if exist "dist\AmlakDivar\AmlakDivar.exe" (
  start "" "dist\AmlakDivar\AmlakDivar.exe"
  exit /b 0
)
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" desktop_app.py
) else (
  echo First run install_windows.bat
  pause
)
