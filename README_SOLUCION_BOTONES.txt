DANIVEX Mobilador - Solución botones scrcpy

Cambio realizado:
- Los botones ahora crean y ejecutan un BAT temporal:
  resources/scrcpy/danivex_start_mode.bat
- Se abre una consola para ver errores reales de scrcpy.
- Se genera log:
  resources/scrcpy/danivex_scrcpy_log.txt

Si presionas un modo y no abre, revisa ese log.

IMPORTANTE:
Debe existir:
resources/scrcpy/scrcpy.exe
resources/scrcpy/adb.exe o resources/platform-tools/adb.exe

Compila con:
COMPILAR_EXE_FINAL.bat
