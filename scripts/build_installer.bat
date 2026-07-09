@echo off
setlocal
cd /d "%~dp0.."

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 7\ISCC.exe"

if not exist "%ISCC%" (
    echo ERROR: No se encontro ISCC.exe.
    echo Instala Inno Setup 6.3+ o Inno Setup 7 y vuelve a ejecutar este script.
    echo Descarga recomendada: https://jrsoftware.org/isdl.php
    exit /b 1
)

echo Usando Inno Setup:
echo "%ISCC%"

if not exist "dist\legacy\DANIVEX Mobilador Legacy\DANIVEX Mobilador Legacy.exe" (
    echo ERROR: Falta el build Legacy. Ejecuta scripts\build_legacy.bat.
    exit /b 1
)

if not exist "dist\modern\DANIVEX Mobilador Modern\DANIVEX Mobilador Modern.exe" (
    echo ERROR: Falta el build Modern. Ejecuta scripts\build_modern.bat.
    exit /b 1
)

"%ISCC%" packaging\installer\DaniVexMobilador.iss || exit /b 1

echo.
echo Instalador generado en packaging\installer\Output
endlocal
