DaniVex Mobilador - Release Candidate

Estado del release:
- DaniVex Mobilador esta preparado para pruebas externas controladas.
- Legacy esta orientado a Windows 7 SP1 x64, Windows 8 y Windows 8.1.
- Modern esta orientado a Windows 10 y Windows 11.
- Windows 7 SP1 x64 queda marcado como Legacy Experimental.
- En Legacy, DaniVex limita el comando generado a valores mas seguros cuando el perfil usa ajustes extremos: 120 FPS, 30M de bitrate y 1920 de max-size.

Uso basico:
1. Instala DaniVex Mobilador usando el instalador.
2. Conecta el Android por USB.
3. Activa Opciones de desarrollador y Depuracion USB.
4. Acepta el permiso ADB en el movil.
5. Abre Inicio.
6. Elige un perfil o pulsa Iniciar DaniVex.
7. Usa Configuracion para diagnostico, logs, atajos internos, Modo Avanzado y reparacion ADB.

Secciones principales:
- Inicio: estado del dispositivo, perfil actual, Iniciar DaniVex, Detener y resumen USB/WiFi, FPS y bitrate.
- Conexion: ADB, USB, WiFi Guiado, Reiniciar ADB y limpieza de conexiones.
- Pantalla: resolucion, pantalla completa, DPI y recorte.
- Video y Audio: FPS, bitrate, codecs, buffers y audio.
- Controles: acceso simple a Control sin video.
- Perfiles: crear, aplicar, editar, duplicar, importar y exportar perfiles.
- Configuracion: Discord RPC opcional, atajos internos, Modo Avanzado, diagnostico, logs y herramientas de soporte.
- Acerca de: version, enlaces oficiales y creditos.

Perfiles incluidos:
- Jugar Competitivo: baja latencia y respuesta rapida.
- Stream OBS/TikTok: captura estable para directos.
- Control sin video: entrada ligera sin enviar imagen.
- WiFi Guiado: base para conexion WiFi.
- Perfil Personalizado: ajustes editables.

Discord RPC:
- Se activa o desactiva desde Configuracion con "Mostrar actividad en Discord".
- Es opcional y queda apagado por defecto.
- Usa el Application ID oficial interno de DaniVex Mobilador.
- Si Discord no esta abierto, DaniVex no muestra errores ni se bloquea.
- Si Discord se abre despues, DaniVex intenta reconectar automaticamente.
- Por privacidad, no muestra seriales, IP, rutas locales ni logs.
- Si hay un Android conectado, DaniVex puede mostrar apps conocidas como Free Fire, Free Fire MAX, TikTok, YouTube, WhatsApp, Instagram o Facebook.

WiFi Guiado:
- Primero conecta el telefono por USB.
- Pulsa Preparar WiFi.
- Si DaniVex detecta IP, usa Conectar IP.
- Si no detecta IP automaticamente, escribe la IP manual desde Ajustes > WiFi del telefono.
- Puedes escribir IP sola o IP:PUERTO; si omites el puerto se usa 5555.
- Para volver a cable, conecta USB y pulsa Volver USB.

Datos de usuario:
- Los perfiles, logs, preferencias y HUD se guardan en LOCALAPPDATA, fuera de la carpeta del programa.
- En esta RC los datos del usuario se conservan al desinstalar.
- Esto evita borrar perfiles, logs y diagnosticos por accidente.

Requisitos para ejecutar:
- Windows de 64 bits.
- Android con Depuracion USB activada.
- Cable USB de datos para la primera conexion.
- En Windows 7 SP1 x64 puede requerirse Universal C Runtime / KB2999226.
- Windows 7 de 32 bits no esta garantizado.

Requisitos para compilar:
- Legacy: Python 3.9 x64, pip y requirements-legacy.txt.
- Modern: Python 3.11 x64, pip y requirements-modern.txt.
- Instalador: Inno Setup 6.3+ o 7 con ISCC.exe disponible.

Comandos de build:
- Legacy: scripts\build_legacy.bat
- Modern: scripts\build_modern.bat
- Instalador: scripts\build_installer.bat

Checklist de pruebas:
- Windows 7 SP1 x64: instalar Legacy, abrir Inicio, probar Conexion, diagnosticar USB, iniciar Jugar Competitivo, revisar HUD, cerrar y verificar que no queden scrcpy.exe ni adb.exe de DaniVex.
- Windows 8: instalar Legacy, probar Perfiles, Configuracion, Reparar ADB y desinstalacion conservando datos.
- Windows 8.1: instalar Legacy, probar WiFi Guiado, Control sin video, HUD compacto/expandido y cierre limpio.
- Windows 10: instalar Modern, probar Jugar Competitivo, Stream OBS/TikTok, exportar/importar perfiles, HUD, Apariencia y atajos internos.
- Windows 11: instalar Modern, probar todas las secciones, Configuracion, desinstalacion y reinstalacion conservando perfiles.

Enlaces oficiales:
- Discord: https://discord.gg/AmTUUANzRr
- TikTok: https://www.tiktok.com/@.mashesp
- YouTube: https://www.youtube.com/@mdanivex
- Web: https://danivex.com/

Notas de compatibilidad:
- Legacy y Modern no deben mezclar recursos manualmente.
- Algunos nombres internos de carpetas o scripts conservan Mobilador/Legacy/Modern para no romper builds existentes.

Historial (resuelto):
- Se corrigio un NameError de BASE_DIR en versiones antiguas del build de un solo archivo.
- Se corrigio la busqueda de scrcpy.exe/adb.exe en varias rutas para que los botones de modo siempre los encuentren.
- El icono de scrcpy.exe ya no requiere edicion manual con Resource Hacker: se reemplaza automaticamente junto con el resto de assets.
- El lanzamiento de scrcpy ya no depende de un .bat temporal; se ejecuta directo desde el proceso principal con cierre limpio.
