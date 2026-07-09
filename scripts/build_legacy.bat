@echo off
setlocal
cd /d "%~dp0.."

echo ==========================================
echo DANIVEX Mobilador Legacy - Build
echo ==========================================

py -3.9 -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 9) else 1)" >nul 2>&1
if errorlevel 1 (
    echo ERROR: La version Legacy debe compilarse con Python 3.9 x64.
    echo Instala Python 3.9 x64 y vuelve a ejecutar este script.
    exit /b 1
)

py -3.9 -m pip install -r requirements-legacy.txt || exit /b 1
set DANIVEX_THEME=legacy

py -3.9 -m PyInstaller --noconfirm --clean --distpath dist\legacy --workpath build\legacy packaging\pyinstaller\danivex_legacy.spec || exit /b 1

echo.
echo Build Legacy listo en:
echo dist\legacy\DANIVEX Mobilador Legacy
endlocal
