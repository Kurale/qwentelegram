@echo off
chcp 65001 >nul
cd /d "%~dp0"
python tools\build_site.py
echo.
echo === Local preview: http://localhost:8787 ===
echo (Ctrl+C to stop)
echo.
start "" http://localhost:8787
python -m http.server 8787 --directory site
