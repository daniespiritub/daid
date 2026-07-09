@echo off
title DANIVEX Optimizacion PC

echo DANIVEX Optimizacion PC
echo.

echo Limpiando archivos temporales del usuario...
del /s /f /q "%TEMP%\*" >nul 2>&1
for /d %%x in ("%TEMP%\*") do rd /s /q "%%x" >nul 2>&1

echo Limpiando cache temporal de Windows...
del /s /f /q "C:\Windows\Temp\*" >nul 2>&1
for /d %%x in ("C:\Windows\Temp\*") do rd /s /q "%%x" >nul 2>&1

echo Limpiando cache DNS...
ipconfig /flushdns >nul 2>&1

echo Vaciando papelera...
PowerShell.exe -NoProfile -Command "Clear-RecycleBin -Force" >nul 2>&1

echo Optimizacion completada.
exit
