DANIVEX Mobilador - Botones corregidos

Cambios:
- Los botones de modos ahora buscan scrcpy.exe y adb.exe en varias rutas.
- Funciona empaquetado con PyInstaller y también con recursos externos junto al EXE.
- Si falta scrcpy.exe o adb.exe, muestra un mensaje claro.
- COMPILAR_EXE_FINAL.bat copia resources y assets a dist como respaldo.

Importante:
Para que los botones abran el modo:
resources/scrcpy/scrcpy.exe debe existir.
resources/platform-tools/adb.exe debe existir, o también puede estar en resources/scrcpy/adb.exe.

Compila con:
COMPILAR_EXE_FINAL.bat

Luego ejecuta:
dist/DANIVEX Mobilador.exe
