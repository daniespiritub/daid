import copy


PROFILE_SCHEMA_VERSION = 2


DEFAULT_ICON = "gamepad"
DEFAULT_COLOR = "#E11D48"


SECTION_DEFAULTS = {
    "video": {
        "enabled": True,
        "fps": 45,
        "bitrate": "2M",
        "codec": "auto",
        "encoder": "auto",
        "max_size": 960,
        "resolution": "960p",
        "buffer": "auto",
        "low_latency": False,
    },
    "audio": {
        "enabled": True,
        "bitrate": "96K",
        "codec": "auto",
        "buffer": "auto",
        "duplicate": False,
    },
    "screen": {
        "fullscreen": False,
        "resolution": "960p",
        "max_size": 960,
        "crop": "",
        "dpi": "",
        "window_width": "",
        "window_height": "",
    },
    "controls": {
        "keyboard": "uhid",
        "mouse": "uhid",
        "uhid": True,
        "otg": False,
        "gamepad": "auto",
        "keep_active": False,
        "mod_key": "auto",
    },
    "connection": {
        "mode": "auto",
        "prefer_wifi": False,
        "wifi_port": 5555,
    },
    "hud": {
        "enabled": True,
        "mode": "compact",
        "position": "top_left",
        "opacity": 0.94,
        "metrics": ["fps", "bitrate", "connection", "profile"],
    },
    "advanced": {
        "extra_args": [],
    },
}


def _as_bool(value, fallback=False):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ("1", "true", "yes", "si", "sí", "on", "activado"):
            return True
        if normalized in ("0", "false", "no", "off", "desactivado"):
            return False
    if value is None:
        return fallback
    return bool(value)


