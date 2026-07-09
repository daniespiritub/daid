@echo off
title Compilar DANIVEX Mobilador

pyinstaller --onefile --windowed --icon=assets/icono.ico --name "DANIVEX Mobilador" launcher/main.py

pause
