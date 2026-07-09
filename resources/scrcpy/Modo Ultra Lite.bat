@echo off
cd /d "%~dp0"
scrcpy.exe --keyboard=uhid --mouse=uhid --max-size=720 --max-fps=30 --video-bit-rate=1M --audio-bit-rate=64K
exit
