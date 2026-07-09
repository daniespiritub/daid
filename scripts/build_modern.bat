@echo off
setlocal
cd /d "%~dp0.."

echo ==========================================
echo DANIVEX Mobilador Modern - Build
echo ==========================================

py -3.11 -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 11) else 1)" >nul 2>&1
if errorlevel 1 (
    echo ERROR: No se encontro Python 3.11.
    echo Instala Python 3.11.9 x64 y vuelve a ejecutar este script.
    echo Descarga recomendada: https://www.python.org/downloads/release/python-3119/
    exit /b 1
)

py -3.11 -m pip install -r requirements-modern.txt || exit /b 1
set DANIVEX_THEME=modern

py -3.11 -m PyInstaller --noconfirm --clean --distpath dist\modern --workpath build\modern packaging\pyinstaller\danivex_modern.spec || exit /b 1

echo.
echo Build Modern listo en:
echo dist\modern\DANIVEX Mobilador Modern
endlocal
