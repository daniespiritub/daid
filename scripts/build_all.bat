@echo off
setlocal
cd /d "%~dp0.."

call scripts\build_legacy.bat || exit /b 1
call scripts\build_modern.bat || exit /b 1

echo.
echo Builds Legacy y Modern generados correctamente.
endlocal
