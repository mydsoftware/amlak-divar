@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  set PYTHON=python
) else (
  set PYTHON=py
)
if not exist ".venv\Scripts\python.exe" (
  %PYTHON% -m venv .venv
  if errorlevel 1 goto failed
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip -i https://mirror-pypi.runflare.com/simple
if errorlevel 1 goto failed
python -m pip install -r requirements.txt -i https://mirror-pypi.runflare.com/simple
if errorlevel 1 goto failed
echo.
echo Installation completed. Run run_dashboard.bat or run_scraper.bat.
pause
exit /b 0
:failed
echo Installation failed. Check Python and internet access.
pause
exit /b 1