def _as_int(value, fallback=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _as_float(value, fallback=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _as_list(value):
    if isinstance(value, list):
        return copy.deepcopy(value)
    if value in (None, ""):
        return []
    return [str(value)]


def _find_extra_arg(extra_args, option_name, default=""):
    prefix = f"{option_name}="
    for arg in extra_args or []:
        value = str(arg or "").strip()
        if value == option_name:
            return True
        if value.startswith(prefix):
            return value.split("=", 1)[1]
    return default


def _sync_flat_fields(profile):
    video = profile.get("video") or {}
    audio = profile.get("audio") or {}
    screen = profile.get("screen") or {}
    advanced = profile.get("advanced") or {}

    profile["fps"] = _as_int(video.get("fps"), _as_int(profile.get("fps"), 45))
    profile["bitrate"] = str(video.get("bitrate") or profile.get("bitrate") or "2M")
    profile["max_size"] = _as_int(screen.get("max_size", video.get("max_size")), _as_int(profile.get("max_size"), 960))
    profile["resolution"] = str(screen.get("resolution") or video.get("resolution") or profile.get("resolution") or f"{profile['max_size']}p")
    profile["audio_enabled"] = _as_bool(audio.get("enabled"), _as_bool(profile.get("audio_enabled"), True))
    profile["video_enabled"] = _as_bool(video.get("enabled"), _as_bool(profile.get("video_enabled"), True))
    profile["audio_bit_rate"] = str(audio.get("bitrate") or profile.get("audio_bit_rate") or "96K")
    profile["extra_args"] = _as_list(advanced.get("extra_args", profile.get("extra_args", [])))

    video_buffer = str(video.get("buffer") or "").strip().lower()
    audio_buffer = str(audio.get("buffer") or "").strip().lower()
    profile["low_latency"] = _as_bool(
        video.get("low_latency", profile.get("low_latency")),
        video_buffer in ("0", "0ms") or audio_buffer in ("50", "50ms", "50 ms"),
    )

    video["enabled"] = profile["video_enabled"]
    video["fps"] = profile["fps"]
    video["bitrate"] = profile["bitrate"]
    video["max_size"] = profile["max_size"]
    video["resolution"] = profile["resolution"]
    video["low_latency"] = profile["low_latency"]
    audio["enabled"] = profile["audio_enabled"]
    audio["bitrate"] = profile["audio_bit_rate"]
    screen["max_size"] = profile["max_size"]
    screen["resolution"] = profile["resolution"]
    profile["video"] = video
    profile["audio"] = audio
    profile["screen"] = screen

    return profile


def migrate_profile_to_v2(profile_id, profile):
    source = copy.deepcopy(profile or {})
    profile_id = str(profile_id or source.get("id") or source.get("name") or "Perfil Personalizado")
    name = str(source.get("name") or source.get("display_name") or profile_id)
    extra_args = _as_list(source.get("extra_args", []))

    if source.get("schema_version") == PROFILE_SCHEMA_VERSION:
        migrated = copy.deepcopy(source)
    else:
        fps = _as_int(source.get("fps", source.get("max_fps")), 45)
        bitrate = str(source.get("bitrate") or source.get("video_bit_rate") or "2M")
        max_size = _as_int(source.get("max_size"), 960)
        resolution = str(source.get("resolution") or (f"{max_size}p" if max_size else "Auto"))
        audio_enabled = _as_bool(source.get("audio_enabled"), True)
        video_enabled = _as_bool(source.get("video_enabled"), True)
        low_latency = _as_bool(source.get("low_latency"), False)

        migrated = {
            **source,
            "schema_version": PROFILE_SCHEMA_VERSION,
            "id": source.get("id") or profile_id,
            "name": name,
            "display_name": source.get("display_name") or name,
            "description": str(source.get("description") or ""),
            "icon": source.get("icon") or DEFAULT_ICON,
            "color": source.get("color") or DEFAULT_COLOR,
            "favorite": _as_bool(source.get("favorite"), False),
            "video": {
                "enabled": video_enabled,
                "fps": fps,
                "bitrate": bitrate,
                "codec": source.get("video_codec") or _find_extra_arg(extra_args, "--video-codec", "auto"),
                "encoder": source.get("video_encoder") or _find_extra_arg(extra_args, "--video-encoder", "auto"),
                "max_size": max_size,
                "resolution": resolution,
                "buffer": "0" if low_latency and video_enabled else str(source.get("video_buffer") or _find_extra_arg(extra_args, "--video-buffer", "auto")),
                "low_latency": low_latency,
            },
            "audio": {
                "enabled": audio_enabled,
                "bitrate": str(source.get("audio_bit_rate") or source.get("audio_bitrate") or "96K"),
                "codec": source.get("audio_codec") or _find_extra_arg(extra_args, "--audio-codec", "auto"),
                "buffer": "50" if low_latency and audio_enabled else str(source.get("audio_buffer") or _find_extra_arg(extra_args, "--audio-buffer", "auto")),
                "duplicate": _as_bool(source.get("audio_duplicate"), bool(_find_extra_arg(extra_args, "--audio-dup", False))),
            },
            "screen": {
                "fullscreen": _as_bool(source.get("fullscreen"), bool(_find_extra_arg(extra_args, "--fullscreen", False))),
                "resolution": resolution,
                "max_size": max_size,
                "crop": source.get("crop") or _find_extra_arg(extra_args, "--crop", ""),
                "dpi": source.get("dpi") or _find_extra_arg(extra_args, "--display-dpi", ""),
                "window_width": source.get("window_width") or _find_extra_arg(extra_args, "--window-width", ""),
                "window_height": source.get("window_height") or _find_extra_arg(extra_args, "--window-height", ""),
            },
            "controls": {
                "keyboard": source.get("keyboard") or _find_extra_arg(extra_args, "--keyboard", "uhid"),
                "mouse": source.get("mouse") or _find_extra_arg(extra_args, "--mouse", "uhid"),
                "uhid": True,
                "otg": _as_bool(source.get("otg"), False),
                "gamepad": source.get("gamepad") or "auto",
                "keep_active": _as_bool(source.get("keep_active"), False),
                "mod_key": source.get("mod_key") or _find_extra_arg(extra_args, "--shortcut-mod", "auto"),
            },
            "connection": {
                "mode": source.get("connection_mode") or "auto",
                "prefer_wifi": _as_bool(source.get("prefer_wifi"), False),
                "wifi_port": _as_int(source.get("wifi_port"), 5555),
            },
            "hud": {
                "enabled": _as_bool(source.get("hud_enabled"), True),
                "mode": source.get("hud_mode") or "compact",
                "position": source.get("hud_position") or "top_left",
                "opacity": _as_float(source.get("hud_opacity"), 0.94),
                "metrics": _as_list(source.get("hud_metrics") or ["fps", "bitrate", "connection", "profile"]),
            },
            "advanced": {
                "extra_args": extra_args,
            },
        }

    migrated.setdefault("schema_version", PROFILE_SCHEMA_VERSION)
    migrated.setdefault("id", profile_id)
    migrated.setdefault("name", name)
    migrated.setdefault("display_name", migrated.get("name", name))
    migrated.setdefault("description", "")
    migrated.setdefault("icon", DEFAULT_ICON)
    migrated.setdefault("color", DEFAULT_COLOR)
    migrated.setdefault("favorite", False)
    migrated.setdefault("compatibility", ["Legacy", "Modern"])
    for section in ("video", "audio", "screen", "controls", "connection", "hud", "advanced"):
        if not isinstance(migrated.get(section), dict):
            migrated[section] = {}
        defaults = copy.deepcopy(SECTION_DEFAULTS.get(section, {}))
        defaults.update(migrated[section])
        migrated[section] = defaults

    migrated["advanced"]["extra_args"] = _as_list(migrated.get("advanced", {}).get("extra_args", migrated.get("extra_args", [])))
    migrated["hud"]["metrics"] = _as_list(migrated.get("hud", {}).get("metrics", SECTION_DEFAULTS["hud"]["metrics"]))
    source_screen = source.get("screen") if isinstance(source.get("screen"), dict) else {}
    if "max_size" not in source_screen:
        migrated["screen"]["max_size"] = migrated["video"].get("max_size", migrated.get("max_size", 960))
    if "resolution" not in source_screen:
        migrated["screen"]["resolution"] = migrated["video"].get("resolution", migrated.get("resolution", "960p"))

    return _sync_flat_fields(migrated)


def migrate_profiles_to_v2(profiles):
    migrated = {}
    changed = False

    for profile_id, profile in (profiles or {}).items():
        item = migrate_profile_to_v2(profile_id, profile)
        migrated[profile_id] = item
        if item != profile:
            changed = True

    return migrated, changed


def validate_profile_v2(profile):
    errors = []
    warnings = []
    data = migrate_profile_to_v2(profile.get("id") or profile.get("name"), profile)

    if not str(data.get("name") or "").strip():
        errors.append("El perfil necesita nombre.")

    fps = _as_int(data.get("fps"), -1)
    if data.get("video_enabled") and not (0 <= fps <= 240):
        errors.append("FPS debe estar entre 0 y 240 cuando el video está activado.")

    if not data.get("video_enabled") and fps != 0:
        warnings.append("Sin video, FPS se ignora.")

    if data.get("schema_version") != PROFILE_SCHEMA_VERSION:
        warnings.append("El perfil se migrará al esquema v2.")

    compatibility = data.get("compatibility")
    if not isinstance(compatibility, list) or not compatibility:
        errors.append("Compatibilidad debe incluir Legacy, Modern o ambos.")

    return errors, warnings, data
