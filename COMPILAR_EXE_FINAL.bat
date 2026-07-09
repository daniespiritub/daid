@echo off
title Compilar DANIVEX Mobilador - Distribucion

cd /d "%~dp0"

echo ==========================================
echo DANIVEX Mobilador - Builds Legacy/Modern
echo ==========================================
echo.

call scripts\build_all.bat

pause
