import json
import os
import re

from .logging_service import ensure_dir, get_danivex_root
from .personalization_store import DEFAULT_PERSONALIZATION


VALID_KEY_PATTERN = re.compile(
    r"^(Ctrl|Alt|Shift|Win|F[1-9]|F1[0-2]|[A-Z0-9]|Space|Tab|Esc|Enter|Backspace)"
    r"(\+(Ctrl|Alt|Shift|Win|F[1-9]|F1[0-2]|[A-Z0-9]|Space|Tab|Esc|Enter|Backspace))*$"
)

MODIFIER_ONLY_SHORTCUTS = {"Ctrl", "Alt", "Shift", "Win"}

RESERVED_SHORTCUTS = {
    "Alt+F4",
    "Ctrl+Alt+Del",
    "Win+L",
    "Ctrl+Shift+Esc",
}

MOD_KEY_ALIASES = {
    "ALT": "lalt",
    "LALT": "lalt",
    "ALT_L": "lalt",
    "LEFTALT": "lalt",
    "ALTIZQUIERDO": "lalt",
    "ALT IZQUIERDO": "lalt",
    "RALT": "ralt",
    "ALT_R": "ralt",
    "RIGHTALT": "ralt",
    "ALTGR": "ralt",
    "ALTDERECHO": "ralt",
    "ALT DERECHO": "ralt",
    "LCTRL": "lctrl",
    "CONTROL_L": "lctrl",
    "CTRLIZQUIERDO": "lctrl",
    "CTRL IZQUIERDO": "lctrl",
    "CONTROLIZQUIERDO": "lctrl",
    "CONTROL IZQUIERDO": "lctrl",
    "RCTRL": "rctrl",
    "CONTROL_R": "rctrl",
    "CTRLDERECHO": "rctrl",
    "CTRL DERECHO": "rctrl",
    "CONTROLDERECHO": "rctrl",
    "CONTROL DERECHO": "rctrl",
    "LSHIFT": "lshift",
    "SHIFT_L": "lshift",
    "SHIFTIZQUIERDO": "lshift",
    "SHIFT IZQUIERDO": "lshift",
    "RSHIFT": "rshift",
    "SHIFT_R": "rshift",
    "SHIFTDERECHO": "rshift",
    "SHIFT DERECHO": "rshift",
    "AUTO": "auto",
    "DEFAULT": "auto",
    "LALT,LSUPER": "lalt,lsuper",
    "ALT+WIN": "lalt,lsuper",
}

VALID_MOD_KEYS = {
    "auto",
    "lalt",
    "ralt",
    "lctrl",
    "rctrl",
    "lshift",
    "rshift",
    "lalt,lsuper",
}


def normalize_shortcut(value):
    parts = [part.strip() for part in str(value or "").replace(" ", "").split("+") if part.strip()]
    normalized = []
    aliases = {
        "CONTROL": "Ctrl",
        "CTRL": "Ctrl",
        "ALT": "Alt",
        "SHIFT": "Shift",
        "WINDOWS": "Win",
        "WIN": "Win",
        "ESCAPE": "Esc",
        "ESC": "Esc",
        "RETURN": "Enter",
        "ENTER": "Enter",
        "SPACE": "Space",
        "TAB": "Tab",
    }

    for part in parts:
        upper = part.upper()
        if upper in aliases:
            normalized.append(aliases[upper])
        elif re.match(r"^F([1-9]|1[0-2])$", upper):
            normalized.append(upper)
        elif len(upper) == 1 and upper.isalnum():
            normalized.append(upper)
        else:
            normalized.append(part)

    return "+".join(normalized)


def normalize_mod_key(value):
    text = str(value or "").strip()
    token = text.replace("-", "").replace("_", " ").strip().upper()
    compact = token.replace(" ", "")
    if token in MOD_KEY_ALIASES:
        return MOD_KEY_ALIASES[token]
    if compact in MOD_KEY_ALIASES:
        return MOD_KEY_ALIASES[compact]

    lower = text.lower()
    return lower if lower in VALID_MOD_KEYS else text


def validate_shortcut(value):
    shortcut = normalize_shortcut(value)
    if not shortcut:
        return False, "El atajo esta vacio.", shortcut
    if shortcut in RESERVED_SHORTCUTS:
        return False, "El atajo esta reservado por Windows.", shortcut
    if shortcut in MODIFIER_ONLY_SHORTCUTS:
        return False, "Usa una tecla final o una funcion, no solo un modificador.", shortcut
    if not VALID_KEY_PATTERN.match(shortcut):
        return False, "Formato de atajo no valido.", shortcut
    return True, "", shortcut


def validate_mod_key(value):
    mod_key = normalize_mod_key(value)
    if mod_key not in VALID_MOD_KEYS:
        return False, "Tecla MOD no valida.", mod_key
    return True, "", mod_key


def validate_shortcut_for_action(action, value):
    if action == "release_mouse":
        return validate_mod_key(value)
    return validate_shortcut(value)


class ShortcutStore:
    def __init__(self, edition, file_path=None):
        safe_edition = (edition or "App").strip() or "App"
        self.edition = safe_edition
        self.root_path = ensure_dir(os.path.join(get_danivex_root(), "shortcuts", safe_edition))
        self.file_path = file_path or os.path.join(self.root_path, "shortcuts.json")

    def defaults(self):
        return dict(DEFAULT_PERSONALIZATION["shortcuts"])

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

        data = self.defaults()
        if isinstance(raw, dict):
            data.update(raw)
        return self.save(data)

    def save(self, shortcuts):
        validated = {}
        for action, value in (shortcuts or {}).items():
            ok, _, shortcut = validate_shortcut_for_action(action, value)
            if ok:
                validated[action] = shortcut

        ensure_dir(self.root_path)
        with open(self.file_path, "w", encoding="utf-8") as handle:
            json.dump(validated, handle, indent=2, ensure_ascii=False)
        return validated
