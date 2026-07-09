import copy
import json
import os

from .logging_service import get_profiles_path
from .profile_schema import migrate_profile_to_v2, migrate_profiles_to_v2


DEFAULT_PROFILES = {
    "Jugar Rápido": {
        "name": "Jugar Rápido",
        "description": "Inicio rápido, estable y ligero para jugar con baja carga.",
        "fps": 30,
        "bitrate": "1M",
        "max_size": 720,
        "resolution": "720p",
        "audio_enabled": True,
        "video_enabled": True,
        "low_latency": True,
        "audio_bit_rate": "64K",
        "extra_args": [],
        "compatibility": ["Legacy", "Modern"],
    },
    "Jugar Competitivo": {
        "name": "Jugar Competitivo",
        "description": "Perfil de baja latencia para juegos con respuesta más rápida.",
        "fps": 60,
        "bitrate": "3M",
        "max_size": 960,
        "resolution": "960p",
        "audio_enabled": True,
        "video_enabled": True,
        "low_latency": True,
        "audio_bit_rate": "96K",
        "extra_args": [],
        "compatibility": ["Legacy", "Modern"],
    },
    "Jugar Calidad": {
        "name": "Jugar Calidad",
        "description": "Mayor detalle visual manteniendo una configuración estable.",
        "fps": 60,
        "bitrate": "4M",
        "max_size": 1280,
        "resolution": "1280p",
        "audio_enabled": True,
        "video_enabled": True,
        "low_latency": False,
        "audio_bit_rate": "128K",
        "extra_args": [],
        "compatibility": ["Legacy", "Modern"],
    },
    "Stream OBS": {
        "name": "Stream OBS",
        "description": "Perfil estable para captura en OBS y sesiones largas.",
        "fps": 60,
        "bitrate": "6M",
        "max_size": 1280,
        "resolution": "1280p",
        "audio_enabled": True,
        "video_enabled": True,
        "low_latency": False,
        "audio_bit_rate": "160K",
        "extra_args": [],
        "compatibility": ["Legacy", "Modern"],
        "legacy_overrides": {
            "bitrate": "4M",
            "audio_bit_rate": "128K",
        },
    },
    "Control sin video": {
        "name": "Control sin video",
        "description": "Controla teclado y mouse sin enviar video para consumir menos recursos.",
        "fps": 0,
        "bitrate": "0",
        "max_size": 0,
        "resolution": "sin video",
        "audio_enabled": False,
        "video_enabled": False,
        "low_latency": True,
        "audio_bit_rate": "0",
        "extra_args": [],
        "compatibility": ["Legacy", "Modern"],
    },
    "WiFi Guiado": {
        "name": "WiFi Guiado",
        "description": "Base estable para futuras conexiones guiadas por WiFi.",
        "fps": 30,
        "bitrate": "2M",
        "max_size": 960,
        "resolution": "960p",
        "audio_enabled": True,
        "video_enabled": True,
        "low_latency": True,
        "audio_bit_rate": "96K",
        "extra_args": [],
        "compatibility": ["Legacy", "Modern"],
    },
    "Perfil Personalizado": {
        "name": "Perfil Personalizado",
        "description": "Perfil editable para ajustes altos o preferencias del usuario.",
        "fps": 90,
        "bitrate": "8M",
        "max_size": 1920,
        "resolution": "1920p",
        "audio_enabled": True,
        "video_enabled": True,
        "low_latency": False,
        "audio_bit_rate": "192K",
        "extra_args": [],
        "compatibility": ["Legacy", "Modern"],
        "legacy_overrides": {
            "fps": 60,
            "max_size": 1280,
            "resolution": "1280p",
            "bitrate": "6M",
        },
    },
}


PROFILE_ALIASES = {
    "Modo Suave": "Jugar Rápido",
    "Modo Standar": "Jugar Competitivo",
    "Modo Ultra": "Jugar Calidad",
    "Modo Máximo": "Perfil Personalizado",
    "Modo Maximo": "Perfil Personalizado",
}


PROFILE_FIELD_DEFAULTS = {
    "description": "",
    "fps": 45,
    "bitrate": "2M",
    "max_size": 960,
    "resolution": "960p",
    "audio_enabled": True,
    "video_enabled": True,
    "low_latency": False,
    "audio_bit_rate": "96K",
    "extra_args": [],
    "compatibility": ["Legacy", "Modern"],
}


def normalize_profile_name(name):
    return PROFILE_ALIASES.get(name, name)


def _edition_override_key(edition):
    value = (edition or "").strip().lower()
    if value == "legacy":
        return "legacy_overrides"
    if value == "modern":
        return "modern_overrides"
    return ""


