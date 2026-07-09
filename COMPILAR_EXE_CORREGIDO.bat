@echo off
title Compilar DANIVEX Mobilador

python -m PyInstaller --onefile --windowed --icon=assets/icono.ico --name "DANIVEX Mobilador" --add-data "resources;resources" --add-data "assets;assets" launcher/main.py

pause
