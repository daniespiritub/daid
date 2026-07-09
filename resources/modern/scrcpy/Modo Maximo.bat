@echo off
cd /d "%~dp0"
scrcpy.exe --window-title="DaniVex Mobilador" --keyboard=uhid --mouse=uhid --max-size=1920 --max-fps=90 --video-bit-rate=8M --audio-bit-rate=192K
pause
