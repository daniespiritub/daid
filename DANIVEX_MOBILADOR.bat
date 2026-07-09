@echo off
cd /d "%~dp0"
title DaniVex Mobilador

:menu
cls
echo ==========================================
echo DaniVex Mobilador
echo ==========================================
echo.
echo 1. Iniciar desde codigo (requiere Python + dependencias instaladas)
echo 2. Compilar Legacy + Modern
echo 3. Crear instalador (requiere haber compilado antes)
echo 4. Salir
echo.

set /p opcion="Elige una opcion (1-4): "

if "%opcion%"=="1" goto iniciar
if "%opcion%"=="2" goto compilar
if "%opcion%"=="3" goto instalador
if "%opcion%"=="4" goto fin
goto menu

:iniciar
cd /d "%~dp0launcher"
python main.py
cd /d "%~dp0"
pause
goto menu

:compilar
call scripts\build_all.bat
pause
goto menu

:instalador
call scripts\build_installer.bat
pause
goto menu

:fin