def normalize_profile_data(name, profile, edition=None):
    data = copy.deepcopy(profile or {})

    if "fps" not in data and "max_fps" in data:
        data["fps"] = data.get("max_fps")
    if "bitrate" not in data and "video_bit_rate" in data:
        data["bitrate"] = data.get("video_bit_rate")

    override_key = _edition_override_key(edition)
    if override_key and isinstance(data.get(override_key), dict):
        data.update(copy.deepcopy(data[override_key]))

    data = migrate_profile_to_v2(name, data)

    normalized = copy.deepcopy(PROFILE_FIELD_DEFAULTS)
    normalized.update(data)
    normalized["name"] = normalized.get("name") or name

    try:
        normalized["fps"] = int(normalized.get("fps") or 0)
    except (TypeError, ValueError):
        normalized["fps"] = PROFILE_FIELD_DEFAULTS["fps"]

    try:
        normalized["max_size"] = int(normalized.get("max_size") or 0)
    except (TypeError, ValueError):
        normalized["max_size"] = PROFILE_FIELD_DEFAULTS["max_size"]

    if not isinstance(normalized.get("extra_args"), list):
        normalized["extra_args"] = []

    if not isinstance(normalized.get("compatibility"), list):
        normalized["compatibility"] = ["Legacy", "Modern"]

    normalized["audio_enabled"] = bool(normalized.get("audio_enabled"))
    normalized["video_enabled"] = bool(normalized.get("video_enabled"))
    normalized["low_latency"] = bool(normalized.get("low_latency"))

    return normalized


def is_profile_compatible(profile, edition):
    compatibility = profile.get("compatibility", ["Legacy", "Modern"])
    normalized_edition = (edition or "").strip().lower()

    if not normalized_edition or normalized_edition == "app":
        return True

    return any(str(item).strip().lower() == normalized_edition for item in compatibility)


class ProfileStore:
    def __init__(self, edition, profiles_path=None):
        self.edition = edition or "App"
        self.profiles_path = profiles_path or get_profiles_path(self.edition)
        self.file_path = os.path.join(self.profiles_path, "profiles.json")

    def _read_profiles_file(self):
        try:
            with open(self.file_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return None

        if isinstance(data, dict) and isinstance(data.get("profiles"), dict):
            return data["profiles"]
        if isinstance(data, dict):
            return data
        return None

    def load(self):
        if not os.path.exists(self.file_path):
            self.save(DEFAULT_PROFILES)
            data, _ = migrate_profiles_to_v2(DEFAULT_PROFILES)
            return data

        data = self._read_profiles_file()
        if isinstance(data, dict):
            merged = copy.deepcopy(DEFAULT_PROFILES)
            merged.update(data)
            migrated, migrated_changed = migrate_profiles_to_v2(merged)

            if migrated_changed or any(name not in data for name in DEFAULT_PROFILES):
                self.save(migrated)

            return migrated

        migrated, _ = migrate_profiles_to_v2(DEFAULT_PROFILES)
        return migrated

    def save(self, profiles):
        migrated, _ = migrate_profiles_to_v2(profiles)
        os.makedirs(self.profiles_path, exist_ok=True)
        with open(self.file_path, "w", encoding="utf-8") as handle:
            json.dump(migrated, handle, indent=2, ensure_ascii=False)

    def profile_names(self):
        return list(self.load().keys())

    def resolve_profile_name(self, name):
        normalized = normalize_profile_name(name)
        profiles = self.load()
        if normalized in profiles:
            return normalized
        if name in profiles:
            return name
        return "Jugar Competitivo"

    def get_profile(self, name):
        profiles = self.load()
        resolved = self.resolve_profile_name(name)
        profile = profiles.get(resolved) or profiles["Jugar Competitivo"]
        normalized = normalize_profile_data(resolved, profile, self.edition)

        if not is_profile_compatible(normalized, self.edition):
            normalized = normalize_profile_data(
                "Jugar Competitivo",
                profiles["Jugar Competitivo"],
                self.edition,
            )

        return normalized

    def get_profile_for_edit(self, name):
        profiles = self.load()
        resolved = self.resolve_profile_name(name)
        profile = profiles.get(resolved) or profiles["Jugar Competitivo"]
        return normalize_profile_data(resolved, profile, None)

    def save_profile(self, selected_name, profile):
        profiles = self.load()
        resolved = self.resolve_profile_name(selected_name)
        target_name = (profile.get("name") or resolved).strip() or resolved
        data = normalize_profile_data(target_name, profile, None)
        data["name"] = target_name
        profiles[target_name] = data
        self.save(profiles)
        return target_name

    def restore_defaults(self):
        profiles = copy.deepcopy(DEFAULT_PROFILES)
        self.save(profiles)
        return self.file_path

    def list_profiles(self):
        return [
            normalize_profile_data(name, profile, self.edition)
            for name, profile in self.load().items()
        ]

    def ensure_defaults(self):
        profiles = self.load()
        self.save(profiles)
        return self.file_path
