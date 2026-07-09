DaniVex Mobilador Legacy resources

Esta carpeta contiene los recursos usados para compilar la edición Legacy.
Objetivo: Windows 7 SP1, Windows 8 y Windows 8.1.

Antes de publicar una versión Legacy real, valida que los binarios incluidos
en scrcpy/ y platform-tools/ funcionen en Windows 7. Esta estructura ya está
preparada para sustituirlos sin tocar el código de la aplicación.

Nota de compatibilidad:
- Windows 7 SP1 x64 queda marcado como Legacy Experimental.
- Windows 7 puede requerir Universal C Runtime / KB2999226 para ejecutar binarios modernos de ADB/scrcpy.
- Windows 7 de 32 bits no esta garantizado.
