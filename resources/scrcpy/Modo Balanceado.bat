@echo off
cd /d "%~dp0"
scrcpy.exe --keyboard=uhid --mouse=uhid --max-size=960 --max-fps=45 --video-bit-rate=2M --audio-bit-rate=96K
exit
