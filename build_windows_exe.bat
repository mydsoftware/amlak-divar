@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run install_windows.bat
  pause
  exit /b 1
)
call ".venv\Scripts\activate.bat"
python -m PyInstaller --noconfirm --clean --onedir --windowed --name AmlakDivar ^
  --hidden-import scrape_dezful --hidden-import divar_map --hidden-import neighborhoods ^
  --hidden-import osm_city_index --hidden-import market_analytics --hidden-import market_intelligence --hidden-import campaign_reports ^
  --hidden-import openpyxl --hidden-import jdatetime --hidden-import pandas --hidden-import requests ^
  --add-data "data\neighborhoods_dezful.geojson;data" ^
  desktop_app.py
if errorlevel 1 goto failed
if exist "installer\AmlakDivarSetup.iss" (
  where ISCC.exe >nul 2>nul
  if not errorlevel 1 ISCC.exe "installer\AmlakDivarSetup.iss"
)
echo.
echo Build completed: dist\AmlakDivar
echo For a Windows installer, install Inno Setup and compile installer\AmlakDivarSetup.iss
pause
exit /b 0
:failed
echo Build failed. Review the error above.
pause
exit /b 1
