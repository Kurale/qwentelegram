@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo === [1/3] Build site ===
python tools\build_site.py
if errorlevel 1 goto :fail

echo === [2/3] Commit ===
git add -A
git status --short

set MSG=%~1
if "%MSG%"=="" set MSG=update interactives %date% %time%
git commit -m "%MSG%"
if errorlevel 1 echo (nothing to commit? continuing)

echo === [3/3] Push (deploys automatically via GitHub Actions) ===
git push
if errorlevel 1 goto :fail

echo.
echo [ok] Pushed. Check Actions tab in ~1-2 min for the deploy.
exit /b 0

:fail
echo [FAIL] Deploy failed. See messages above.
exit /b 1
