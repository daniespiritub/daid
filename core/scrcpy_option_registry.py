LEGACY_SUPPORTED_OPTIONS = {
    "--always-on-top",
    "--audio-bit-rate",
    "--audio-buffer",
    "--audio-codec",
    "--crop",
    "--fullscreen",
    "--keyboard",
    "--max-fps",
    "--max-size",
    "--mouse",
    "--no-audio",
    "--no-video",
    "--stay-awake",
    "--shortcut-mod",
    "--turn-screen-off",
    "--video-bit-rate",
    "--video-buffer",
    "--video-codec",
    "--video-encoder",
    "--window-height",
    "--window-title",
    "--window-width",
}


MODERN_SUPPORTED_OPTIONS = LEGACY_SUPPORTED_OPTIONS | {
    "--audio-dup",
    "--display-dpi",
    "--video-codec",
    "--video-encoder",
    "--otg",
    "--gamepad",
    "--keyboard=uhid",
    "--mouse=uhid",
}


OPTION_HELP = {
    "--max-fps": {
        "name": "FPS",
        "description": "Limita los cuadros por segundo enviados por scrcpy.",
        "recommendation": "30 para bajo consumo, 60 para jugar o transmitir.",
        "risk": "Valores altos pueden subir consumo y temperatura.",
    },
    "--video-bit-rate": {
        "name": "Bitrate de video",
        "description": "Controla la calidad y peso de la imagen.",
        "recommendation": "1M a 6M suele ser suficiente.",
        "risk": "Bitrate alto puede aumentar latencia en equipos lentos.",
    },
    "--max-size": {
        "name": "Resolución máxima",
        "description": "Reduce el tamaño máximo del video.",
        "recommendation": "720p/960p para Legacy, 1280p+ para Modern.",
        "risk": "Resoluciones altas pueden bajar rendimiento.",
    },
    "--crop": {
        "name": "Recorte",
        "description": "Recorta la imagen enviada por Android.",
        "recommendation": "Usar solo si conoces el formato esperado.",
        "risk": "Un valor incorrecto puede dejar pantalla negra o recortada.",
    },
    "--display-dpi": {
        "name": "DPI",
        "description": "Ajusta la escala visual del dispositivo.",
        "recommendation": "Auto para la mayoría de usuarios.",
        "risk": "Puede alterar cómo se ve Android durante la sesión.",
    },
}


def option_name(arg):
    value = str(arg or "").strip()
    if not value.startswith("--"):
        return value
    return value.split("=", 1)[0]


def supported_options(edition):
    if str(edition or "").strip().lower() == "legacy":
        return set(LEGACY_SUPPORTED_OPTIONS)
    return set(MODERN_SUPPORTED_OPTIONS)


def is_supported(arg, edition):
    option = option_name(arg)
    if not option.startswith("--"):
        return True
    return option in supported_options(edition)


def describe_option(arg):
    return OPTION_HELP.get(option_name(arg), {
        "name": option_name(arg),
        "description": "Opción avanzada de scrcpy.",
        "recommendation": "Usar solo si sabes para qué sirve.",
        "risk": "Puede no estar disponible en Legacy.",
    })
