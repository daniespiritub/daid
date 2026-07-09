import copy
import json
import os

from .logging_service import ensure_dir, get_danivex_root


DEFAULT_PERSONALIZATION = {
    "schema_version": 4,
    "advanced_mode": False,
    "ui": {
        "theme": "dark",
        "accent": "#E11D48",
        "scale": "normal",
        "animations": True,
        "visible_sections": [
            "Inicio",
            "Conexión",
            "Pantalla",
            "Video y Audio",
            "Controles",
            "Perfiles",
            "Optimización",
            "Configuración",
            "Acerca de",
        ],
    },
    "hud": {
        "enabled": True,
        "mode": "compact",
        "position": "top_left",
        "size": "normal",
        "opacity": 0.94,
        "accent": "#E11D48",
        "metrics": [
            "profile",
            "fps",
            "bitrate",
            "connection",
            "battery",
            "temperature",
            "model",
            "android",
            "session",
        ],
    },
    "discord_rpc": {
        "enabled": False,
    },
    "shortcuts": {
        "release_mouse": "lalt",
        "toggle_hud": "F8",
        "fullscreen": "Ctrl+F",
        "screenshot": "F9",
        "stop_session": "Ctrl+Alt+S",
        "restart_adb": "Ctrl+Alt+R",
        "open_diagnostics": "Ctrl+Alt+D",
        "quick_profile": "Ctrl+Alt+P",
    },
}


def deep_merge(defaults, data):
    result = copy.deepcopy(defaults)
    if not isinstance(data, dict):
        return result

    for key, value in data.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)

    return result


class PersonalizationStore:
    def __init__(self, edition, file_path=None):
        safe_edition = (edition or "App").strip() or "App"
        self.edition = safe_edition
        self.root_path = ensure_dir(os.path.join(get_danivex_root(), "personalization", safe_edition))
        self.file_path = file_path or os.path.join(self.root_path, "personalization.json")

    def defaults(self):
        return copy.deepcopy(DEFAULT_PERSONALIZATION)

    def load(self):
        if not os.path.exists(self.file_path):
            data = self.defaults()
            self.save(data)
            return data

        try:
            with open(self.file_path, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError):
            raw = {}

        data = deep_merge(DEFAULT_PERSONALIZATION, raw)
        try:
            raw_version = int(raw.get("schema_version", 1))
        except (TypeError, ValueError):
            raw_version = 1

        sections = data.setdefault("ui", {}).setdefault("visible_sections", [])
        for index, section in enumerate(list(sections)):
            aliases = {
                "Herramientas": "Configuración",
                "ConexiÃ³n": "Conexión",
                "OptimizaciÃ³n": "Optimización",
                "ConfiguraciÃ³n": "Configuración",
            }
            if section in aliases:
                sections[index] = aliases[section]
        deduped_sections = []
        for section in sections:
            if section not in deduped_sections:
                deduped_sections.append(section)
        data["ui"]["visible_sections"] = deduped_sections
        sections = data["ui"]["visible_sections"]

        if raw_version < 2:
            if "Apariencia" not in sections:
                if "Configuración" in sections:
                    sections.insert(sections.index("Configuración"), "Apariencia")
                else:
                    sections.append("Apariencia")
            data["schema_version"] = DEFAULT_PERSONALIZATION["schema_version"]

        if raw_version < 3:
            if "Configuración" not in sections:
                sections.append("Configuración")
            data["schema_version"] = DEFAULT_PERSONALIZATION["schema_version"]

        if raw_version < 4:
            ui = data.setdefault("ui", {})
            hud = data.setdefault("hud", {})
            if str(ui.get("theme", "auto")).strip().lower() == "auto":
                ui["theme"] = "dark"
            if str(ui.get("accent", "")).strip().upper() == "#0A84FF":
                ui["accent"] = "#E11D48"
            if str(hud.get("accent", "")).strip().upper() == "#0A84FF":
                hud["accent"] = "#E11D48"
            data["schema_version"] = DEFAULT_PERSONALIZATION["schema_version"]

        if data != raw:
            self.save(data)
        return data

    def save(self, data):
        ensure_dir(self.root_path)
        normalized = deep_merge(DEFAULT_PERSONALIZATION, data)
        with open(self.file_path, "w", encoding="utf-8") as handle:
            json.dump(normalized, handle, indent=2, ensure_ascii=False)
        return normalized

    def update(self, **changes):
        data = self.load()
        data.update(changes)
        return self.save(data)

    def set_advanced_mode(self, enabled):
        data = self.load()
        data["advanced_mode"] = bool(enabled)
        return self.save(data)

    def get_advanced_mode(self):
        return bool(self.load().get("advanced_mode", False))
