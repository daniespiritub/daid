DaniVex Mobilador - Distribucion

Estructura preparada:
- resources/legacy/  recursos para Windows 7, 8 y 8.1
- resources/modern/  recursos para Windows 10 y 11
- packaging/pyinstaller/ specs separados de PyInstaller
- packaging/installer/ instalador Inno Setup inteligente
- scripts/ scripts de compilacion

Compilar Modern:
scripts\build_modern.bat

Compilar Legacy:
scripts\build_legacy.bat

Compilar ambas:
scripts\build_all.bat
o
COMPILAR_DISTRIBUCION.bat

Crear instalador:
scripts\build_installer.bat
o
CREAR_INSTALADOR.bat

Notas:
- Legacy debe compilarse con Python 3.8 x64.
- Modern puede compilarse con el Python actual del equipo.
- El instalador elige automaticamente Legacy en Windows 7/8/8.1 y Modern en Windows 10/11.
- Los logs y configuraciones se guardan en %LOCALAPPDATA%\DaniVex Mobilador\.
