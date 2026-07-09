@echo off
cd /d "%~dp0"
scrcpy.exe --keyboard=uhid --mouse=uhid --max-size=1280 --max-fps=60 --video-bit-rate=4M --audio-bit-rate=128K
exit
