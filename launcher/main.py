import os
import sys
import subprocess
import threading
import time
import platform
import shlex
import psutil
import re
import statistics
import ctypes
import atexit
import json
import shutil
import copy
import webbrowser
from tkinter import BooleanVar, StringVar, filedialog, messagebox
import customtkinter as ctk
from PIL import Image

# =========================================================
# RUTAS COMPATIBLES CON PYTHON, PYINSTALLER Y MODO EXTERNO
# =========================================================

IS_FROZEN = getattr(sys, "frozen", False)

if IS_FROZEN:
    BUNDLE_DIR = sys._MEIPASS
    EXE_DIR = os.path.dirname(sys.executable)
    PROJECT_DIR = os.path.dirname(EXE_DIR)
else:
    BUNDLE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    EXE_DIR = BUNDLE_DIR
    PROJECT_DIR = BUNDLE_DIR

def first_existing_path(*paths):
    for path in paths:
        if path and os.path.exists(path):
            return path
    return paths[0] if paths else ""

def find_resource_folder(folder_name):
    candidates = [
        os.path.join(EXE_DIR, "resources", folder_name),
        os.path.join(PROJECT_DIR, "resources", folder_name),
        os.path.join(BUNDLE_DIR, "resources", folder_name),
    ]
    return first_existing_path(*candidates)

ASSETS_PATH = first_existing_path(
    os.path.join(EXE_DIR, "assets"),
    os.path.join(PROJECT_DIR, "assets"),
    os.path.join(BUNDLE_DIR, "assets"),
)

RESOURCES_PATH = first_existing_path(
    os.path.join(EXE_DIR, "resources"),
    os.path.join(PROJECT_DIR, "resources"),
    os.path.join(BUNDLE_DIR, "resources"),
)

ADB_PATH = find_resource_folder("platform-tools")
SCRCPY_PATH = find_resource_folder("scrcpy")
TOOLS_PATH = find_resource_folder("tools")
DATA_PATH = first_existing_path(
    os.path.join(EXE_DIR, "data"),
    os.path.join(PROJECT_DIR, "data"),
    os.path.join(BUNDLE_DIR, "data"),
)

ICON_PATH = os.path.join(ASSETS_PATH, "icono.ico")
SOCIAL_ASSETS_PATH = os.path.join(ASSETS_PATH, "social")

ADB_EXE = first_existing_path(
    os.path.join(ADB_PATH, "adb.exe"),
    os.path.join(SCRCPY_PATH, "adb.exe"),
)

SCRCPY_EXE = os.path.join(SCRCPY_PATH, "scrcpy.exe")

if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from core.adb_service import AdbService
from core.discord_rpc_service import DiscordRpcService
from core.hud_config_store import HudConfigStore
from core.logging_service import RotatingLogManager, get_logs_path
from core.personalization_store import PersonalizationStore
from core.profile_store import ProfileStore
from core.shortcut_store import ShortcutStore, normalize_mod_key, validate_shortcut_for_action
from core.scrcpy_service import (
    KNOWN_SCRCPY_25_OPTIONS,
    ScrcpyService,
    option_name,
    stop_process_tree as core_stop_process_tree,
)

# =========================================================
# DANIVEX
# scrcpy window customized
# =========================================================
# =========================================================
# DANIVEX - RC3
# Reorganizacion UX por acciones y HUD DaniVex profesional
# =========================================================

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

VISUAL_THEMES = {
    "legacy": {
        "name": "DaniVex Lite",
        "accent_name": "Rojo DaniVex",
        "bg": "#000000",
        "root": "#000000",
        "panel": "#000000",
        "card": "#000000",
        "card_hover": "#1A1A1A",
        "sidebar": "#000000",
        "sidebar_button": "#111521",
        "header": "#000000",
        "toast": "#000000",
        "border": "#1C1C1C",
        "shadow": "#000000",
        "primary": "#E11D48",
        "primary_dark": "#B80F35",
        "blue": "#0A84FF",
        "blue_dark": "#006AD6",
        "green": "#22C55E",
        "red": "#F43F5E",
        "yellow": "#F59E0B",
        "text": "#FFFFFF",
        "subtext": "#D8DCE7",
        "muted": "#9AA3B5",
        "on_dark": "#F8FAFC",
        "on_dark_subtext": "#B4BCD0",
        "button_text": "#FFFFFF",
        "panel_radius": 0,
        "card_radius": 0,
        "row_radius": 0,
        "button_radius": 10,
        "sidebar_radius": 0,
        "header_radius": 0,
        "root_pad": 8,
        "gap": 8,
        "border_width": 1,
        "shadow_cards": False,
        "sidebar_width": 208,
        "button_height": 42,
    },
    "modern": {
        "name": "DaniVex Pro",
        "accent_name": "Rojo DaniVex",
        "bg": "#000000",
        "root": "#000000",
        "panel": "#000000",
        "card": "#000000",
        "card_hover": "#1A1A1A",
        "sidebar": "#000000",
        "sidebar_button": "#111521",
        "header": "#000000",
        "toast": "#000000",
        "border": "#1C1C1C",
        "shadow": "#000000",
        "primary": "#E11D48",
        "primary_dark": "#B80F35",
        "blue": "#0A84FF",
        "blue_dark": "#006AD6",
        "green": "#22C55E",
        "red": "#F43F5E",
        "yellow": "#F59E0B",
        "text": "#FFFFFF",
        "subtext": "#DDE2EC",
        "muted": "#9AA3B5",
        "on_dark": "#FFFFFF",
        "on_dark_subtext": "#B8C0D4",
        "button_text": "#FFFFFF",
        "panel_radius": 0,
        "card_radius": 0,
        "row_radius": 0,
        "button_radius": 12,
        "sidebar_radius": 0,
        "header_radius": 0,
        "root_pad": 10,
        "gap": 10,
        "border_width": 1,
        "shadow_cards": False,
        "sidebar_width": 210,
        "button_height": 44,
    },
}

def detect_visual_theme():
    requested = os.environ.get("DANIVEX_THEME", "").strip().lower()
    for arg in sys.argv[1:]:
        value = arg.strip().lower()
        if value in ("--legacy", "--theme=legacy", "legacy"):
            requested = "legacy"
        elif value in ("--modern", "--theme=modern", "modern"):
            requested = "modern"

    if requested in VISUAL_THEMES:
        return requested

    if platform.system().lower() == "windows":
        release = platform.release().lower()
        if release in ("7", "8", "8.1"):
            return "legacy"

    return "modern"

VISUAL_THEME_KEY = detect_visual_theme()
VISUAL_THEME = VISUAL_THEMES[VISUAL_THEME_KEY]
IS_MODERN_THEME = VISUAL_THEME_KEY == "modern"
APP_EDITION = "Modern" if IS_MODERN_THEME else "Legacy"

def get_local_app_data_root():
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        base = os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "DaniVex Mobilador", APP_EDITION)

APP_DATA_PATH = get_local_app_data_root()
LOGS_PATH = get_logs_path(APP_EDITION)
GENERATED_PATH = os.path.join(APP_DATA_PATH, "generated")
CONFIG_PATH = os.path.join(APP_DATA_PATH, "config.json")

for folder in (APP_DATA_PATH, LOGS_PATH, GENERATED_PATH):
    os.makedirs(folder, exist_ok=True)

LOG_MANAGER = RotatingLogManager(APP_EDITION, LOGS_PATH)
PROFILE_STORE = ProfileStore(APP_EDITION)
PROFILE_STORE.ensure_defaults()
PERSONALIZATION_STORE = PersonalizationStore(APP_EDITION)
PERSONALIZATION_CONFIG = PERSONALIZATION_STORE.load()
SHORTCUT_STORE = ShortcutStore(APP_EDITION)
SHORTCUT_CONFIG = SHORTCUT_STORE.load()
HUD_CONFIG_STORE = HudConfigStore(APP_EDITION)
HUD_CONFIG = HUD_CONFIG_STORE.load()
DISCORD_RPC = DiscordRpcService(APP_EDITION, LOG_MANAGER)
DISCORD_RPC.configure(PERSONALIZATION_CONFIG.get("discord_rpc", {}))

APP_INSTANCE_MUTEX = None

def ensure_single_instance():
    global APP_INSTANCE_MUTEX

    if platform.system().lower() != "windows":
        return

    mutex_name = f"Global\\DANIVEX_MOBILADOR_{APP_EDITION.upper()}"

    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        APP_INSTANCE_MUTEX = kernel32.CreateMutexW(None, False, mutex_name)

        if kernel32.GetLastError() == 183:
            user32.MessageBoxW(
                None,
                f"DaniVex {APP_EDITION} ya está abierto.",
                "DaniVex",
                0x40
            )
            sys.exit(0)

        def close_mutex_handle():
            try:
                if APP_INSTANCE_MUTEX:
                    kernel32.CloseHandle(APP_INSTANCE_MUTEX)
            except Exception:
                pass

        atexit.register(close_mutex_handle)

    except Exception:
        pass

ensure_single_instance()

PRIMARY = VISUAL_THEME["primary"]
PRIMARY_DARK = VISUAL_THEME["primary_dark"]
BG = VISUAL_THEME["bg"]
ROOT_BG = VISUAL_THEME["root"]
PANEL = VISUAL_THEME["panel"]
CARD = VISUAL_THEME["card"]
CARD_HOVER = VISUAL_THEME["card_hover"]
SIDEBAR_BG = VISUAL_THEME["sidebar"]
SIDEBAR_BUTTON = VISUAL_THEME["sidebar_button"]
HEADER_BG = VISUAL_THEME["header"]
TOAST_BG = VISUAL_THEME["toast"]
BORDER = VISUAL_THEME["border"]
SHADOW = VISUAL_THEME["shadow"]
TEXT = VISUAL_THEME["text"]
SUBTEXT = VISUAL_THEME["subtext"]
MUTED = VISUAL_THEME["muted"]
ON_DARK = VISUAL_THEME["on_dark"]
ON_DARK_SUBTEXT = VISUAL_THEME["on_dark_subtext"]
BUTTON_TEXT = VISUAL_THEME["button_text"]
GREEN = VISUAL_THEME["green"]
RED = VISUAL_THEME["red"]
YELLOW = VISUAL_THEME["yellow"]
BLUE = VISUAL_THEME.get("blue", "#0A84FF")

PANEL_RADIUS = VISUAL_THEME["panel_radius"]
CARD_RADIUS = VISUAL_THEME["card_radius"]
ROW_RADIUS = VISUAL_THEME["row_radius"]
BUTTON_RADIUS = VISUAL_THEME["button_radius"]
SIDEBAR_RADIUS = VISUAL_THEME["sidebar_radius"]
HEADER_RADIUS = VISUAL_THEME["header_radius"]
ROOT_PAD = VISUAL_THEME["root_pad"]
GAP = VISUAL_THEME["gap"]
BORDER_WIDTH = VISUAL_THEME["border_width"]
SHADOW_CARDS = VISUAL_THEME["shadow_cards"]
SIDEBAR_WIDTH = VISUAL_THEME["sidebar_width"]
BUTTON_HEIGHT = VISUAL_THEME["button_height"]

ALL_SIDEBAR_SECTIONS = [
    "Inicio",
    "Conexión",
    "Pantalla",
    "Video y Audio",
    "Controles",
    "Perfiles",
    "Optimización",
    "Configuración",
    "Acerca de",
]
REQUIRED_SIDEBAR_SECTIONS = {"Inicio", "Configuración"}

ACCENT_PRESETS = {
    "Rojo DaniVex": "#E11D48",
    "Azul eléctrico": "#0A84FF",
    "Blanco técnico": "#F8FAFC",
    "Verde": "#22C55E",
    "Morado": "#8B5CF6",
    "Rojo": "#EF4444",
    "Naranja": "#F59E0B",
}
THEME_VALUE_BY_LABEL = {"Claro": "light", "Oscuro": "dark", "Automatico": "auto"}
THEME_LABEL_BY_VALUE = {"light": "Claro", "dark": "Oscuro", "auto": "Automatico", "system": "Automatico"}
HUD_POSITION_VALUE_BY_LABEL = {
    "Superior izquierda": "top_left",
    "Superior derecha": "top_right",
    "Inferior izquierda": "bottom_left",
    "Inferior derecha": "bottom_right",
}
HUD_POSITION_LABEL_BY_VALUE = {value: label for label, value in HUD_POSITION_VALUE_BY_LABEL.items()}
HUD_SIZE_VALUE_BY_LABEL = {"Compacto": "small", "Normal": "normal", "Grande": "large"}
HUD_SIZE_LABEL_BY_VALUE = {"small": "Compacto", "normal": "Normal", "large": "Grande"}
HUD_METRIC_LABELS = [
    ("fps", "FPS"),
    ("bitrate", "Bitrate"),
    ("connection", "Conexion"),
    ("profile", "Perfil"),
    ("battery", "Bateria"),
    ("temperature", "Temperatura"),
    ("model", "Modelo"),
    ("android", "Android"),
    ("session", "Tiempo"),
]

def normalize_hex_color(value, fallback="#E11D48"):
    text = str(value or "").strip()
    if text in ACCENT_PRESETS:
        text = ACCENT_PRESETS[text]
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", text):
        return text.upper()
    return fallback

def accent_label_from_hex(value):
    color = normalize_hex_color(value)
    for label, preset in ACCENT_PRESETS.items():
        if normalize_hex_color(preset) == color:
            return label
    return "Personalizado"

def mix_hex_color(color, target, amount):
    base = normalize_hex_color(color).lstrip("#")
    target = normalize_hex_color(target, "#FFFFFF").lstrip("#")
    amount = max(0.0, min(1.0, float(amount)))
    values = []
    for index in range(0, 6, 2):
        start = int(base[index:index + 2], 16)
        end = int(target[index:index + 2], 16)
        values.append(round(start + (end - start) * amount))
    return "#" + "".join(f"{value:02X}" for value in values)

def hex_rgb(color, fallback="#E11D48"):
    text = normalize_hex_color(color, fallback).lstrip("#")
    return tuple(int(text[index:index + 2], 16) for index in range(0, 6, 2))

def relative_luminance(color):
    channels = []
    for value in hex_rgb(color):
        channel = value / 255
        if channel <= 0.03928:
            channels.append(channel / 12.92)
        else:
            channels.append(((channel + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

def contrast_ratio(color_a, color_b):
    lum_a = relative_luminance(color_a)
    lum_b = relative_luminance(color_b)
    lighter = max(lum_a, lum_b)
    darker = min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)

def readable_text_color(background, preferred=None):
    if preferred and contrast_ratio(background, preferred) >= 4.5:
        return preferred
    white_ratio = contrast_ratio(background, "#FFFFFF")
    black_ratio = contrast_ratio(background, "#111827")
    return "#FFFFFF" if white_ratio >= black_ratio else "#111827"

def readable_accent_on_surface(color, surface=None):
    surface = surface or CARD
    color = normalize_hex_color(color, PRIMARY)
    surface = normalize_hex_color(surface, CARD)
    if contrast_ratio(color, surface) >= 4.5:
        return color

    target = "#000000" if relative_luminance(surface) > 0.5 else "#FFFFFF"
    for amount in (0.16, 0.24, 0.32, 0.42, 0.52, 0.64, 0.76, 0.88):
        candidate = mix_hex_color(color, target, amount)
        if contrast_ratio(candidate, surface) >= 4.5:
            return candidate

    return readable_text_color(surface, TEXT)

def normalize_theme_preference(value):
    text = str(value or "auto").strip().lower()
    if text in ("light", "claro"):
        return "light"
    if text in ("dark", "oscuro"):
        return "dark"
    return "auto"

def windows_prefers_dark():
    if platform.system().lower() != "windows":
        return False
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return int(value) == 0
    except Exception:
        return False

def resolve_theme_mode(value):
    preference = normalize_theme_preference(value)
    if preference == "auto":
        return "dark" if windows_prefers_dark() else "light"
    return preference

def normalize_scale(value):
    text = str(value or "normal").strip().lower()
    if text in ("compact", "compacta"):
        return "compact"
    if text in ("large", "grande"):
        return "large"
    return "normal"

def normalize_sidebar_sections(values):
    if not isinstance(values, list) or not values:
        values = list(ALL_SIDEBAR_SECTIONS)

    aliases = {"Herramientas": "Configuración"}
    selected = set(aliases.get(str(item), str(item)) for item in values)
    selected.update(REQUIRED_SIDEBAR_SECTIONS)
    return [item for item in ALL_SIDEBAR_SECTIONS if item in selected or item in REQUIRED_SIDEBAR_SECTIONS]

def build_personalized_theme(config):
    ui = (config or {}).get("ui", {}) if isinstance(config, dict) else {}
    resolved_mode = resolve_theme_mode(ui.get("theme", "auto"))
    accent = normalize_hex_color(ui.get("accent", VISUAL_THEME["primary"]))

    palette = copy.deepcopy(VISUAL_THEMES[VISUAL_THEME_KEY])
    palette["name"] = f"{VISUAL_THEMES[VISUAL_THEME_KEY]['name']} - {'Oscuro' if resolved_mode == 'dark' else 'Claro'}"

    if resolved_mode == "light":
        palette.update({
            "bg": "#EDF1F7",
            "root": "#F6F8FB",
            "panel": "#FFFFFF",
            "card": "#FFFFFF",
            "card_hover": "#F0F4FA",
            "sidebar": "#050609",
            "sidebar_button": "#141824",
            "header": "#FFFFFF",
            "toast": "#FFFFFF",
            "border": "#DDE3EE",
            "shadow": "#D7DDEA",
            "text": "#0B1020",
            "subtext": "#3F4656",
            "muted": "#667085",
            "on_dark": "#FFFFFF",
            "on_dark_subtext": "#B8C0D4",
            "button_text": "#FFFFFF",
        })
    elif resolved_mode == "dark":
        palette.update({
            "bg": "#000000",
            "root": "#000000",
            "panel": "#000000",
            "card": "#000000",
            "card_hover": "#1A1A1A",
            "sidebar": "#000000",
            "sidebar_button": "#111521",
            "header": "#000000",
            "toast": "#000000",
            "border": "#1C1C1C",
            "shadow": "#000000",
            "text": "#FFFFFF",
            "subtext": "#DDE2EC",
            "muted": "#9AA3B5",
            "on_dark": "#FFFFFF",
            "on_dark_subtext": "#B8C0D4",
            "button_text": "#FFFFFF",
        })

    palette["accent_name"] = accent_label_from_hex(accent)
    palette["primary"] = accent
    palette["primary_dark"] = mix_hex_color(accent, "#FFFFFF" if resolved_mode == "dark" else "#000000", 0.18 if resolved_mode == "dark" else 0.14)
    palette["button_text"] = readable_text_color(accent)

    return palette, resolved_mode

def apply_visual_preferences(config=None, hud_config=None):
    global VISUAL_THEME, PRIMARY, PRIMARY_DARK, BG, ROOT_BG, PANEL, CARD, CARD_HOVER
    global SIDEBAR_BG, SIDEBAR_BUTTON, HEADER_BG, TOAST_BG, BORDER, SHADOW
    global TEXT, SUBTEXT, MUTED, ON_DARK, ON_DARK_SUBTEXT, BUTTON_TEXT, GREEN, RED, YELLOW, BLUE
    global PANEL_RADIUS, CARD_RADIUS, ROW_RADIUS, BUTTON_RADIUS, SIDEBAR_RADIUS, HEADER_RADIUS
    global ROOT_PAD, GAP, BORDER_WIDTH, SHADOW_CARDS, SIDEBAR_WIDTH, BUTTON_HEIGHT

    config = config or PERSONALIZATION_CONFIG
    palette, resolved_mode = build_personalized_theme(config)
    VISUAL_THEME = palette

    ctk.set_appearance_mode("dark" if resolved_mode == "dark" else "light")

    PRIMARY = palette["primary"]
    PRIMARY_DARK = palette["primary_dark"]
    BG = palette["bg"]
    ROOT_BG = palette["root"]
    PANEL = palette["panel"]
    CARD = palette["card"]
    CARD_HOVER = palette["card_hover"]
    SIDEBAR_BG = palette["sidebar"]
    SIDEBAR_BUTTON = palette["sidebar_button"]
    HEADER_BG = palette["header"]
    TOAST_BG = palette["toast"]
    BORDER = palette["border"]
    SHADOW = palette["shadow"]
    TEXT = palette["text"]
    SUBTEXT = palette["subtext"]
    MUTED = palette["muted"]
    ON_DARK = palette["on_dark"]
    ON_DARK_SUBTEXT = palette["on_dark_subtext"]
    BUTTON_TEXT = palette["button_text"]
    GREEN = palette["green"]
    RED = palette["red"]
    YELLOW = palette["yellow"]
    BLUE = palette.get("blue", "#0A84FF")

    PANEL_RADIUS = palette["panel_radius"]
    CARD_RADIUS = palette["card_radius"]
    ROW_RADIUS = palette["row_radius"]
    BUTTON_RADIUS = palette["button_radius"]
    SIDEBAR_RADIUS = palette["sidebar_radius"]
    HEADER_RADIUS = palette["header_radius"]
    ROOT_PAD = palette["root_pad"]
    GAP = palette["gap"]
    BORDER_WIDTH = palette["border_width"]
    SHADOW_CARDS = palette["shadow_cards"]
    SIDEBAR_WIDTH = palette["sidebar_width"]
    BUTTON_HEIGHT = palette["button_height"]

    if "app_state" in globals():
        ui = config.get("ui", {})
        app_state["theme"] = VISUAL_THEME["name"]
        app_state["accent"] = normalize_hex_color(ui.get("accent", PRIMARY))
        app_state["ui_scale"] = normalize_scale(ui.get("scale", "normal"))
        app_state["animations"] = bool(ui.get("animations", True))
        app_state["visible_sections"] = normalize_sidebar_sections(ui.get("visible_sections"))
        if hud_config is not None:
            app_state["hud_config"] = hud_config

apply_visual_preferences(PERSONALIZATION_CONFIG, HUD_CONFIG)

app = ctk.CTk()
app.geometry("1240x760")
app.minsize(1120, 680)
app.title("DaniVex")
app.configure(fg_color=BG)

# BASE_PATH reemplazado por BASE_DIR
try:
    app.iconbitmap(ICON_PATH)
except Exception:
    pass

device_connected = False
last_recommendation = "Modo Standar"
current_page = "Inicio"
scrcpy_process = None
scrcpy_log_handle = None
ADB_COMMAND_LOCK = threading.RLock()
SCRCPY_PROCESS_LOCK = threading.RLock()
ADB_SERVICE = AdbService(ADB_EXE, os.path.dirname(ADB_EXE), LOG_MANAGER)
SCRCPY_SERVICE = ScrcpyService(
    SCRCPY_EXE,
    SCRCPY_PATH,
    LOG_MANAGER,
    profile_store=PROFILE_STORE,
    edition=APP_EDITION,
    theme_key=VISUAL_THEME_KEY,
    shortcut_store=SHORTCUT_STORE,
)
PC_HARDWARE_CACHE = {}


def load_help_catalog():
    path = os.path.join(DATA_PATH, "help_catalog.json")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


HELP_CATALOG = load_help_catalog()
PC_HARDWARE_LAST_UPDATE = 0
PC_HARDWARE_REFRESH_SECONDS = 30
ANDROID_METRIC_LOCK = threading.RLock()
ANDROID_METRIC_CACHE = {
    "fps": None,
    "temp": None,
    "updated_at": 0,
}
ANDROID_METRIC_REFRESH_SECONDS = 1.0

overlay_window = None
overlay_canvas = None
overlay_fps_text = None
overlay_temp_text = None
overlay_running = False
overlay_mode_fps = 45
hud_mode = "compact"
hud_labels = {}
hud_detail_cache = {}
hud_detail_last_update = 0
hud_session_started = None
HUD_TRANSPARENT_COLOR = "#010203"

last_valid_fps_value = 45
last_valid_temp_value = None
last_surface_timestamp = None
last_surface_frame_count = None

app_state = {
    "status": "OFF",
    "device": "No detectado",
    "android": "--",
    "ram": "--",
    "cpu": "--",
    "gpu": "--",
    "system": "--",
    "monitor": "--",
    "keyboard": "--",
    "mouse": "--",
    "adb": "Esperando USB",
    "recommended": "Conecta tu móvil",
    "active_mode": "Sin modo activo",
    "last_optimization": "--",
    "pc_optimization": "Pendiente",
    "android_fps": "-- FPS",
    "android_temp": "--°",
    "android_battery": "--",
    "android_resolution": "--",
    "android_codec": "Auto",
    "connection_type": "USB",
    "overlay": "Inactivo",
    "last_profile": "--",
    "last_command": "--",
    "last_error": "--",
    "action_status": "Listo para iniciar un perfil",
    "wifi_ip": "--",
    "wifi_target": "--",
    "wifi_status": "Esperando preparación por USB",
    "diagnostic_summary": "Sin diagnóstico reciente",
    "diagnostic_hint": "--",
    "diagnostic_detail": "--",
    "profile_editor_selected": "Jugar Competitivo",
    "log_filter": "Todos",
    "log_view_cleared": False,
    "advanced_mode": bool(PERSONALIZATION_CONFIG.get("advanced_mode", False)),
    "ui_scale": normalize_scale(PERSONALIZATION_CONFIG.get("ui", {}).get("scale", "normal")),
    "visible_sections": normalize_sidebar_sections(PERSONALIZATION_CONFIG.get("ui", {}).get("visible_sections", [])),
    "hud_config": HUD_CONFIG,
    "shortcuts": SHORTCUT_CONFIG,
    "discord_rpc": PERSONALIZATION_CONFIG.get("discord_rpc", {}),
    "discord_rpc_status": DISCORD_RPC.status(),
    "discord_rpc_next_attempt": 0,
    "discord_rpc_android_app": "",
    "discord_rpc_android_package": "",
    "discord_rpc_last_app_check": 0,
    "shortcut_capture_action": "",
    "app_fullscreen": False,
    "sidebar_hidden": False,
    "animations": bool(PERSONALIZATION_CONFIG.get("ui", {}).get("animations", True)),
    "sounds": False,
    "theme": VISUAL_THEME["name"],
    "accent": normalize_hex_color(PERSONALIZATION_CONFIG.get("ui", {}).get("accent", PRIMARY)),
}

CONFIG_KEYS = ("animations", "sounds", "theme", "accent")

def save_user_config():
    data = {key: app_state.get(key) for key in CONFIG_KEYS}
    data["edition"] = APP_EDITION
    data["theme_key"] = VISUAL_THEME_KEY

    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass

def load_user_config():
    if not os.path.exists(CONFIG_PATH):
        save_user_config()
        return

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

        for key in CONFIG_KEYS:
            if key in data:
                app_state[key] = data[key]

        app_state["theme"] = VISUAL_THEME["name"]
        app_state["accent"] = normalize_hex_color(PERSONALIZATION_CONFIG.get("ui", {}).get("accent", PRIMARY))
        app_state["animations"] = bool(PERSONALIZATION_CONFIG.get("ui", {}).get("animations", app_state.get("animations", True)))
        app_state["ui_scale"] = normalize_scale(PERSONALIZATION_CONFIG.get("ui", {}).get("scale", app_state.get("ui_scale", "normal")))
        app_state["visible_sections"] = normalize_sidebar_sections(PERSONALIZATION_CONFIG.get("ui", {}).get("visible_sections", app_state.get("visible_sections", [])))
        app_state["hud_config"] = HUD_CONFIG
        app_state["discord_rpc"] = PERSONALIZATION_CONFIG.get("discord_rpc", {})
        app_state["discord_rpc_status"] = DISCORD_RPC.status()

    except Exception:
        save_user_config()

load_user_config()

sidebar_buttons = {}
sidebar_nav_frame = None
content_frame = None
toast_label = None
connection_badge = None
theme_badge_label = None
sidebar_toggle_button = None
sidebar_restore_button = None
sidebar_footer_label = None

def get_spacing(multiplier=1):
    return max(6, int(GAP * multiplier))

def get_card_padding():
    return 14

def get_button_height():
    return BUTTON_HEIGHT

def get_section_gap():
    return GAP

def get_font_size(base):
    return int(base)

# =========================================================
# CORE
# =========================================================

def show_toast(message, color=PRIMARY):
    if toast_label:
        text_color = readable_text_color(color)
        toast_label.configure(text=message, fg_color=color, text_color=text_color)
        toast_label.after(2600, lambda: toast_label.configure(text="Sistema listo", fg_color=TOAST_BG, text_color=TEXT))

def create_no_window_flags():
    return subprocess.CREATE_NO_WINDOW if platform.system().lower() == "windows" else 0

def safe_check_output(command, shell=False, timeout=2):
    if isinstance(command, (list, tuple)) and command and str(command[0]).lower().endswith("adb.exe"):
        return ADB_SERVICE.run(list(command)[1:], timeout=timeout)

    return subprocess.check_output(
        command,
        cwd=SCRCPY_PATH if os.path.exists(SCRCPY_PATH) else EXE_DIR,
        shell=shell,
        text=True,
        stderr=subprocess.STDOUT,
        creationflags=create_no_window_flags(),
        timeout=timeout
    )

def run_process(command, cwd=None, timeout=None):
    if isinstance(command, (list, tuple)) and command and str(command[0]).lower().endswith("adb.exe"):
        return ADB_SERVICE.run_process(command, cwd=cwd, timeout=timeout)

    return subprocess.run(
        command,
        cwd=cwd or EXE_DIR,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=create_no_window_flags(),
        timeout=timeout
    )

def run_powershell(script, timeout=3):
    commands = [
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
    ]

    for command in commands:
        try:
            result = run_process(command, timeout=timeout)
            output = (result.stdout or "").strip()
            if result.returncode == 0 and output:
                return output
        except Exception:
            pass

    return ""

def pick_first_clean_line(output, ignored=None):
    ignored = ignored or []
    lines = [x.strip() for x in output.splitlines() if x.strip()]

    for line in lines:
        lowered = line.lower()
        if not any(item.lower() in lowered for item in ignored):
            return line

    return lines[0] if lines else ""

def get_wmi_property(wmi_class, property_name, fallback="Desconocido", ignored=None):
    scripts = [
        f"Get-CimInstance {wmi_class} | Select-Object -ExpandProperty {property_name}",
        f"Get-WmiObject {wmi_class} | Select-Object -ExpandProperty {property_name}",
    ]

    for script in scripts:
        value = pick_first_clean_line(run_powershell(script), ignored)
        if value:
            return value

    return fallback

def run_tool_bat(file_name):
    path = os.path.join(TOOLS_PATH, file_name)

    if not os.path.exists(path):
        show_toast(f"No se encontró: {file_name}", RED)
        return

    subprocess.Popen(
        path,
        cwd=TOOLS_PATH,
        shell=True,
        creationflags=create_no_window_flags()
    )

def run_command(command):
    subprocess.Popen(
        command,
        cwd=SCRCPY_PATH,
        shell=True,
        creationflags=create_no_window_flags()
    )

def get_pc_ram():
    try:
        return round(psutil.virtual_memory().total / (1024 ** 3))
    except Exception:
        return "Desconocida"

def get_cpu_name():
    return get_wmi_property("Win32_Processor", "Name", "Procesador desconocido")


def get_monitor_name():
    return get_wmi_property("Win32_DesktopMonitor", "Name", "Monitor desconocido", ["generic pnp monitor"])

def get_gpu_name():
    return get_wmi_property("Win32_VideoController", "Name", "GPU desconocida")

def get_keyboard_name():
    pnp = pick_first_clean_line(
        run_powershell("Get-PnpDevice -Class Keyboard | Select-Object -ExpandProperty FriendlyName"),
        ["HID Keyboard Device"]
    )
    if pnp:
        return pnp

    return get_wmi_property("Win32_Keyboard", "Name", "Teclado desconocido", ["HID Keyboard Device"])

def get_mouse_name():
    pnp = pick_first_clean_line(
        run_powershell("Get-PnpDevice -Class Mouse | Select-Object -ExpandProperty FriendlyName"),
        ["HID-compliant mouse"]
    )
    if pnp:
        return pnp

    return get_wmi_property("Win32_PointingDevice", "Name", "Mouse desconocido", ["HID-compliant mouse"])

def get_pc_hardware_info(force=False):
    global PC_HARDWARE_CACHE
    global PC_HARDWARE_LAST_UPDATE

    now = time.time()
    if not force and PC_HARDWARE_CACHE and now - PC_HARDWARE_LAST_UPDATE < PC_HARDWARE_REFRESH_SECONDS:
        return PC_HARDWARE_CACHE

    ram = get_pc_ram()
    info = {
        "ram": ram,
        "ram_text": f"{ram} GB" if isinstance(ram, int) else str(ram),
        "cpu": get_cpu_name(),
        "gpu": get_gpu_name(),
        "system": f"{platform.system()} {platform.release()}",
        "monitor": get_monitor_name(),
        "keyboard": get_keyboard_name(),
        "mouse": get_mouse_name(),
    }

    PC_HARDWARE_CACHE = info
    PC_HARDWARE_LAST_UPDATE = now
    return info

def get_device_model():
    try:
        return run_adb_command(["shell", "getprop", "ro.product.model"], timeout=3).strip()
    except Exception:
        return "Android"

def get_android_version():
    try:
        return run_adb_command(["shell", "getprop", "ro.build.version.release"], timeout=3).strip()
    except Exception:
        return "Desconocida"

def get_android_refresh_rate():
    try:
        output = run_adb_command(["shell", "dumpsys", "display"], timeout=3)

        patterns = [
            r"refreshRate\s*=\s*([0-9]+(?:\.[0-9]+)?)",
            r"fps\s*=\s*([0-9]+(?:\.[0-9]+)?)",
            r"DisplayModeRecord.*?fps=([0-9]+(?:\.[0-9]+)?)",
            r"mRefreshRate\s*=\s*([0-9]+(?:\.[0-9]+)?)",
        ]

        values = []

        for pattern in patterns:
            matches = re.findall(pattern, output, flags=re.IGNORECASE)
            for m in matches:
                try:
                    v = float(m)
                    if 20 <= v <= 165:
                        values.append(v)
                except Exception:
                    pass

        if values:
            return int(round(max(values)))

    except Exception:
        pass

    return None

def get_surfaceflinger_estimated_fps():
    """
    Estima FPS usando SurfaceFlinger latency.
    No todos los dispositivos permiten lectura completa.
    Si no se puede, retorna None.
    """
    try:
        output = run_adb_command(["shell", "dumpsys", "SurfaceFlinger", "--latency"], timeout=3)
        lines = [line.strip() for line in output.splitlines() if line.strip()]

        timestamps = []

        for line in lines:
            parts = line.split()
            if len(parts) >= 3:
                try:
                    # second column is often the desired present timestamp
                    ts = int(parts[1])
                    if ts > 0:
                        timestamps.append(ts)
                except Exception:
                    pass

        if len(timestamps) >= 8:
            timestamps = timestamps[-30:]
            deltas = []

            for i in range(1, len(timestamps)):
                d = timestamps[i] - timestamps[i - 1]
                if d > 0:
                    deltas.append(d)

            if len(deltas) >= 5:
                median_delta = statistics.median(deltas)
                fps = 1_000_000_000 / median_delta

                if 20 <= fps <= 165:
                    return int(round(fps))

    except Exception:
        pass

    return None

def get_realtime_android_fps_value():
    """
    Prioridad:
    1. FPS estimado por SurfaceFlinger.
    2. Refresh rate actual de Android.
    3. Último valor válido.
    4. FPS objetivo del modo.
    """
    global last_valid_fps_value

    fps = get_surfaceflinger_estimated_fps()

    if fps is None:
        fps = get_android_refresh_rate()

    if fps is not None and 20 <= int(fps) <= 165:
        last_valid_fps_value = int(fps)
        return int(fps)

    return int(last_valid_fps_value or overlay_mode_fps)

def get_android_temperature_value():
    global last_valid_temp_value

    try:
        battery = run_adb_command(["shell", "dumpsys", "battery"], timeout=3)
        match = re.search(r"temperature:\s*([0-9]+)", battery, flags=re.IGNORECASE)

        if match:
            raw = int(match.group(1))
            temp = raw / 10 if raw > 100 else raw

            if 10 <= temp <= 90:
                last_valid_temp_value = int(round(temp))
                return int(round(temp))

    except Exception:
        pass

    try:
        output = run_adb_command(["shell", "cat", "/sys/class/thermal/thermal_zone*/temp"], timeout=3)
        nums = re.findall(r"\d+", output)
        temps = []

        for n in nums:
            value = int(n)

            if value > 1000:
                value = value / 1000

            if 10 <= value <= 90:
                temps.append(value)

        if temps:
            temp = int(round(max(temps)))
            last_valid_temp_value = temp
            return temp

    except Exception:
        pass

    return last_valid_temp_value

def get_android_metrics():
    now = time.time()

    with ANDROID_METRIC_LOCK:
        if now - ANDROID_METRIC_CACHE["updated_at"] < ANDROID_METRIC_REFRESH_SECONDS:
            return ANDROID_METRIC_CACHE["fps"], ANDROID_METRIC_CACHE["temp"]

        fps_value = get_realtime_android_fps_value()
        temp_value = get_android_temperature_value()

        ANDROID_METRIC_CACHE["fps"] = fps_value
        ANDROID_METRIC_CACHE["temp"] = temp_value
        ANDROID_METRIC_CACHE["updated_at"] = now

        return fps_value, temp_value

def fps_color(fps):
    if fps >= 90:
        return GREEN
    if fps >= 55:
        return PRIMARY
    if fps >= 40:
        return YELLOW
    return RED

def temp_color(temp):
    if temp is None:
        return TEXT
    if temp < 42:
        return TEXT
    if temp < 48:
        return YELLOW
    return RED

def recommend_profile(ram):
    try:
        ram = int(ram)

        if ram <= 4:
            return "Modo Suave"
        elif ram <= 8:
            return "Modo Standar"
        elif ram <= 16:
            return "Modo Ultra"
        else:
            return "Modo Máximo"

    except Exception:
        return "Modo Standar"

def adb_exists():
    return ADB_SERVICE.exists()

def run_adb_command(args, timeout=4):
    return ADB_SERVICE.run(args, timeout=timeout)

def ensure_adb_server():
    return ADB_SERVICE.start_server()

def get_adb_devices_output():
    return ADB_SERVICE.devices_output()

def repair_adb():
    if not adb_exists():
        set_action_status(
            profile="Reparar ADB",
            command="adb.exe kill-server && adb.exe start-server && adb.exe devices",
            error="No se encontró adb.exe",
            status="Error reparando ADB",
        )
        show_toast("No se encontró adb.exe", RED)
        render_page(current_page)
        return

    try:
        output = ADB_SERVICE.repair()
        devices = ADB_SERVICE.devices()
    except Exception as exc:
        set_action_status(
            profile="Reparar ADB",
            command="adb.exe kill-server && adb.exe start-server && adb.exe devices",
            error=str(exc),
            status="Error reparando ADB",
        )
        write_technical_log("ADB repair exception", [str(exc)])
        show_toast("No se pudo reiniciar ADB", RED)
        render_page(current_page)
        return

    summary = adb_devices_summary(devices)
    status = "ADB reiniciado"
    hint = "--"

    if not devices:
        status = "ADB reiniciado. Sin dispositivos"
        hint = "Conecta el móvil por USB y acepta Depuración USB"
    elif any(item.get("state") == "unauthorized" for item in devices):
        status = "ADB reiniciado. Falta autorización"
        hint = "Acepta el aviso de Depuración USB en Android"
    elif any(item.get("state") == "offline" for item in devices):
        status = "ADB reiniciado. Dispositivo offline"
        hint = "Reconecta el cable USB o cambia de puerto"
    elif any(item.get("state") == "device" for item in devices):
        status = "ADB reiniciado. Dispositivo listo"

    app_state["adb"] = status
    set_action_status(
        profile="Reparar ADB",
        command="adb.exe kill-server && adb.exe start-server && adb.exe devices",
        error=hint,
        status=status,
    )
    write_technical_log("ADB repair", [output, summary, hint])
    show_toast(status, YELLOW)
    render_page(current_page)


def mode_to_fps(mode):
    return SCRCPY_SERVICE.mode_to_fps(mode)

def mode_to_scrcpy_args(mode):
    return SCRCPY_SERVICE.mode_to_args(mode)

def write_mode_bat(mode):
    """
    Deprecated: se conserva solo como respaldo manual.
    El flujo principal lanza scrcpy.exe directamente y escribe logs en LOCALAPPDATA.
    """
    return SCRCPY_SERVICE.write_mode_bat(mode, GENERATED_PATH, LOGS_PATH)

def get_scrcpy_log_path():
    return SCRCPY_SERVICE.make_log_path()

def shorten_text(value, max_length=170):
    text = str(value or "--").replace("\n", " ").strip()
    if len(text) <= max_length:
        return text
    return text[: max_length - 3].rstrip() + "..."

def get_profile_display_name(mode):
    try:
        return PROFILE_STORE.get_profile(mode).get("name", mode)
    except Exception:
        return mode

def get_profile_video_enabled(mode):
    try:
        return bool(PROFILE_STORE.get_profile(mode).get("video_enabled", True))
    except Exception:
        return True

def get_scrcpy_command_summary(mode):
    try:
        args = mode_to_scrcpy_args(mode)
        return shorten_text("scrcpy.exe " + " ".join(args), 220)
    except Exception as exc:
        return f"No se pudo preparar comando: {exc}"

def set_action_status(profile=None, command=None, error=None, status=None):
    if profile is not None:
        app_state["last_profile"] = profile
    if command is not None:
        app_state["last_command"] = command
    if error is not None:
        app_state["last_error"] = shorten_text(error, 220)
    if status is not None:
        app_state["action_status"] = status

def open_external_link(url, label="enlace"):
    try:
        webbrowser.open(url)
        set_action_status("Acerca de", f"Abrir {label}", "--", "Enlace abierto")
    except Exception as exc:
        set_action_status("Acerca de", f"Abrir {label}", str(exc), "No se pudo abrir enlace")
        show_toast("No se pudo abrir el enlace", RED)

IMAGE_CACHE = {}

def load_social_image(file_name, size=(54, 54)):
    key = (file_name, size)
    if key in IMAGE_CACHE:
        return IMAGE_CACHE[key]
    path = os.path.join(SOCIAL_ASSETS_PATH, file_name)
    if not os.path.exists(path):
        return None
    try:
        with Image.open(path) as source:
            image = source.copy()
        ctk_image = ctk.CTkImage(light_image=image, dark_image=image, size=size)
        IMAGE_CACHE[key] = ctk_image
        return ctk_image
    except Exception as exc:
        try:
            write_technical_log("Social icon load failed", [file_name, str(exc)])
        except Exception:
            pass
        return None

def make_clickable(widget, command):
    try:
        widget.configure(cursor="hand2")
    except Exception:
        pass
    try:
        widget.bind("<Button-1>", lambda _event: command())
    except Exception:
        pass

DISCORD_RPC_HEARTBEAT_MS = 15000
DISCORD_RPC_ANDROID_APP_CHECK_SECONDS = 12
DISCORD_ANDROID_APP_STATES = {
    "com.dts.freefireth": "Jugando Free Fire",
    "com.dts.freefiremax": "Jugando Free Fire MAX",
    "com.zhiliaoapp.musically": "Usando TikTok",
    "com.google.android.youtube": "Usando YouTube",
    "com.whatsapp": "Usando WhatsApp",
    "com.instagram.android": "Usando Instagram",
    "com.facebook.katana": "Usando Facebook",
}

def discord_rpc_config():
    config = PERSONALIZATION_STORE.load().get("discord_rpc", {})
    if not isinstance(config, dict):
        config = {}
    return {"enabled": bool(config.get("enabled", False))}

def run_discord_rpc_async(callback):
    def safe_callback():
        try:
            callback()
        except Exception as exc:
            try:
                write_technical_log("Discord RPC async task failed", [str(exc)])
            except Exception:
                pass

    threading.Thread(target=safe_callback, daemon=True).start()

def refresh_discord_rpc_status():
    app_state["discord_rpc_status"] = DISCORD_RPC.status()
    return app_state["discord_rpc_status"]

def save_discord_rpc_settings(enabled):
    global PERSONALIZATION_CONFIG

    try:
        config = PERSONALIZATION_STORE.load()
        config["discord_rpc"] = {"enabled": bool(enabled)}
        PERSONALIZATION_CONFIG = PERSONALIZATION_STORE.save(config)
        app_state["discord_rpc"] = discord_rpc_config()
        DISCORD_RPC.configure(app_state["discord_rpc"])

        if not enabled:
            run_discord_rpc_async(DISCORD_RPC.stop_session)
            status = "Actividad de Discord desactivada"
        else:
            status = "Conectando con Discord..."
            update_discord_rpc_session(force=True)
            app.after(1800, lambda: render_page("Configuración") if current_page == "Configuración" else None)

        refresh_discord_rpc_status()
        set_action_status("Configuración", "Guardar actividad Discord", "--", status)
        show_toast(status, PRIMARY if enabled else YELLOW)
    except Exception as exc:
        set_action_status("Configuración", "Guardar actividad Discord", str(exc), "No se pudo guardar Discord RPC")
        show_toast("No se pudo guardar actividad Discord", RED)

    render_page("Configuración")

def test_discord_rpc_connection():
    config = discord_rpc_config()
    if not config.get("enabled"):
        set_action_status("Configuración", "Probar Discord RPC", "--", "Activa Discord RPC primero")
        show_toast("Activa Discord RPC primero", YELLOW)
        return

    set_action_status("Configuración", "Probar Discord RPC", "--", "Probando conexión con Discord")
    show_toast("Probando Discord RPC...", PRIMARY)

    def task():
        data = discord_rpc_presence_data(force_app_check=True)
        DISCORD_RPC.configure(config)
        ok = DISCORD_RPC.update_session(
            data["profile"],
            data["connection"],
            android_app=data["android_app"],
            force=True,
            activity=data["activity"],
            fps=data["fps"],
            bitrate=data["bitrate"],
        )
        refresh_discord_rpc_status()

        def finish():
            if ok:
                set_action_status("Configuración", "Probar Discord RPC", "--", "Discord RPC conectado")
                show_toast("Discord RPC conectado", GREEN)
            else:
                error = DISCORD_RPC.last_error or "Discord no respondió"
                set_action_status("Configuración", "Probar Discord RPC", error, "No se pudo conectar Discord RPC")
                show_toast("Discord RPC no conectado", YELLOW)
            if current_page == "Configuración":
                render_page("Configuración")

        try:
            app.after(0, finish)
        except Exception:
            pass

    run_discord_rpc_async(task)

def discord_android_activity_label(package_name):
    package_name = str(package_name or "").strip().lower()
    if not package_name:
        return ""
    return DISCORD_ANDROID_APP_STATES.get(package_name, "Usando Android")

def detect_discord_android_activity(force=False):
    now = time.time()
    if not force and now - float(app_state.get("discord_rpc_last_app_check", 0) or 0) < DISCORD_RPC_ANDROID_APP_CHECK_SECONDS:
        return app_state.get("discord_rpc_android_app", "")

    app_state["discord_rpc_last_app_check"] = now

    if not adb_exists() or app_state.get("status") != "ON":
        app_state["discord_rpc_android_app"] = ""
        app_state["discord_rpc_android_package"] = ""
        return ""

    try:
        device = ADB_SERVICE.first_device(state="device", prefer_usb=False)
        serial = device.get("serial") if device else None
        if not serial:
            app_state["discord_rpc_android_app"] = ""
            app_state["discord_rpc_android_package"] = ""
            return ""

        package_name = ADB_SERVICE.foreground_package(serial=serial)
        activity = discord_android_activity_label(package_name)
        app_state["discord_rpc_android_app"] = activity
        app_state["discord_rpc_android_package"] = package_name
        return activity
    except Exception:
        app_state["discord_rpc_android_app"] = ""
        app_state["discord_rpc_android_package"] = ""
        return ""

def discord_rpc_presence_data(force_app_check=False):
    profile_name = active_profile_name()
    profile = active_profile_data(profile_name)
    summary = profile_summary_values(profile)
    display_name = display_profile_name(profile.get("name", profile_name))
    connection = connection_mode_text()
    activity = detect_discord_android_activity(force=force_app_check)

    if display_name == "Control sin video":
        activity = "Control sin video"
    elif display_name == "Stream OBS/TikTok" and not activity:
        activity = "Stream OBS/TikTok"
    elif not activity:
        if app_state.get("status") == "ON" and connection == "WiFi":
            activity = "Conectado por WiFi"
        elif app_state.get("status") == "ON":
            activity = "Conectado por USB"
        else:
            activity = "Esperando dispositivo"

    return {
        "profile": display_name,
        "connection": connection,
        "activity": activity,
        "fps": summary.get("fps", ""),
        "bitrate": summary.get("bitrate", ""),
        "android_app": app_state.get("discord_rpc_android_app", ""),
    }

def start_discord_rpc_session(profile_name):
    config = discord_rpc_config()
    app_state["discord_rpc"] = config
    DISCORD_RPC.configure(config)
    if not config.get("enabled"):
        return

    def task():
        data = discord_rpc_presence_data(force_app_check=True)
        data["profile"] = display_profile_name(profile_name or data["profile"])
        DISCORD_RPC.start_session(
            data["profile"],
            data["connection"],
            android_app=data["android_app"],
            activity=data["activity"],
            fps=data["fps"],
            bitrate=data["bitrate"],
        )
        refresh_discord_rpc_status()

    run_discord_rpc_async(task)

def update_discord_rpc_session(force=False):
    config = discord_rpc_config()
    if not config.get("enabled"):
        return
    now = time.time()
    if not force and now < float(app_state.get("discord_rpc_next_attempt", 0) or 0):
        return
    app_state["discord_rpc_next_attempt"] = now + 15

    def task():
        data = discord_rpc_presence_data(force_app_check=force)
        DISCORD_RPC.configure(config)
        if DISCORD_RPC.started_at is None:
            DISCORD_RPC.start_session(
                data["profile"],
                data["connection"],
                android_app=data["android_app"],
                activity=data["activity"],
                fps=data["fps"],
                bitrate=data["bitrate"],
            )
        else:
            DISCORD_RPC.update_session(
                data["profile"],
                data["connection"],
                android_app=data["android_app"],
                force=force,
                activity=data["activity"],
                fps=data["fps"],
                bitrate=data["bitrate"],
            )
        refresh_discord_rpc_status()

    run_discord_rpc_async(task)

def stop_discord_rpc_session():
    app_state["discord_rpc_next_attempt"] = 0
    run_discord_rpc_async(DISCORD_RPC.stop_session)
    refresh_discord_rpc_status()

def discord_rpc_heartbeat():
    try:
        update_discord_rpc_session()
    finally:
        try:
            app.after(DISCORD_RPC_HEARTBEAT_MS, discord_rpc_heartbeat)
        except Exception:
            pass

def set_advanced_mode(enabled):
    enabled = bool(enabled)
    app_state["advanced_mode"] = enabled

    try:
        config = PERSONALIZATION_STORE.load()
        config["advanced_mode"] = enabled
        config.setdefault("ui", {})["accent"] = app_state.get("accent", VISUAL_THEME["accent_name"])
        config.setdefault("ui", {})["scale"] = app_state.get("ui_scale", "normal")
        config.setdefault("ui", {})["animations"] = bool(app_state.get("animations", True))
        PERSONALIZATION_STORE.save(config)
    except Exception as exc:
        set_action_status(
            profile="Configuración",
            command="Guardar Modo Avanzado",
            error=str(exc),
            status="No se pudo guardar Modo Avanzado",
        )
        show_toast("No se pudo guardar Modo Avanzado", RED)
        return

    set_action_status(
        profile="Configuración",
        command="Guardar Modo Avanzado",
        error="--",
        status="Modo Avanzado activado" if enabled else "Modo Avanzado desactivado",
    )
    show_toast("Modo Avanzado activado" if enabled else "Modo Avanzado desactivado", PRIMARY)
    render_page(current_page)

def write_technical_log(title, lines):
    try:
        detail = " | ".join(str(line).replace("\n", " ").strip() for line in lines if line)
        LOG_MANAGER.write_event(f"{title}: {detail}")
    except Exception:
        pass

def normalize_bitrate(value):
    text = str(value or "").strip().upper()
    if text == "0":
        return text
    if re.fullmatch(r"\d+(?:\.\d+)?[KMG]", text):
        return text
    return ""

def clamp_int(value, minimum, maximum, fallback=0):
    try:
        number = int(float(str(value).replace(",", ".").strip()))
    except (TypeError, ValueError):
        number = fallback
    return max(int(minimum), min(int(maximum), number))

def parse_unit_int(value, suffix, fallback=0):
    text = str(value or "").strip().upper().replace(" ", "")
    suffix = suffix.upper()
    if text.endswith(suffix):
        text = text[: -len(suffix)]
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return fallback

def format_fps_label(value):
    fps = int(round(float(value or 0)))
    return "Auto" if fps <= 0 else f"{fps} FPS"

def fps_recommendation(value):
    fps = int(round(float(value or 0)))
    if fps <= 0:
        return "Automático."
    if fps <= 30:
        return "Bajo consumo."
    if fps <= 60:
        return "Recomendado."
    if fps <= 90:
        return "Fluidez alta."
    if fps <= 120:
        return "Competitivo."
    if fps <= 144:
        return "Alta frecuencia."
    return "Extremo."

def bitrate_recommendation(value):
    bitrate = int(round(float(value or 0)))
    if bitrate <= 3:
        return "Bajo consumo."
    if bitrate <= 8:
        return "Recomendado."
    if bitrate <= 16:
        return "Streaming OBS/TikTok."
    if bitrate <= 30:
        return "Alta calidad."
    return "Extremo / experimental. Bitrate alto: puede aumentar latencia o causar cortes según cable y dispositivo."

def buffer_recommendation(value, audio=False):
    ms = int(round(float(value or 0)))
    if ms <= 0:
        return "Baja latencia."
    if audio and 40 <= ms <= 80:
        return "Recomendado para audio estable."
    if ms <= 120:
        return "Equilibrado."
    if ms <= 400:
        return "Más estabilidad."
    return "Alta estabilidad, puede aumentar latencia."

def max_size_label(value):
    size = int(round(float(value or 0)))
    return "Auto" if size <= 0 else str(size)

def dpi_label(value):
    dpi = int(round(float(value or 0)))
    return "Auto" if dpi <= 0 else str(dpi)

def opacity_label(value):
    return f"{int(round(float(value or 0.94) * 100))}%"

def parse_int_field(value, fallback=0):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return fallback

RESERVED_SCRCPY_OPTIONS = {
    "--audio-codec",
    "--audio-dup",
    "--audio-bit-rate",
    "--audio-buffer",
    "--crop",
    "--display-dpi",
    "--fullscreen",
    "--gamepad",
    "--keyboard",
    "--max-fps",
    "--max-size",
    "--mouse",
    "--no-audio",
    "--no-video",
    "--shortcut-mod",
    "--stay-awake",
    "--video-bit-rate",
    "--video-buffer",
    "--video-codec",
    "--video-encoder",
    "--window-height",
    "--window-title",
    "--window-width",
}

DANGEROUS_EXTRA_TOKENS = ("&", "|", ">", "<", ";", "`", "\n", "\r")

def parse_extra_args(text):
    raw = str(text or "").strip()
    if not raw:
        return [], []

    try:
        args = shlex.split(raw, posix=False)
    except ValueError as exc:
        return [], [f"Argumentos extra inválidos: {exc}"]

    errors = []
    seen = set()
    clean_args = []

    for arg in args:
        cleaned = arg.strip().strip('"')
        opt = option_name(cleaned)

        if not cleaned.startswith("--"):
            errors.append(f"Solo se permiten opciones de scrcpy que empiecen por --: {cleaned}")
            continue
        if any(token in cleaned for token in DANGEROUS_EXTRA_TOKENS):
            errors.append(f"Argumento peligroso bloqueado: {cleaned}")
            continue
        if opt in RESERVED_SCRCPY_OPTIONS:
            errors.append(f"Argumento duplicado con controles del editor: {opt}")
            continue
        if opt in seen:
            errors.append(f"Argumento duplicado: {opt}")
            continue

        seen.add(opt)
        clean_args.append(cleaned)

    return clean_args, errors

def legacy_unsupported_args(extra_args):
    unsupported = []
    for arg in extra_args:
        opt = option_name(arg)
        if opt.startswith("--") and opt not in KNOWN_SCRCPY_25_OPTIONS:
            unsupported.append(opt)
    return sorted(set(unsupported))

def help_hint(key):
    item = HELP_CATALOG.get(key, {})
    if not isinstance(item, dict):
        return ""
    parts = [
        str(item.get("description") or "").strip(),
        str(item.get("recommendation") or "").strip(),
    ]
    return " ".join(part for part in parts if part)

def profile_section_data(profile, section):
    value = profile.get(section)
    return copy.deepcopy(value) if isinstance(value, dict) else {}

def normalize_profile_choice(value, allowed, fallback="auto"):
    text = str(value or "").strip().lower()
    return text if text in allowed else fallback

def normalize_buffer_value(value):
    text = str(value or "").strip().lower().replace("ms", "").strip()
    if not text or text in ("auto", "--"):
        return "auto"
    if re.fullmatch(r"\d+", text):
        return text
    return ""

def normalize_optional_int_text(value, minimum=0, maximum=99999):
    text = str(value or "").strip()
    if not text:
        return ""
    if not re.fullmatch(r"\d+", text):
        return None
    number = int(text)
    if number < minimum or number > maximum:
        return None
    return str(number)

def normalize_opacity(value):
    try:
        number = float(str(value or "").replace(",", ".").strip())
    except (TypeError, ValueError):
        return None
    if number < 0.35 or number > 1.0:
        return None
    return round(number, 2)

def normalize_hud_metrics(values):
    allowed = ["fps", "bitrate", "connection", "profile", "battery", "temperature", "model", "android", "session"]
    selected = []
    aliases = {"elapsed": "session"}
    for value in values or []:
        key = str(value or "").strip().lower()
        key = aliases.get(key, key)
        if key in allowed and key not in selected:
            selected.append(key)
    return selected or ["fps", "bitrate", "connection", "profile"]

def validate_advanced_profile_fields(profile):
    errors = []
    warnings = []
    video = profile_section_data(profile, "video")
    audio = profile_section_data(profile, "audio")
    screen = profile_section_data(profile, "screen")
    controls = profile_section_data(profile, "controls")
    connection = profile_section_data(profile, "connection")
    hud = profile_section_data(profile, "hud")
    compatibility = profile.get("compatibility", [])

    for label, value in (
        ("Buffer de video", video.get("buffer")),
        ("Buffer de audio", audio.get("buffer")),
    ):
        if normalize_buffer_value(value) == "":
            errors.append(f"{label} debe ser auto o un numero en ms.")

    crop = str(screen.get("crop") or "").strip()
    if crop and not re.fullmatch(r"\d+:\d+:\d+:\d+", crop):
        errors.append("Crop debe usar formato ancho:alto:x:y.")

    for label, value, minimum, maximum in (
        ("DPI", screen.get("dpi"), 80, 1000),
        ("Puerto WiFi", connection.get("wifi_port"), 1, 65535),
    ):
        if normalize_optional_int_text(value, minimum, maximum) is None:
            errors.append(f"{label} debe estar entre {minimum} y {maximum}, o quedar vacio cuando aplique.")

    for label, value in (
        ("Ancho de ventana", screen.get("window_width")),
        ("Alto de ventana", screen.get("window_height")),
    ):
        normalized_window = normalize_optional_int_text(value, 0, 10000)
        if normalized_window is None:
            errors.append(f"{label} debe ser 0, quedar vacio o estar entre 200 y 10000.")
        elif normalized_window not in ("", "0") and int(normalized_window) < 200:
            errors.append(f"{label} debe ser 0, quedar vacio o estar entre 200 y 10000.")

    if normalize_opacity(hud.get("opacity")) is None:
        errors.append("Opacidad del HUD debe estar entre 0.35 y 1.0.")

    fps = parse_int_field(video.get("fps"), 0)
    bitrate_m = parse_unit_int(video.get("bitrate"), "M", 0)
    max_size = parse_int_field(screen.get("max_size"), 0)

    if bitrate_m > 30:
        warnings.append("Bitrate alto: puede aumentar latencia o causar cortes según cable y dispositivo.")

    if "Legacy" in compatibility:
        if fps > 120:
            warnings.append("Legacy: FPS mayor a 120 queda como experimental; usa 60-120 para mayor estabilidad.")
        if bitrate_m > 30:
            warnings.append("Legacy: bitrate mayor a 30M puede ser inestable en Windows 7/8.")
        if max_size > 1920:
            warnings.append("Legacy: resoluciones superiores a 1920 pueden ser pesadas o inestables.")

    generated_options = []
    if str(screen.get("dpi") or "").strip():
        generated_options.append("--display-dpi")
    if bool(audio.get("duplicate")):
        generated_options.append("--audio-dup")
    gamepad = str(controls.get("gamepad") or "").strip().lower()
    if gamepad not in ("", "auto"):
        generated_options.append("--gamepad")

    unsupported = sorted(set(opt for opt in generated_options if opt not in KNOWN_SCRCPY_25_OPTIONS))
    if "Legacy" in compatibility and unsupported:
        warnings.append("Legacy podria ignorar estas opciones: " + ", ".join(unsupported))

    return errors, warnings

def save_advanced_profile_from_editor(selected_name, profile):
    field_errors, field_warnings = validate_profile_fields(profile)
    advanced_errors, advanced_warnings = validate_advanced_profile_fields(profile)
    errors = field_errors + advanced_errors
    warnings = field_warnings + advanced_warnings

    if errors:
        set_action_status(
            profile="Editor avanzado",
            command="Guardar perfil avanzado",
            error=" ".join(errors),
            status="No se guardo el perfil",
        )
        show_toast("Corrige el perfil avanzado", RED)
        render_page("Perfiles")
        return

    saved_name = PROFILE_STORE.save_profile(selected_name, profile)
    app_state["profile_editor_selected"] = saved_name

    message = "Perfil avanzado guardado"
    if warnings:
        message += " con aviso"

    set_action_status(
        profile=saved_name,
        command="Guardar perfil avanzado",
        error=" ".join(warnings) if warnings else "--",
        status=message,
    )
    write_technical_log("Advanced profile saved", [saved_name] + warnings)
    show_toast(message, YELLOW if warnings else GREEN)
    render_page("Perfiles")

SHORTCUT_ACTIONS = {
    "release_mouse": "Liberar mouse / tecla MOD",
    "toggle_hud": "Mostrar u ocultar HUD",
    "fullscreen": "Pantalla completa",
    "stop_session": "Detener sesion",
    "open_diagnostics": "Abrir diagnostico",
    "restart_adb": "Reiniciar ADB",
    "quick_profile": "Cambiar perfil rapido",
}
VISIBLE_SHORTCUT_ACTION_KEYS = ("release_mouse", "fullscreen")

MOD_KEY_PRESETS = {
    "Auto": "auto",
    "Alt Izquierdo": "lalt",
    "Alt Derecho": "ralt",
    "Ctrl Izquierdo": "lctrl",
    "Ctrl Derecho": "rctrl",
    "Shift Izquierdo": "lshift",
    "Shift Derecho": "rshift",
    "Alt Izquierdo + Windows": "lalt,lsuper",
}

SHORTCUT_PRESETS = ["F8", "Shift+F1", "Ctrl+F", "Ctrl+Alt+S", "Ctrl+Alt+R", "Ctrl+Alt+D", "Ctrl+Alt+P", "F9"]

MOD_KEY_EVENT_MAP = {
    "Alt_L": "lalt",
    "Alt_R": "ralt",
    "Control_L": "lctrl",
    "Control_R": "rctrl",
    "Shift_L": "lshift",
    "Shift_R": "rshift",
}

KEYSYM_SHORTCUT_MAP = {
    "Escape": "Esc",
    "Return": "Enter",
    "space": "Space",
    "Tab": "Tab",
    "BackSpace": "Backspace",
}

MOD_KEY_LABELS = {value: label for label, value in MOD_KEY_PRESETS.items()}


def shortcut_display_value(action, value):
    if action == "release_mouse":
        return MOD_KEY_LABELS.get(normalize_mod_key(value), str(value or "auto"))
    return str(value or "")


def shortcut_raw_value(action, value):
    if action == "release_mouse":
        return MOD_KEY_PRESETS.get(value, normalize_mod_key(value))
    return value


def shortcut_event_value(event, action):
    keysym = str(getattr(event, "keysym", "") or "")
    if action == "release_mouse":
        return MOD_KEY_EVENT_MAP.get(keysym, "")

    base = KEYSYM_SHORTCUT_MAP.get(keysym, keysym)
    if re.fullmatch(r"[a-z]", base):
        base = base.upper()
    if base in ("Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R", "Meta_L", "Meta_R"):
        return ""
    if re.fullmatch(r"F([1-9]|1[0-2])", base, re.IGNORECASE):
        base = base.upper()
    elif len(base) == 1 and base.isalnum():
        base = base.upper()

    state = int(getattr(event, "state", 0) or 0)
    modifiers = []
    if state & 0x0004:
        modifiers.append("Ctrl")
    if state & 0x0001:
        modifiers.append("Shift")
    if state & 0x0008 or state & 0x20000:
        modifiers.append("Alt")
    if state & 0x0040:
        modifiers.append("Win")

    if base in ("Ctrl", "Shift", "Alt", "Win"):
        return ""
    return "+".join(modifiers + [base])


def save_shortcut_value(action, value):
    raw = shortcut_raw_value(action, value)
    ok, message, normalized = validate_shortcut_for_action(action, raw)
    if not ok:
        set_action_status("Atajos internos", f"Guardar {action}", message, "Atajo no guardado")
        show_toast(message, RED)
        render_page("Configuración")
        return False

    shortcuts = SHORTCUT_STORE.load()
    duplicate = None
    if action != "release_mouse":
        for existing_action, existing_value in shortcuts.items():
            if existing_action != action and existing_action != "release_mouse" and existing_value == normalized:
                duplicate = SHORTCUT_ACTIONS.get(existing_action, existing_action)
                break

    shortcuts[action] = normalized
    saved = SHORTCUT_STORE.save(shortcuts)
    app_state["shortcuts"] = saved
    if action == "release_mouse":
        sync_selected_profile_mod_key(normalized)

    status = f"{SHORTCUT_ACTIONS.get(action, action)}: {shortcut_display_value(action, normalized)}"
    if duplicate:
        status += f" (tambien usado por {duplicate})"

    set_action_status("Atajos internos", "Guardar atajo", "--" if not duplicate else status, status)
    show_toast("Atajo guardado", YELLOW if duplicate else GREEN)
    render_page("Configuración")
    return True


def restore_default_shortcuts():
    confirmed = messagebox.askyesno(
        "DaniVex",
        "Restaurar los atajos internos base de DaniVex?\n\nNo se borran perfiles.",
        parent=app,
    )
    if not confirmed:
        show_toast("Restauracion cancelada", YELLOW)
        render_page("Configuración")
        return

    saved = SHORTCUT_STORE.save(SHORTCUT_STORE.defaults())
    app_state["shortcuts"] = saved
    sync_selected_profile_mod_key(saved.get("release_mouse", "lalt"))
    set_action_status("Atajos internos", "Restaurar atajos", "--", "Atajos base restaurados")
    show_toast("Atajos restaurados", GREEN)
    render_page("Configuración")


def toggle_app_fullscreen():
    enabled = not bool(app_state.get("app_fullscreen", False))
    app_state["app_fullscreen"] = enabled
    try:
        app.attributes("-fullscreen", enabled)
    except Exception:
        pass
    set_action_status("Atajos internos", "Pantalla completa", "--", "Pantalla completa activada" if enabled else "Pantalla completa desactivada")
    show_toast("Pantalla completa" if enabled else "Ventana normal", PRIMARY)


def cycle_quick_profile():
    names = visible_profile_names()
    if not names:
        return

    selected = app_state.get("profile_editor_selected") or active_profile_name()
    try:
        index = names.index(safe_profile_name(selected))
    except ValueError:
        index = -1

    next_name = names[(index + 1) % len(names)]
    app_state["profile_editor_selected"] = next_name
    set_action_status("Atajos internos", "Cambiar perfil rapido", "--", f"Perfil seleccionado: {display_profile_name(next_name)}")
    show_toast(f"Perfil: {display_profile_name(next_name)}", PRIMARY)
    render_page(current_page)


def handle_internal_shortcut(event):
    if app_state.get("shortcut_capture_action"):
        return

    try:
        widget_class = str(event.widget.winfo_class())
    except Exception:
        widget_class = ""
    if widget_class in ("Entry", "Text", "TEntry"):
        return

    event_value = shortcut_event_value(event, "")
    if not event_value:
        return

    shortcuts = app_state.get("shortcuts") or SHORTCUT_STORE.load()
    matched_action = None
    for action, value in shortcuts.items():
        if action == "release_mouse":
            continue
        ok, _, normalized = validate_shortcut_for_action(action, value)
        if ok and normalized == event_value:
            matched_action = action
            break

    if not matched_action:
        return

    if matched_action == "toggle_hud":
        toggle_overlay()
    elif matched_action == "fullscreen":
        toggle_app_fullscreen()
    elif matched_action == "stop_session":
        disable_mobilador()
    elif matched_action == "open_diagnostics":
        set_action_status("Atajos internos", "Abrir diagnostico", "--", "Configuración abierta")
        render_page("Configuración")
    elif matched_action == "restart_adb":
        repair_adb()
    elif matched_action == "quick_profile":
        cycle_quick_profile()


def sync_selected_profile_mod_key(mod_key):
    selected = app_state.get("profile_editor_selected")
    if not selected:
        return

    profiles = PROFILE_STORE.load()
    resolved = safe_profile_name(selected)
    if resolved not in profiles:
        return

    profile = PROFILE_STORE.get_profile_for_edit(resolved)
    controls = profile_section_data(profile, "controls")
    controls["mod_key"] = normalize_mod_key(mod_key)
    profile["controls"] = controls
    PROFILE_STORE.save_profile(resolved, profile)


PROFILE_TEMPLATE_PRESETS = {
    "Gaming": {
        "description": "Perfil DaniVex para jugar con baja latencia.",
        "icon": "gamepad",
        "color": "#E11D48",
        "fps": 60,
        "bitrate": "4M",
        "max_size": 1280,
        "audio": True,
        "video": True,
        "low_latency": True,
        "keyboard": "uhid",
        "mouse": "uhid",
    },
    "Streaming OBS/TikTok": {
        "description": "Perfil estable para directos y captura en OBS/TikTok.",
        "icon": "broadcast",
        "color": "#8B5CF6",
        "fps": 60,
        "bitrate": "6M",
        "max_size": 1280,
        "audio": True,
        "video": True,
        "low_latency": False,
        "keyboard": "sdk",
        "mouse": "sdk",
    },
    "Control sin video": {
        "description": "Control ligero sin enviar video ni audio.",
        "icon": "mouse",
        "color": "#22C55E",
        "fps": 0,
        "bitrate": "0",
        "max_size": 0,
        "audio": False,
        "video": False,
        "low_latency": True,
        "keyboard": "uhid",
        "mouse": "uhid",
    },
    "Productividad": {
        "description": "Perfil equilibrado para apps, ventanas y control diario.",
        "icon": "desktop",
        "color": "#14B8A6",
        "fps": 45,
        "bitrate": "3M",
        "max_size": 1280,
        "audio": True,
        "video": True,
        "low_latency": False,
        "keyboard": "sdk",
        "mouse": "sdk",
    },
    "Bajo consumo": {
        "description": "Perfil ligero para menor carga y sesiones largas.",
        "icon": "leaf",
        "color": "#F59E0B",
        "fps": 30,
        "bitrate": "1M",
        "max_size": 720,
        "audio": False,
        "video": True,
        "low_latency": True,
        "keyboard": "sdk",
        "mouse": "sdk",
    },
    "Personalizado": {
        "description": "Perfil base para ajustar a tu gusto.",
        "icon": "sliders",
        "color": "#0A84FF",
        "fps": 60,
        "bitrate": "3M",
        "max_size": 1280,
        "audio": True,
        "video": True,
        "low_latency": False,
        "keyboard": "uhid",
        "mouse": "uhid",
    },
}


def unique_profile_name(base_name, profiles):
    base = str(base_name or "Perfil Personalizado").strip() or "Perfil Personalizado"
    if base not in profiles:
        return base

    index = 2
    while f"{base} {index}" in profiles:
        index += 1
    return f"{base} {index}"


def build_profile_template(kind, name):
    preset = PROFILE_TEMPLATE_PRESETS.get(kind, PROFILE_TEMPLATE_PRESETS["Personalizado"])
    fps = int(preset["fps"])
    max_size = int(preset["max_size"])
    audio_enabled = bool(preset["audio"])
    video_enabled = bool(preset["video"])
    audio_bitrate = "0" if not audio_enabled else "128K"
    resolution = "sin video" if not video_enabled else f"{max_size}p"

    return {
        "schema_version": 2,
        "id": name,
        "name": name,
        "display_name": name,
        "description": preset["description"],
        "icon": preset["icon"],
        "color": preset["color"],
        "favorite": False,
        "fps": fps,
        "bitrate": preset["bitrate"],
        "max_size": max_size,
        "resolution": resolution,
        "audio_enabled": audio_enabled,
        "video_enabled": video_enabled,
        "audio_bit_rate": audio_bitrate,
        "low_latency": bool(preset["low_latency"]),
        "extra_args": [],
        "compatibility": ["Legacy", "Modern"],
        "video": {
            "enabled": video_enabled,
            "fps": fps,
            "bitrate": preset["bitrate"],
            "codec": "auto",
            "encoder": "auto",
            "max_size": max_size,
            "resolution": resolution,
            "buffer": "0" if preset["low_latency"] and video_enabled else "auto",
            "low_latency": bool(preset["low_latency"]),
        },
        "audio": {
            "enabled": audio_enabled,
            "bitrate": audio_bitrate,
            "codec": "auto",
            "buffer": "50" if preset["low_latency"] and audio_enabled else "auto",
            "duplicate": False,
        },
        "screen": {
            "fullscreen": False,
            "resolution": resolution,
            "max_size": max_size,
            "crop": "",
            "dpi": "",
            "window_width": "",
            "window_height": "",
        },
        "controls": {
            "keyboard": preset["keyboard"],
            "mouse": preset["mouse"],
            "uhid": preset["keyboard"] == "uhid" or preset["mouse"] == "uhid",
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


def create_profile_from_wizard(kind, name):
    profiles = PROFILE_STORE.load()
    final_name = unique_profile_name(name, profiles)
    profile = build_profile_template(kind, final_name)
    PROFILE_STORE.save_profile(final_name, profile)
    app_state["profile_editor_selected"] = final_name
    set_action_status("Perfiles", "Nuevo Perfil", "--", f"Perfil creado: {final_name}")
    write_technical_log("Profile wizard created", [kind, final_name])
    show_toast("Perfil creado", GREEN)
    render_page("Perfiles")


def open_new_profile_wizard():
    wizard = ctk.CTkToplevel(app)
    wizard.title("Nuevo Perfil DaniVex")
    wizard.geometry("520x360")
    wizard.transient(app)
    wizard.grab_set()
    wizard.configure(fg_color=ROOT_BG)

    frame = panel_frame(wizard)
    frame.pack(fill="both", expand=True, padx=18, pady=18)
    ctk.CTkLabel(frame, text="Nuevo Perfil", text_color=TEXT, font=("Segoe UI Semibold", 22)).pack(anchor="w", padx=22, pady=(22, 4))
    ctk.CTkLabel(
        frame,
        text="Elige una base simple. Luego podras ajustar todo desde Modo Avanzado.",
        text_color=SUBTEXT,
        font=("Segoe UI", 12),
        wraplength=440,
        justify="left",
    ).pack(anchor="w", padx=22, pady=(0, 8))

    kind_var = StringVar(value="Gaming")
    name_entry = ctk.CTkEntry(
        frame,
        height=BUTTON_HEIGHT,
        corner_radius=BUTTON_RADIUS,
        fg_color=CARD,
        border_color=BORDER,
        border_width=BORDER_WIDTH,
        text_color=TEXT,
    )
    name_entry.insert(0, "Gaming DaniVex")

    def update_name(choice):
        suggestions = {
            "Gaming": "Gaming DaniVex",
            "Streaming OBS/TikTok": "Stream DaniVex",
            "Control sin video": "Control DaniVex",
            "Productividad": "Productividad DaniVex",
            "Bajo consumo": "Bajo Consumo DaniVex",
            "Personalizado": "Perfil DaniVex",
        }
        name_entry.delete(0, "end")
        name_entry.insert(0, suggestions.get(choice, "Perfil DaniVex"))

    ctk.CTkLabel(frame, text="Tipo", text_color=TEXT, font=("Segoe UI Semibold", 12)).pack(anchor="w", padx=22)
    ctk.CTkOptionMenu(
        frame,
        values=list(PROFILE_TEMPLATE_PRESETS.keys()),
        variable=kind_var,
        command=update_name,
        fg_color=CARD,
        button_color=PRIMARY,
        button_hover_color=PRIMARY_DARK,
        text_color=TEXT,
        height=BUTTON_HEIGHT,
    ).pack(fill="x", padx=22, pady=(4, 14))

    ctk.CTkLabel(frame, text="Nombre", text_color=TEXT, font=("Segoe UI Semibold", 12)).pack(anchor="w", padx=22)
    name_entry.pack(fill="x", padx=22, pady=(4, 18))

    buttons = ctk.CTkFrame(frame, fg_color="transparent")
    buttons.pack(fill="x", padx=22, pady=(0, 22))
    buttons.grid_columnconfigure((0, 1), weight=1)

    def create_and_close():
        name = name_entry.get().strip()
        if not name:
            show_toast("Escribe un nombre", RED)
            return
        wizard.destroy()
        create_profile_from_wizard(kind_var.get(), name)

    action_button(buttons, "Crear perfil", create_and_close).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Cancelar", wizard.destroy, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=(6, 0))


def toggle_selected_profile_favorite():
    selected = app_state.get("profile_editor_selected") or active_profile_name()
    profiles = PROFILE_STORE.load()
    resolved = safe_profile_name(selected)

    if resolved not in profiles:
        show_toast("Perfil no encontrado", RED)
        render_page("Perfiles")
        return

    profile = PROFILE_STORE.get_profile_for_edit(resolved)
    profile["favorite"] = not bool(profile.get("favorite", False))
    profiles[resolved] = profile
    PROFILE_STORE.save(profiles)
    status = "Perfil marcado como favorito" if profile["favorite"] else "Perfil quitado de favoritos"
    set_action_status("Perfiles", "Favorito", "--", status)
    show_toast(status, GREEN if profile["favorite"] else YELLOW)
    render_page("Perfiles")

def validate_profile_fields(profile):
    errors = []
    warnings = []

    name = str(profile.get("name") or "").strip()
    if not name:
        errors.append("El nombre del perfil no puede estar vacío.")

    fps = parse_int_field(profile.get("fps"), -1)
    if fps < 0 or fps > 240:
        errors.append("FPS debe ser un número entre 0 y 240.")

    max_size = parse_int_field(profile.get("max_size"), -1)
    if max_size < 0 or max_size > 4096:
        errors.append("Max-size debe estar entre 0 y 4096.")
    elif max_size not in (0,) and max_size < 240:
        errors.append("Max-size debe ser 0 o un valor mínimo razonable de 240.")

    bitrate = normalize_bitrate(profile.get("bitrate"))
    if not bitrate:
        errors.append("Bitrate debe tener formato como 1M, 800K o 0.")
    else:
        profile["bitrate"] = bitrate

    audio_bitrate = normalize_bitrate(profile.get("audio_bit_rate"))
    if profile.get("audio_enabled") and not audio_bitrate:
        errors.append("Audio bitrate debe tener formato como 96K, 128K o 0.")
    elif audio_bitrate:
        profile["audio_bit_rate"] = audio_bitrate

    compatibility = profile.get("compatibility", [])
    if not compatibility:
        errors.append("Selecciona al menos una compatibilidad: Legacy o Modern.")

    if not profile.get("video_enabled") and fps != 0:
        warnings.append("Video desactivado: se recomienda FPS 0 para Control sin video.")
    if not profile.get("audio_enabled") and profile.get("audio_bit_rate") not in ("0", "", None):
        warnings.append("Audio desactivado: el audio bitrate se ignorará.")

    unsupported = legacy_unsupported_args(profile.get("extra_args", []))
    if "Legacy" in compatibility and unsupported:
        warnings.append("Legacy podría ignorar estos argumentos: " + ", ".join(unsupported))

    return errors, warnings

def save_profile_from_editor(selected_name, profile):
    errors, warnings = validate_profile_fields(profile)

    if errors:
        set_action_status(
            profile="Editor de perfiles",
            command="Guardar perfil",
            error=" ".join(errors),
            status="No se guardó el perfil",
        )
        show_toast("Corrige los campos del perfil", RED)
        render_page("Perfiles y Logs")
        return

    saved_name = PROFILE_STORE.save_profile(selected_name, profile)
    app_state["profile_editor_selected"] = saved_name

    message = "Perfil guardado"
    if warnings:
        message += " con aviso"

    set_action_status(
        profile=saved_name,
        command="Guardar perfil JSON",
        error=" ".join(warnings) if warnings else "--",
        status=message,
    )
    write_technical_log("Profile saved", [saved_name] + warnings)
    show_toast(message, YELLOW if warnings else GREEN)
    render_page(current_page)

def restore_default_profiles():
    PROFILE_STORE.restore_defaults()
    app_state["profile_editor_selected"] = "Jugar Competitivo"
    set_action_status(
        profile="Perfiles base",
        command="Restaurar perfiles base",
        error="--",
        status="Perfiles base restaurados",
    )
    write_technical_log("Profiles restored", [PROFILE_STORE.file_path])
    show_toast("Perfiles base restaurados", GREEN)
    render_page(current_page)

def confirm_restore_default_profiles():
    confirmed = messagebox.askyesno(
        "DaniVex",
        "Esto reemplazara tus perfiles actuales por los perfiles base de DaniVex.\n\nQuieres continuar?",
        parent=app,
    )
    if not confirmed:
        set_action_status(
            profile="Perfiles base",
            command="Restaurar perfiles base",
            error="--",
            status="Restauracion cancelada",
        )
        show_toast("Restauracion cancelada", YELLOW)
        render_page(current_page)
        return

    restore_default_profiles()

def coerce_profile_bool(value, fallback=False):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        token = value.strip().lower()
        if token in ("1", "true", "si", "yes", "on", "activo"):
            return True
        if token in ("0", "false", "no", "off", "inactivo"):
            return False
    if value is None:
        return fallback
    return bool(value)

def normalize_profile_compatibility(value):
    raw_items = value if isinstance(value, list) else [value]
    compatibility = []
    for item in raw_items:
        token = str(item or "").strip().lower()
        if token == "legacy" and "Legacy" not in compatibility:
            compatibility.append("Legacy")
        elif token == "modern" and "Modern" not in compatibility:
            compatibility.append("Modern")

    return compatibility

def extra_args_to_text(value):
    if isinstance(value, list):
        return " ".join(str(item) for item in value)
    return str(value or "")

def extract_profiles_from_json(data):
    if isinstance(data, dict) and isinstance(data.get("profiles"), dict):
        return data["profiles"]
    if isinstance(data, dict) and all(isinstance(value, dict) for value in data.values()):
        return data
    return None

def validate_imported_profiles(data):
    raw_profiles = extract_profiles_from_json(data)
    if not raw_profiles:
        return {}, ["El archivo no contiene perfiles validos. Usa un JSON exportado por DaniVex."], []

    profiles = {}
    errors = []
    warnings = []

    for raw_name, raw_profile in raw_profiles.items():
        if not isinstance(raw_profile, dict):
            errors.append(f"{raw_name}: el perfil debe ser un objeto JSON.")
            continue

        profile = dict(raw_profile)
        name = str(profile.get("name") or raw_name or "").strip()
        if not name:
            errors.append(f"{raw_name}: el nombre del perfil no puede estar vacio.")
            continue
        if name in profiles:
            errors.append(f"{name}: perfil duplicado en el archivo importado.")
            continue

        extra_args, extra_errors = parse_extra_args(extra_args_to_text(profile.get("extra_args", [])))
        if extra_errors:
            errors.extend(f"{name}: {error}" for error in extra_errors)

        compatibility = normalize_profile_compatibility(profile.get("compatibility", ["Legacy", "Modern"]))

        profile["name"] = name
        profile["description"] = str(profile.get("description") or "")
        profile["fps"] = parse_int_field(profile.get("fps"), -1)
        profile["max_size"] = parse_int_field(profile.get("max_size"), -1)
        profile["resolution"] = str(profile.get("resolution") or "")
        profile["audio_enabled"] = coerce_profile_bool(profile.get("audio_enabled"), True)
        profile["video_enabled"] = coerce_profile_bool(profile.get("video_enabled"), True)
        profile["low_latency"] = coerce_profile_bool(profile.get("low_latency"), False)
        profile["audio_bit_rate"] = str(profile.get("audio_bit_rate") or "")
        profile["bitrate"] = str(profile.get("bitrate") or "")
        profile["extra_args"] = extra_args
        profile["compatibility"] = compatibility

        field_errors, field_warnings = validate_profile_fields(profile)
        errors.extend(f"{name}: {error}" for error in field_errors)
        warnings.extend(f"{name}: {warning}" for warning in field_warnings)
        profiles[name] = profile

    if not profiles:
        errors.append("No se encontro ningun perfil util para importar.")

    return profiles, errors, warnings

def backup_profiles_before_import():
    os.makedirs(PROFILE_STORE.profiles_path, exist_ok=True)
    if not os.path.exists(PROFILE_STORE.file_path):
        PROFILE_STORE.ensure_defaults()

    if not os.path.exists(PROFILE_STORE.file_path):
        return ""

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_path = os.path.join(PROFILE_STORE.profiles_path, f"profiles-backup-import-{stamp}.json")
    shutil.copy2(PROFILE_STORE.file_path, backup_path)
    return backup_path

def export_profiles():
    initial_file = f"DaniVex-profiles-{APP_EDITION}-{time.strftime('%Y%m%d-%H%M%S')}.dvx"
    path = filedialog.asksaveasfilename(
        parent=app,
        title="Exportar perfiles DaniVex",
        defaultextension=".dvx",
        initialfile=initial_file,
        filetypes=[("DaniVex Profile Bundle", "*.dvx"), ("JSON", "*.json")],
    )
    if not path:
        return

    payload = {
        "app": "DaniVex",
        "edition": APP_EDITION,
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "profiles": PROFILE_STORE.load(),
    }

    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
        set_action_status("Perfiles", f"Exportar {path}", "--", "Perfiles exportados")
        write_technical_log("Profiles exported", [path])
        show_toast("Perfiles exportados", GREEN)
    except Exception as exc:
        set_action_status("Perfiles", f"Exportar {path}", str(exc), "No se pudo exportar")
        messagebox.showerror("DaniVex", f"No se pudo exportar el archivo:\n{exc}", parent=app)
        show_toast("No se pudo exportar", RED)

    render_page("Perfiles y Logs")

def import_profiles():
    path = filedialog.askopenfilename(
        parent=app,
        title="Importar perfiles DaniVex",
        filetypes=[("DaniVex Profile Bundle", "*.dvx"), ("JSON", "*.json")],
    )
    if not path:
        return

    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as exc:
        set_action_status("Perfiles", f"Importar {path}", str(exc), "JSON invalido")
        messagebox.showerror("DaniVex", f"El archivo no es un JSON valido:\n{exc}", parent=app)
        show_toast("JSON invalido", RED)
        render_page(current_page)
        return

    profiles, errors, warnings = validate_imported_profiles(data)
    if errors:
        preview = "\n".join(errors[:8])
        if len(errors) > 8:
            preview += f"\n... y {len(errors) - 8} errores mas."
        set_action_status("Perfiles", f"Importar {path}", preview, "Importacion bloqueada")
        messagebox.showerror("DaniVex", f"No se importaron perfiles:\n\n{preview}", parent=app)
        show_toast("Importacion bloqueada", RED)
        render_page(current_page)
        return

    warning_preview = "\n".join(warnings[:5])
    confirmation = (
        f"Se importaran {len(profiles)} perfiles y se sobrescribiran los perfiles actuales.\n"
        "DaniVex creara un backup automatico antes de aplicar el cambio.\n\n"
        "Quieres continuar?"
    )
    if warning_preview:
        confirmation += f"\n\nAvisos:\n{warning_preview}"

    confirmed = messagebox.askyesno("DaniVex", confirmation, parent=app)
    if not confirmed:
        set_action_status("Perfiles", f"Importar {path}", "--", "Importacion cancelada")
        show_toast("Importacion cancelada", YELLOW)
        render_page(current_page)
        return

    try:
        backup_path = backup_profiles_before_import()
        PROFILE_STORE.save(profiles)
        app_state["profile_editor_selected"] = next(iter(profiles.keys()))
        status = f"Importados {len(profiles)} perfiles"
        set_action_status("Perfiles", f"Importar {path}", "--", status)
        write_technical_log("Profiles imported", [path, f"backup={backup_path}", status] + warnings)
        show_toast(status, GREEN)
    except Exception as exc:
        set_action_status("Perfiles", f"Importar {path}", str(exc), "No se pudo importar")
        messagebox.showerror("DaniVex", f"No se pudo aplicar la importacion:\n{exc}", parent=app)
        show_toast("No se pudo importar", RED)

    render_page(current_page)

LOG_ERROR_KEYWORDS = ("error", "falló", "fallo", "failed", "exception", "offline", "unauthorized", "no se pudo")

def is_error_log_line(line):
    lower = line.lower()
    return any(keyword in lower for keyword in LOG_ERROR_KEYWORDS)

def filtered_log_lines(max_lines=80):
    if app_state.get("log_view_cleared"):
        return ["Vista limpiada. Los archivos de log siguen guardados en disco."]

    log_filter = app_state.get("log_filter", "Todos")
    lines = read_recent_log_lines(max_lines * 2)

    if log_filter == "Errores":
        return [line for line in lines if is_error_log_line(line)][-max_lines:]
    if log_filter == "Eventos":
        return [line for line in lines if not is_error_log_line(line)][-max_lines:]

    return lines[-max_lines:]

def set_log_filter(value):
    app_state["log_filter"] = value
    app_state["log_view_cleared"] = False
    set_action_status("Logs internos", f"Filtro {value}", "--", f"Vista: {value}")
    render_page(current_page)

def clear_log_view():
    app_state["log_view_cleared"] = True
    set_action_status("Logs internos", "Limpiar vista", "--", "Vista de logs limpiada")
    show_toast("Vista de logs limpiada", PRIMARY)
    render_page(current_page)

def copy_last_error_to_clipboard():
    errors = recent_error_lines(1)
    fallback = app_state.get("last_error", "--")
    text = errors[-1] if errors else fallback

    if not text or text == "--":
        show_toast("No hay errores recientes", YELLOW)
        set_action_status("Logs internos", "Copiar ultimo error", "--", "Sin errores recientes")
        render_page(current_page)
        return

    try:
        app.clipboard_clear()
        app.clipboard_append(text)
        set_action_status("Logs internos", "Copiar ultimo error", "--", "Ultimo error copiado")
        show_toast("Ultimo error copiado", GREEN)
    except Exception as exc:
        set_action_status("Logs internos", "Copiar ultimo error", str(exc), "No se pudo copiar")
        show_toast("No se pudo copiar", RED)
    render_page(current_page)

def get_log_files():
    if not os.path.isdir(LOGS_PATH):
        return []

    files = []
    for name in os.listdir(LOGS_PATH):
        if not name.lower().endswith(".log"):
            continue
        path = os.path.join(LOGS_PATH, name)
        if os.path.isfile(path):
            files.append(path)

    files.sort(key=lambda item: os.path.getmtime(item), reverse=True)
    return files

def read_recent_log_lines(max_lines=80):
    lines = []
    for path in get_log_files()[:5]:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                content = handle.read().splitlines()
            for line in content[-max_lines:]:
                lines.append(f"{os.path.basename(path)} | {line}")
        except OSError:
            pass

    return lines[-max_lines:]

def recent_error_lines(max_lines=20):
    return [
        line for line in read_recent_log_lines(140)
        if is_error_log_line(line)
    ][-max_lines:]

def open_logs_folder():
    try:
        os.makedirs(LOGS_PATH, exist_ok=True)
        if platform.system().lower() == "windows":
            os.startfile(LOGS_PATH)
        else:
            subprocess.Popen(["explorer", LOGS_PATH], creationflags=create_no_window_flags())
        set_action_status("Logs internos", f"Abrir {LOGS_PATH}", "--", "Carpeta de logs abierta")
        show_toast("Carpeta de logs abierta", PRIMARY)
    except Exception as exc:
        set_action_status("Logs internos", f"Abrir {LOGS_PATH}", str(exc), "No se pudo abrir logs")
        show_toast("No se pudo abrir logs", RED)
    render_page(current_page)

def copy_diagnostic_to_clipboard():
    recent_errors = recent_error_lines(10)
    payload = "\n".join([
        "DANIVEX - Diagnóstico",
        f"Edición: {APP_EDITION}",
        f"Estado: {app_state['status']}",
        f"ADB: {app_state['adb']}",
        f"Dispositivo: {app_state['device']}",
        f"Android: {app_state['android']}",
        f"Perfil: {app_state['last_profile']}",
        f"Comando: {app_state['last_command']}",
        f"Último error: {app_state['last_error']}",
        f"Diagnóstico: {app_state['diagnostic_summary']}",
        f"Sugerencia: {app_state['diagnostic_hint']}",
        f"Logs: {LOGS_PATH}",
        "Errores recientes:",
        "\n".join(recent_errors) if recent_errors else "--",
    ])

    try:
        app.clipboard_clear()
        app.clipboard_append(payload)
        set_action_status("Diagnóstico", "Copiar diagnóstico", "--", "Diagnóstico copiado")
        show_toast("Diagnóstico copiado", GREEN)
    except Exception as exc:
        set_action_status("Diagnóstico", "Copiar diagnóstico", str(exc), "No se pudo copiar")
        show_toast("No se pudo copiar diagnóstico", RED)
    render_page(current_page)

def is_valid_ipv4(ip):
    parts = str(ip or "").strip().split(".")
    if len(parts) != 4:
        return False

    for part in parts:
        if not part.isdigit():
            return False
        value = int(part)
        if value < 0 or value > 255:
            return False

    return True

def normalize_wifi_target(value):
    raw = str(value or "").strip()
    if not raw or raw == "--":
        return "", "IP vacía"

    if ":" in raw:
        ip, port = raw.rsplit(":", 1)
    else:
        ip, port = raw, "5555"

    ip = ip.strip()
    port = port.strip()

    if not is_valid_ipv4(ip):
        return "", "IP inválida"
    if not port.isdigit() or not (1 <= int(port) <= 65535):
        return "", "Puerto inválido"

    return f"{ip}:{port}", ""

def adb_devices_summary(devices):
    if not devices:
        return "Sin dispositivos"
    return ", ".join(f"{item.get('serial', '?')}={item.get('state', '?')}" for item in devices)

def update_wifi_status(status, error="--", command=None):
    app_state["wifi_status"] = status
    set_action_status(
        profile="WiFi Guiado",
        command=command or app_state.get("last_command", "--"),
        error=error,
        status=status,
    )

def get_usb_ready_device():
    devices = ADB_SERVICE.devices()

    for state in ("unauthorized", "offline"):
        for device in devices:
            serial = device.get("serial", "")
            if ":" not in serial and device.get("state") == state:
                return device, devices

    for device in devices:
        serial = device.get("serial", "")
        if ":" not in serial and device.get("state") == "device":
            return device, devices

    return None, devices

def prepare_wifi_guided():
    command = "adb tcpip 5555"

    if not adb_exists():
        update_wifi_status("No se encontró adb.exe", "Revisa resources/platform-tools/adb.exe", command)
        show_toast("No se encontró adb.exe", RED)
        render_page(current_page)
        return

    try:
        device, devices = get_usb_ready_device()

        if not device:
            update_wifi_status("Conecta el móvil por USB primero", "No hay dispositivo USB listo", command)
            write_technical_log("WiFi prepare failed", [adb_devices_summary(devices)])
            show_toast("Conecta el móvil por USB primero", YELLOW)
            render_page(current_page)
            return

        serial = device.get("serial", "")
        state = device.get("state", "")

        if state == "unauthorized":
            update_wifi_status("Esperando autorización ADB", "Acepta Depuración USB en el móvil", command)
            write_technical_log("WiFi prepare unauthorized", [adb_devices_summary(devices)])
            show_toast("Autoriza depuración USB en el móvil", YELLOW)
            render_page(current_page)
            return

        if state == "offline":
            update_wifi_status("Dispositivo offline", "Reconecta USB o usa Reparar ADB", command)
            write_technical_log("WiFi prepare offline", [adb_devices_summary(devices)])
            show_toast("ADB offline, intenta reparar", YELLOW)
            render_page(current_page)
            return

        ip = ADB_SERVICE.android_ip(serial)
        result = ADB_SERVICE.tcpip(5555, serial=serial)
        output = (result.stdout or "").strip()

        app_state["wifi_ip"] = ip or "--"
        app_state["wifi_target"] = f"{ip}:5555" if ip else "--"

        if result.returncode == 0:
            if ip:
                status = "TCP/IP listo. Conecta por IP:5555"
                error = "--"
            else:
                status = "No se pudo detectar IP automáticamente. Escríbela manualmente desde Ajustes > WiFi del teléfono."
                error = "TCP/IP 5555 activado; escribe la IP manualmente"
            update_wifi_status(status, error, f"adb -s {serial} tcpip 5555")
            write_technical_log("WiFi prepare OK", [f"serial={serial}", f"ip={ip or 'not-detected'}", output])
            show_toast("WiFi preparado", GREEN)
        else:
            update_wifi_status("No se pudo activar TCP/IP", output or "adb tcpip falló", f"adb -s {serial} tcpip 5555")
            write_technical_log("WiFi prepare failed", [f"serial={serial}", output])
            show_toast("No se pudo preparar WiFi", RED)

    except Exception as exc:
        update_wifi_status("Falló preparación WiFi", str(exc), command)
        write_technical_log("WiFi prepare exception", [str(exc)])
        show_toast("Falló preparación WiFi", RED)

    render_page(current_page)

def connect_wifi_guided(target_value=None):
    target, error = normalize_wifi_target(target_value or app_state.get("wifi_target") or app_state.get("wifi_ip"))
    command = f"adb connect {target or target_value or app_state.get('wifi_ip', '--')}"

    if not adb_exists():
        update_wifi_status("No se encontró adb.exe", "Revisa resources/platform-tools/adb.exe", command)
        show_toast("No se encontró adb.exe", RED)
        render_page(current_page)
        return

    if error:
        update_wifi_status(error, "Escribe una IP tipo 192.168.1.50 o 192.168.1.50:5555", command)
        show_toast(error, RED)
        render_page(current_page)
        return

    try:
        result = ADB_SERVICE.connect(target)
        output = (result.stdout or "").strip()
        time.sleep(0.5)
        devices = ADB_SERVICE.devices()
        target_state = ""

        for device in devices:
            if device.get("serial") == target:
                target_state = device.get("state", "")
                break

        app_state["wifi_target"] = target
        app_state["wifi_ip"] = target.split(":", 1)[0]

        if target_state == "device" or "connected to" in output.lower() or "already connected" in output.lower():
            app_state["adb"] = "Conectado por WiFi"
            app_state["status"] = "ON"
            update_wifi_status("Conectado por WiFi", "--", f"adb connect {target}")
            show_toast("WiFi conectado", GREEN)
        elif target_state == "unauthorized":
            update_wifi_status("Esperando autorización ADB", "Acepta el permiso en el móvil", f"adb connect {target}")
            show_toast("Autoriza ADB en el móvil", YELLOW)
        elif target_state == "offline":
            update_wifi_status("WiFi offline", "Reconecta USB, repara ADB o repite preparación", f"adb connect {target}")
            show_toast("WiFi offline", YELLOW)
        else:
            update_wifi_status("No se pudo conectar por WiFi", output or "Sin respuesta de adb connect", f"adb connect {target}")
            show_toast("No se pudo conectar por WiFi", RED)

        write_technical_log("WiFi connect", [f"target={target}", output, adb_devices_summary(devices)])

    except Exception as exc:
        update_wifi_status("Falló conexión WiFi", str(exc), command)
        write_technical_log("WiFi connect exception", [str(exc)])
        show_toast("Falló conexión WiFi", RED)

    render_page(current_page)

def return_to_usb_mode():
    command = "adb usb"

    if not adb_exists():
        set_action_status(
            profile="Volver a USB",
            command=command,
            error="No se encontró adb.exe",
            status="No se pudo volver a USB",
        )
        app_state["wifi_status"] = "No se encontró adb.exe"
        show_toast("No se encontró adb.exe", RED)
        render_page(current_page)
        return

    try:
        devices = ADB_SERVICE.devices()
        target = app_state.get("wifi_target")
        device = None

        for item in devices:
            if item.get("serial") == target:
                device = item
                break

        if device is None:
            device = ADB_SERVICE.first_device(state="device", prefer_usb=False)

        serial = device.get("serial") if device else None
        result = ADB_SERVICE.usb(serial=serial)
        output = (result.stdout or "").strip()

        if target and ":" in target:
            try:
                ADB_SERVICE.disconnect(target)
            except Exception:
                pass

        app_state["wifi_status"] = "Modo USB solicitado. Reconecta el cable si hace falta"
        app_state["wifi_target"] = "--"
        set_action_status(
            profile="Volver a USB",
            command=f"adb -s {serial} usb" if serial else command,
            error="--" if result.returncode == 0 else output,
            status=app_state["wifi_status"],
        )
        write_technical_log("WiFi return USB", [f"serial={serial}", output])
        show_toast("Modo USB solicitado", PRIMARY)

    except Exception as exc:
        set_action_status(
            profile="Volver a USB",
            command=command,
            error=str(exc),
            status="No se pudo volver a USB",
        )
        app_state["wifi_status"] = "No se pudo volver a USB"
        write_technical_log("WiFi return USB exception", [str(exc)])
        show_toast("No se pudo volver a USB", RED)

    render_page(current_page)

def close_scrcpy_log_handle():
    global scrcpy_log_handle

    SCRCPY_SERVICE.close_log_handle()
    scrcpy_log_handle = SCRCPY_SERVICE.log_handle

def stop_process_tree(process, timeout=3):
    core_stop_process_tree(process, timeout=timeout)

def stop_scrcpy_process():
    global scrcpy_process
    global scrcpy_log_handle

    with SCRCPY_PROCESS_LOCK:
        SCRCPY_SERVICE.process = scrcpy_process
        SCRCPY_SERVICE.log_handle = scrcpy_log_handle
        SCRCPY_SERVICE.stop()
        scrcpy_process = None
        scrcpy_log_handle = SCRCPY_SERVICE.log_handle

def start_mode(mode):
    global last_recommendation
    global overlay_mode_fps
    global scrcpy_process
    global scrcpy_log_handle
    global last_valid_fps_value
    global hud_mode

    profile_name = get_profile_display_name(mode)
    command_summary = get_scrcpy_command_summary(mode)
    video_enabled = get_profile_video_enabled(mode)
    profile_for_run = active_profile_data(mode)
    hud_settings = active_hud_settings(profile_for_run)
    hud_enabled = coerce_profile_bool(hud_settings.get("enabled"), True)
    hud_mode = str(hud_settings.get("mode") or "compact").strip().lower()
    if hud_mode not in ("compact", "expanded"):
        hud_mode = "compact"

    if not os.path.exists(SCRCPY_EXE):
        set_action_status(
            profile=profile_name,
            command=command_summary,
            error="No se encontró scrcpy.exe en resources/scrcpy",
            status=f"Error iniciando {profile_name}",
        )
        show_toast("No se encontró scrcpy.exe en resources/scrcpy", RED)
        render_page(current_page)
        return

    last_recommendation = mode
    overlay_mode_fps = mode_to_fps(mode)
    last_valid_fps_value = overlay_mode_fps

    app_state["active_mode"] = mode
    app_state["last_optimization"] = time.strftime("%H:%M:%S")
    app_state["android_fps"] = f"{overlay_mode_fps} FPS" if video_enabled else "Sin video"
    app_state["overlay"] = "HUD DaniVex activo al iniciar" if hud_enabled else "HUD desactivado por perfil"
    set_action_status(
        profile=profile_name,
        command=command_summary,
        error="--",
        status=f"Preparando {profile_name}",
    )

    try:
        with SCRCPY_PROCESS_LOCK:
            if scrcpy_process is not None and scrcpy_process.poll() is None:
                stop_scrcpy_process()

            SCRCPY_SERVICE.process = scrcpy_process
            SCRCPY_SERVICE.log_handle = scrcpy_log_handle
            scrcpy_process = SCRCPY_SERVICE.start(mode)
            scrcpy_log_handle = SCRCPY_SERVICE.log_handle

        if hud_enabled:
            show_fps_overlay()
        else:
            close_fps_overlay()

        threading.Thread(target=monitor_scrcpy_process, args=(scrcpy_process,), daemon=True).start()
        start_discord_rpc_session(profile_name)

        set_action_status(
            profile=profile_name,
            command=command_summary,
            error="--",
            status=f"Perfil iniciado: {profile_name}",
        )
        show_toast(f"{profile_name} iniciado", GREEN)
        render_page(current_page)

    except Exception as e:
        set_action_status(
            profile=profile_name,
            command=command_summary,
            error=str(e),
            status=f"Error iniciando {profile_name}",
        )
        show_toast(f"No se pudo iniciar DANIVEX: {e}", RED)
        render_page(current_page)


def monitor_scrcpy_process(process):
    try:
        process.wait()
    except Exception:
        pass

    if SCRCPY_SERVICE.process is process:
        SCRCPY_SERVICE.process = None
        close_scrcpy_log_handle()

    close_fps_overlay()
    stop_discord_rpc_session()

def start_recommended_mode():
    start_mode(last_recommendation)

def disable_mobilador():
    app_state["active_mode"] = "Sin modo activo"
    set_action_status(
        profile="Detener DaniVex",
        command="Cerrar scrcpy.exe y HUD DaniVex",
        error="--",
        status="DaniVex detenido",
    )

    stop_scrcpy_process()
    close_fps_overlay()
    stop_discord_rpc_session()
    show_toast("DaniVex detenido", YELLOW)
    render_page(current_page)

def optimize_pc():
    run_tool_bat("optimizar_pc.bat")
    app_state["pc_optimization"] = "Optimización aplicada"
    app_state["last_optimization"] = time.strftime("%H:%M:%S")
    show_toast("Optimización PC ejecutada", GREEN)
    render_page(current_page)

def clean_temp_visual():
    app_state["pc_optimization"] = "Limpieza preparada"
    app_state["last_optimization"] = time.strftime("%H:%M:%S")
    show_toast("Limpieza visual aplicada", GREEN)
    render_page(current_page)

def restore_normal():
    app_state["active_mode"] = "Sin modo activo"
    app_state["pc_optimization"] = "Normal"
    close_fps_overlay()
    show_toast("Valores normales restaurados", PRIMARY)
    render_page(current_page)

# =========================================================
# HUD DANIVEX - REALTIME
# =========================================================

def safe_profile_name(name):
    try:
        return PROFILE_STORE.resolve_profile_name(name)
    except Exception:
        return name or "Jugar Competitivo"

def display_profile_name(name):
    if name == "Stream OBS":
        return "Stream OBS/TikTok"
    return name or "--"

def display_profile_text(value):
    text = str(value or "--")
    if "Stream OBS/TikTok" in text:
        return text
    return text.replace("Stream OBS", "Stream OBS/TikTok")

FINAL_VISIBLE_BASE_PROFILES = [
    "Jugar Competitivo",
    "Stream OBS",
    "Control sin video",
    "WiFi Guiado",
    "Perfil Personalizado",
]
HIDDEN_BASE_PROFILES = {
    "Jugar Rápido",
    "Jugar Calidad",
    "Modo Suave",
    "Modo Standar",
    "Modo Ultra",
    "Modo Máximo",
    "Modo Maximo",
}

def visible_profile_names():
    names = PROFILE_STORE.profile_names()
    ordered = [name for name in FINAL_VISIBLE_BASE_PROFILES if name in names]
    custom = [
        name for name in names
        if name not in ordered and name not in HIDDEN_BASE_PROFILES
    ]
    return ordered + custom

def active_profile_name():
    candidates = [
        app_state.get("active_mode"),
        app_state.get("last_profile"),
        app_state.get("profile_editor_selected"),
        last_recommendation,
    ]

    for candidate in candidates:
        if candidate and candidate not in ("--", "Sin modo activo"):
            return safe_profile_name(candidate)

    return "Jugar Competitivo"

def active_profile_data(name=None, for_edit=False):
    profile_name = safe_profile_name(name or active_profile_name())
    try:
        if for_edit:
            return PROFILE_STORE.get_profile_for_edit(profile_name)
        return PROFILE_STORE.get_profile(profile_name)
    except Exception:
        return PROFILE_STORE.get_profile("Jugar Competitivo")

def profile_codec_label(profile):
    video = profile_section_data(profile, "video")
    audio = profile_section_data(profile, "audio")
    video_codec = str(video.get("codec") or "Auto")
    audio_codec = str(audio.get("codec") or "Auto")
    if video_codec.lower() == "auto":
        video_codec = "Auto"
    if audio_codec.lower() == "auto":
        audio_codec = "Auto"

    for arg in profile.get("extra_args", []):
        text = str(arg)
        if text.startswith("--video-codec="):
            video_codec = text.split("=", 1)[1] or "Auto"
        elif text.startswith("--audio-codec="):
            audio_codec = text.split("=", 1)[1] or "Auto"

    if not profile.get("video_enabled", True):
        video_codec = "Sin video"
    if not profile.get("audio_enabled", True):
        audio_codec = "Sin audio"

    if audio_codec == "Auto":
        return video_codec
    return f"{video_codec} / {audio_codec}"

def profile_resolution_label(profile):
    resolution = str(profile.get("resolution") or "").strip()
    max_size = int(profile.get("max_size") or 0)

    if not profile.get("video_enabled", True):
        return "Sin video"
    if resolution:
        return resolution
    if max_size > 0:
        return f"{max_size}px"
    return "Auto"

def profile_summary_values(profile):
    fps = int(profile.get("fps") or 0)
    return {
        "fps": "Sin video" if not profile.get("video_enabled", True) else f"{fps} FPS",
        "bitrate": str(profile.get("bitrate") or "Auto"),
        "resolution": profile_resolution_label(profile),
        "audio": "Activado" if profile.get("audio_enabled", True) else "Desactivado",
        "video": "Activado" if profile.get("video_enabled", True) else "Desactivado",
        "latency": "Baja" if profile.get("low_latency") else "Equilibrada",
        "codec": profile_codec_label(profile),
        "compatibility": " / ".join(profile.get("compatibility", [])) or APP_EDITION,
    }

def connection_mode_text():
    wifi_target = str(app_state.get("wifi_target") or "")
    wifi_status = str(app_state.get("wifi_status") or "")

    if wifi_status == "Conectado por WiFi" or (":" in wifi_target and wifi_target != "--"):
        app_state["connection_type"] = "WiFi"
        return "WiFi"
    if app_state.get("status") == "ON":
        app_state["connection_type"] = "USB"
        return "USB"

    app_state["connection_type"] = "Esperando"
    return "Esperando"

def session_elapsed_text():
    if not hud_session_started:
        return "00:00"

    elapsed = max(0, int(time.time() - hud_session_started))
    hours = elapsed // 3600
    minutes = (elapsed % 3600) // 60
    seconds = elapsed % 60

    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"

def refresh_hud_detail_cache(force=False):
    global hud_detail_cache
    global hud_detail_last_update

    now = time.time()
    if not force and hud_detail_cache and now - hud_detail_last_update < 5:
        return hud_detail_cache

    data = {
        "model": app_state.get("device", "--"),
        "android": app_state.get("android", "--"),
        "battery": app_state.get("android_battery", "--"),
        "resolution": app_state.get("android_resolution", "--"),
    }

    if not force:
        hud_detail_cache = data
        hud_detail_last_update = now
        return hud_detail_cache

    try:
        if adb_exists():
            device = ADB_SERVICE.first_device(state="device", prefer_usb=False)
            serial = device.get("serial") if device else None
            if serial:
                model = ADB_SERVICE.getprop("ro.product.model", serial=serial) or data["model"]
                android = ADB_SERVICE.getprop("ro.build.version.release", serial=serial) or data["android"]
                battery = ADB_SERVICE.battery_level(serial=serial) or data["battery"]
                resolution = ADB_SERVICE.screen_resolution(serial=serial) or data["resolution"]

                data.update({
                    "model": model,
                    "android": f"Android {android}" if not str(android).startswith("Android") else android,
                    "battery": battery,
                    "resolution": resolution,
                })
    except Exception as exc:
        write_technical_log("HUD details unavailable", [str(exc)])

    app_state["android_battery"] = data["battery"]
    app_state["android_resolution"] = data["resolution"]
    hud_detail_cache = data
    hud_detail_last_update = now
    return hud_detail_cache

def hud_snapshot():
    profile_name = active_profile_name()
    profile = active_profile_data(profile_name)
    summary = profile_summary_values(profile)
    details = refresh_hud_detail_cache()

    running = scrcpy_process is not None and scrcpy_process.poll() is None
    if running and app_state.get("status") == "ON":
        state = "conectado"
    elif running:
        state = "esperando"
    else:
        state = "desconectado"

    app_state["android_codec"] = summary["codec"]

    return {
        "state": state,
        "profile": display_profile_name(profile.get("name", profile_name)),
        "fps": app_state.get("android_fps", summary["fps"]),
        "bitrate": summary["bitrate"],
        "connection": connection_mode_text(),
        "model": details.get("model", "--"),
        "android": details.get("android", "--"),
        "resolution": details.get("resolution", summary["resolution"]),
        "codec": summary["codec"],
        "elapsed": session_elapsed_text(),
        "battery": details.get("battery", "--"),
        "temperature": app_state.get("android_temp", "--°"),
        "last_error": app_state.get("last_error", "--"),
    }

def hud_value(parent, key, label, value, column, row):
    block = ctk.CTkFrame(parent, fg_color=CARD_HOVER, corner_radius=0, border_width=0, border_color=BORDER)
    block.grid(row=row, column=column, sticky="ew", padx=4, pady=4)

    ctk.CTkLabel(block, text=label, text_color=MUTED, font=("Segoe UI", 10)).pack(anchor="w", padx=10, pady=(6, 0))
    value_label = ctk.CTkLabel(
        block,
        text=display_profile_text(value),
        text_color=TEXT,
        font=("Segoe UI Semibold", 12),
        anchor="w",
        justify="left",
        wraplength=178,
    )
    value_label.pack(anchor="w", padx=10, pady=(1, 6))
    hud_labels[key] = value_label
    return block

def bind_hud_drag(widget, drag_data):
    def start_drag(event):
        drag_data["x"] = event.x
        drag_data["y"] = event.y

    def do_drag(event):
        if overlay_window is None:
            return
        x = overlay_window.winfo_x() + event.x - drag_data["x"]
        y = overlay_window.winfo_y() + event.y - drag_data["y"]
        overlay_window.geometry(f"+{x}+{y}")

    widget.bind("<Button-1>", start_drag)
    widget.bind("<B1-Motion>", do_drag)

    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkButton):
            continue
        bind_hud_drag(child, drag_data)

def show_main_from_hud():
    try:
        app.deiconify()
        app.lift()
        render_page("Inicio")
    except Exception:
        pass

def set_hud_mode(mode):
    global hud_mode
    hud_mode = mode
    render_hud_contents()
    update_hud_labels()

def active_hud_settings(profile=None):
    settings = copy.deepcopy(app_state.get("hud_config") or HUD_CONFIG or {})
    try:
        profile = profile or active_profile_data(active_profile_name())
        profile_hud = profile_section_data(profile, "hud")
        if profile_hud:
            settings = copy.deepcopy(profile_hud)
            settings.update(copy.deepcopy(app_state.get("hud_config") or HUD_CONFIG or {}))
    except Exception:
        pass
    settings.setdefault("enabled", True)
    settings.setdefault("mode", "compact")
    settings["position"] = str(settings.get("position") or "top_left").replace("-", "_").strip().lower()
    if settings["position"] not in ("top_left", "top_right", "bottom_left", "bottom_right"):
        settings["position"] = "top_left"
    settings["opacity"] = normalize_opacity(settings.get("opacity")) or 0.94
    settings["size"] = str(settings.get("size") or "normal").strip().lower()
    if settings["size"] not in ("small", "normal", "large"):
        settings["size"] = "normal"
    settings["accent"] = normalize_hex_color(settings.get("accent"), PRIMARY)
    settings["metrics"] = normalize_hud_metrics(settings.get("metrics"))
    return settings

def hud_dimensions(mode, settings):
    factor = {"small": 0.88, "normal": 1.0, "large": 1.14}.get(str(settings.get("size", "normal")).lower(), 1.0)
    base_width = 390 if mode == "compact" else 430
    base_height = 238 if mode == "compact" else 526
    return round(base_width * factor), round(base_height * factor)

def hud_initial_position(position, width, height):
    try:
        screen_width = app.winfo_screenwidth()
        screen_height = app.winfo_screenheight()
    except Exception:
        screen_width = 1280
        screen_height = 720

    margin = 28
    positions = {
        "top_left": (margin, margin),
        "top_right": (max(margin, screen_width - width - margin), margin),
        "bottom_left": (margin, max(margin, screen_height - height - margin - 40)),
        "bottom_right": (
            max(margin, screen_width - width - margin),
            max(margin, screen_height - height - margin - 40),
        ),
    }
    return positions.get(str(position or "top_left").strip().lower(), positions["top_left"])

def hud_metric_items(snapshot, compact=False):
    labels = {
        "fps": "FPS",
        "bitrate": "Bitrate",
        "connection": "USB/WiFi",
        "profile": "Perfil",
        "battery": "Bateria",
        "temperature": "Temp.",
        "model": "Modelo",
        "android": "Android",
        "session": "Sesion",
    }
    values = {
        "fps": snapshot.get("fps", "--"),
        "bitrate": snapshot.get("bitrate", "--"),
        "connection": snapshot.get("connection", "--"),
        "profile": snapshot.get("profile", "--"),
        "battery": snapshot.get("battery", "--"),
        "temperature": snapshot.get("temperature", "--"),
        "model": snapshot.get("model", "--"),
        "android": snapshot.get("android", "--"),
        "session": snapshot.get("elapsed", "--"),
    }
    metrics = normalize_hud_metrics(active_hud_settings().get("metrics"))
    if compact:
        metrics = metrics[:3]
    return [(key, labels[key], values[key]) for key in metrics if key in labels]

def render_hud_contents():
    global hud_labels

    if overlay_window is None or not overlay_window.winfo_exists():
        return

    hud_labels = {}

    for widget in overlay_window.winfo_children():
        widget.destroy()

    snapshot = hud_snapshot()
    settings = active_hud_settings()
    width, height = hud_dimensions(hud_mode, settings)
    x = overlay_window.winfo_x() if overlay_window.winfo_x() > 1 else 28
    y = overlay_window.winfo_y() if overlay_window.winfo_y() > 1 else 28
    if x <= 1 or y <= 1:
        x, y = hud_initial_position(settings.get("position"), width, height)
    overlay_window.geometry(f"{width}x{height}+{x}+{y}")
    overlay_window.minsize(width, height)

    shell = ctk.CTkFrame(
        overlay_window,
        fg_color=CARD,
        corner_radius=0,
        border_width=1,
        border_color=normalize_hex_color(settings.get("accent"), PRIMARY),
    )
    shell.pack(fill="both", expand=True, padx=0, pady=0)
    shell.grid_columnconfigure(0, weight=1)

    top = ctk.CTkFrame(shell, fg_color="transparent")
    top.pack(fill="x", padx=16, pady=(14, 4))

    state_color = GREEN if snapshot["state"] == "conectado" else YELLOW if snapshot["state"] == "esperando" else RED
    status_dot_label(top, state_color, 12).pack(side="left", padx=(0, 6))
    ctk.CTkLabel(top, text="DaniVex", text_color=TEXT, font=("Segoe UI Semibold", 16)).pack(side="left")
    state_label = ctk.CTkLabel(
        top,
        text=snapshot["state"],
        text_color=readable_accent_on_surface(state_color),
        font=("Segoe UI Semibold", 11),
    )
    state_label.pack(side="right")
    hud_labels["state"] = state_label

    if hud_mode == "compact":
        profile_row = ctk.CTkFrame(shell, fg_color="transparent")
        profile_row.pack(fill="x", padx=16, pady=(2, 2))
        ctk.CTkLabel(profile_row, text="Perfil", text_color=MUTED, font=("Segoe UI", 10)).pack(side="left", padx=(0, 8))
        profile_label = ctk.CTkLabel(
            profile_row,
            text=display_profile_text(snapshot["profile"]),
            text_color=TEXT,
            font=("Segoe UI Semibold", 12),
            anchor="w",
        )
        profile_label.pack(side="left", fill="x", expand=True)
        hud_labels["profile"] = profile_label

        metrics = ctk.CTkFrame(shell, fg_color="transparent")
        metrics.pack(fill="x", padx=12, pady=(0, 6))
        metrics.grid_columnconfigure((0, 1, 2), weight=1)

        for index, (key, label, value) in enumerate(hud_metric_items(snapshot, compact=True)):
            hud_value(metrics, key, label, value, index, 0)

        buttons = ctk.CTkFrame(shell, fg_color="transparent")
        buttons.pack(fill="x", padx=14, pady=(0, 12))
        buttons.grid_columnconfigure((0, 1), weight=1)
        action_button(buttons, "Detener", disable_mobilador, RED).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        action_button(buttons, "Expandir", lambda: set_hud_mode("expanded"), CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=(5, 0))
    else:
        buttons = ctk.CTkFrame(shell, fg_color="transparent")
        buttons.pack(fill="x", padx=14, pady=(6, 8))
        buttons.grid_columnconfigure((0, 1, 2), weight=1)
        action_button(buttons, "Detener", disable_mobilador, RED).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        action_button(buttons, "Compacto", lambda: set_hud_mode("compact"), CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=5)
        action_button(buttons, "Abrir app", show_main_from_hud, CARD_HOVER).grid(row=0, column=2, sticky="ew", padx=(5, 0))

        metrics = ctk.CTkFrame(shell, fg_color="transparent")
        metrics.pack(fill="x", padx=12, pady=(4, 4))
        metrics.grid_columnconfigure((0, 1), weight=1)

        rows = hud_metric_items(snapshot, compact=False)
        rows.append(("last_error", "Ultimo error", snapshot["last_error"]))

        for index, (key, label, value) in enumerate(rows):
            hud_value(metrics, key, label, value, index % 2, index // 2)

    bind_hud_drag(shell, {"x": 0, "y": 0})

def update_hud_labels():
    if overlay_window is None or not overlay_window.winfo_exists():
        return

    snapshot = hud_snapshot()
    state_color = GREEN if snapshot["state"] == "conectado" else YELLOW if snapshot["state"] == "esperando" else RED

    for key, value in snapshot.items():
        label = hud_labels.get(key)
        if label:
            try:
                label.configure(text=display_profile_text(value))
                if key == "state":
                    label.configure(text_color=readable_accent_on_surface(state_color))
            except Exception:
                pass

def show_fps_overlay():
    global overlay_window
    global overlay_canvas
    global overlay_fps_text
    global overlay_temp_text
    global overlay_running
    global hud_session_started

    overlay_canvas = None
    overlay_fps_text = None
    overlay_temp_text = None

    if overlay_window is not None and overlay_window.winfo_exists():
        overlay_window.lift()
        update_hud_labels()
        return

    overlay_running = True
    hud_session_started = time.time()
    app_state["overlay"] = "HUD DaniVex activo"
    settings = active_hud_settings()
    if not coerce_profile_bool(settings.get("enabled"), True):
        app_state["overlay"] = "HUD desactivado"
        return

    initial_width, initial_height = hud_dimensions(hud_mode, settings)
    initial_x, initial_y = hud_initial_position(settings.get("position"), initial_width, initial_height)

    overlay_window = ctk.CTkToplevel(app)
    overlay_window.title("HUD DaniVex")
    overlay_window.geometry(f"{initial_width}x{initial_height}+{initial_x}+{initial_y}")
    overlay_window.overrideredirect(True)
    overlay_window.attributes("-topmost", True)
    overlay_window.configure(fg_color=HUD_TRANSPARENT_COLOR)

    try:
        overlay_window.attributes("-transparentcolor", HUD_TRANSPARENT_COLOR)
    except Exception:
        try:
            overlay_window.wm_attributes("-transparentcolor", HUD_TRANSPARENT_COLOR)
        except Exception:
            overlay_window.configure(fg_color=CARD)

    try:
        overlay_window.attributes("-alpha", normalize_opacity(settings.get("opacity")) or 0.94)
    except Exception:
        pass

    try:
        overlay_window.iconbitmap(ICON_PATH)
    except Exception:
        pass

    render_hud_contents()
    threading.Thread(target=overlay_update_loop, daemon=True).start()

def close_fps_overlay():
    global overlay_window
    global overlay_running
    global hud_session_started
    global hud_labels

    overlay_running = False
    hud_session_started = None
    hud_labels = {}
    app_state["overlay"] = "Inactivo"

    try:
        if overlay_window is not None and overlay_window.winfo_exists():
            overlay_window.destroy()
    except Exception:
        pass

    overlay_window = None

def overlay_update_loop():
    while overlay_running:
        fps_value, temp_value = get_android_metrics()
        temp_text = "--°" if temp_value is None else f"{temp_value}°"

        app_state["android_fps"] = f"{fps_value} FPS"
        app_state["android_temp"] = temp_text

        try:
            update_hud_labels()
            update_discord_rpc_session()
        except Exception:
            pass

        time.sleep(1.0)

def toggle_overlay():
    if scrcpy_process is None or scrcpy_process.poll() is not None:
        show_toast("El HUD solo aparece cuando DaniVex esta ejecutando scrcpy", YELLOW)
        return

    if overlay_window is not None and overlay_window.winfo_exists():
        close_fps_overlay()
        show_toast("HUD oculto", YELLOW)
    else:
        show_fps_overlay()
        show_toast("HUD activado", GREEN)

    render_page(current_page)

# =========================================================
# DEVICE DETECTION
# =========================================================

def detect_device():
    global device_connected
    global last_recommendation

    while True:
        try:
            result = get_adb_devices_output()

            hardware = get_pc_hardware_info()
            ram = hardware["ram"]
            app_state["ram"] = hardware["ram_text"]
            app_state["cpu"] = hardware["cpu"]
            app_state["gpu"] = hardware["gpu"]
            app_state["system"] = hardware["system"]
            app_state["monitor"] = hardware["monitor"]
            app_state["keyboard"] = hardware["keyboard"]
            app_state["mouse"] = hardware["mouse"]

            if "unauthorized" in result:
                device_connected = False
                app_state["status"] = "OFF"
                app_state["device"] = "No autorizado"
                app_state["android"] = "Pendiente"
                app_state["adb"] = "Autoriza depuración USB"
                app_state["recommended"] = "Autoriza ADB en tu móvil"

                if connection_badge:
                    connection_badge.configure(text="Autorización pendiente", fg_color=YELLOW, text_color=readable_text_color(YELLOW))

            elif "\tdevice" in result:
                model = get_device_model()
                android = get_android_version()
                recommendation = recommend_profile(ram)
                last_recommendation = recommendation

                device_connected = True
                app_state["status"] = "ON"
                app_state["device"] = model
                app_state["android"] = f"Android {android}"
                app_state["adb"] = "Conectado"
                app_state["recommended"] = recommendation

                if connection_badge:
                    connection_badge.configure(text="Conectado", fg_color=GREEN, text_color=readable_text_color(GREEN))

            elif "\toffline" in result:
                device_connected = False
                app_state["status"] = "OFF"
                app_state["device"] = "Offline"
                app_state["android"] = "Pendiente"
                app_state["adb"] = "ADB offline"
                app_state["recommended"] = "Reconecta USB o repara ADB"

                if connection_badge:
                    connection_badge.configure(text="ADB offline", fg_color=YELLOW, text_color=readable_text_color(YELLOW))

            else:
                device_connected = False
                app_state["status"] = "OFF"
                app_state["device"] = "No detectado"
                app_state["android"] = "--"
                app_state["adb"] = "Esperando USB"
                app_state["recommended"] = "Conecta tu móvil"

                if connection_badge:
                    connection_badge.configure(text="Esperando USB", fg_color=PRIMARY, text_color=readable_text_color(PRIMARY))

        except Exception as e:
            app_state["status"] = "Error"
            app_state["adb"] = "Error ADB"
            app_state["recommended"] = str(e)

            if connection_badge:
                connection_badge.configure(text="Error ADB", fg_color=RED, text_color=readable_text_color(RED))

        time.sleep(3)

# =========================================================
# UI HELPERS
# =========================================================

def clear_content():
    for widget in list(content_frame.winfo_children()):
        try:
            widget.destroy()
        except Exception:
            pass

def set_active_sidebar(name):
    for item, btn in sidebar_buttons.items():
        if item == name:
            btn.configure(
                fg_color="transparent",
                hover_color=SIDEBAR_BG,
                text_color=PRIMARY,
                border_width=0,
            )
        else:
            btn.configure(
                fg_color="transparent",
                hover_color=SIDEBAR_BUTTON,
                text_color=ON_DARK_SUBTEXT,
                border_width=0 if IS_MODERN_THEME else BORDER_WIDTH,
            )

def render_page(name):
    global current_page
    current_page = name
    set_active_sidebar(name)
    clear_content()

    if name == "Inicio":
        page_rc2_inicio()
    elif name == "Conexión":
        page_rc2_conexion()
    elif name == "Pantalla":
        page_rc2_pantalla()
    elif name == "Video y Audio":
        page_rc2_video_audio()
    elif name == "Controles":
        page_rc2_controles()
    elif name == "Perfiles":
        page_rc2_perfiles()
    elif name == "Optimización":
        page_rc2_optimizacion()
    elif name in ("Configuración", "Herramientas"):
        page_rc2_configuracion()
    elif name == "Acerca de":
        page_rc2_acerca_de()
    elif name == "Centro DaniVex":
        page_danivex_center()
    elif name == "Movilador":
        page_mobilador()
    elif name == "Perfiles y Logs":
        page_profiles_logs()
    elif name == "Optimización PC":
        page_pc_optimization()
    elif name == "Ajustes":
        page_settings()
    elif name == "Información":
        page_information()

PAGE_RENDER_REQUEST = {"token": 0}

def schedule_render_page(name):
    PAGE_RENDER_REQUEST["token"] += 1
    token = PAGE_RENDER_REQUEST["token"]

    def run():
        if token != PAGE_RENDER_REQUEST["token"]:
            return
        try:
            render_page(name)
        except Exception as exc:
            try:
                write_technical_log("Page render failed", [name, str(exc)])
            except Exception:
                pass
            show_toast("No se pudo abrir la pantalla", RED)

    try:
        app.after_idle(run)
    except Exception:
        run()

def title_block(parent, title, subtitle):
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    frame.pack(fill="x", pady=(0, GAP))

    title_size = 30 if IS_MODERN_THEME else 28
    title_weight = "Segoe UI Semibold"
    ctk.CTkLabel(frame, text=title, text_color=TEXT, font=(title_weight, title_size)).pack(anchor="w")
    if subtitle:
        ctk.CTkLabel(frame, text=subtitle, text_color=SUBTEXT, font=("Segoe UI", 13), wraplength=900, justify="left").pack(anchor="w", pady=(5, 0))

def elevated_card(parent, radius=None):
    radius = CARD_RADIUS if radius is None else radius
    frame = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=radius, border_width=BORDER_WIDTH, border_color=BORDER)
    return frame, frame

def panel_frame(parent, fg_color=None, radius=None):
    fg_color = fg_color or PANEL
    radius = radius or PANEL_RADIUS
    return ctk.CTkFrame(
        parent,
        fg_color=fg_color,
        corner_radius=radius,
        border_width=BORDER_WIDTH,
        border_color=BORDER
    )

def badge_label(parent, text, color=PRIMARY, width=90):
    semantic_colors = (PRIMARY, GREEN, RED, YELLOW, BLUE)
    fg_color = mix_hex_color(color, CARD, 0.84) if color in semantic_colors else CARD_HOVER
    text_color = readable_text_color(fg_color, color if color in semantic_colors else SUBTEXT)
    return ctk.CTkLabel(
        parent,
        text=display_profile_text(text),
        fg_color=fg_color,
        text_color=text_color,
        corner_radius=999,
        width=width,
        height=26,
        font=("Segoe UI Semibold", get_font_size(10))
    )

def status_dot_label(parent, color=GREEN, size=13):
    return ctk.CTkLabel(parent, text="●", text_color=readable_accent_on_surface(color), font=("Segoe UI", size))

def make_card(parent, title, value, badge=None, color=PRIMARY):
    shell, frame = elevated_card(parent)

    top = ctk.CTkFrame(frame, fg_color="transparent")
    top.pack(fill="x", padx=18, pady=(16, 5))

    ctk.CTkLabel(top, text=title, text_color=MUTED, font=("Segoe UI Semibold", get_font_size(11))).pack(side="left")

    if badge:
        badge_label(top, badge, color, 96).pack(side="right")

    ctk.CTkLabel(
        frame,
        text=display_profile_text(value),
        text_color=TEXT,
        font=("Segoe UI Semibold", get_font_size(18)),
        wraplength=360,
        justify="left"
    ).pack(anchor="w", padx=18, pady=(0, 17))

    return shell

def section_panel(parent, title, subtitle):
    panel = panel_frame(parent)

    title_size = 21 if IS_MODERN_THEME else 20
    ctk.CTkLabel(panel, text=title, text_color=TEXT, font=("Segoe UI Semibold", title_size)).pack(anchor="w", padx=24, pady=(22, 4))
    ctk.CTkLabel(panel, text=subtitle, text_color=SUBTEXT, font=("Segoe UI", 13), wraplength=900, justify="left").pack(anchor="w", padx=24, pady=(0, 18))

    return panel

def info_row(parent, label, value, badge=None, color=PRIMARY):
    shell, row = elevated_card(parent, ROW_RADIUS)
    shell.pack(fill="x", padx=18, pady=5 if IS_MODERN_THEME else 4)

    left = ctk.CTkFrame(row, fg_color="transparent")
    left.pack(side="left", fill="both", expand=True, padx=16, pady=12)

    ctk.CTkLabel(left, text=label, text_color=SUBTEXT, font=("Segoe UI Semibold", 12)).pack(anchor="w")
    ctk.CTkLabel(left, text=display_profile_text(value), text_color=TEXT, font=("Segoe UI Semibold", 17), wraplength=390, justify="left").pack(anchor="w", pady=(3, 0))

    if badge:
        badge_label(row, badge, color, 88).pack(side="right", padx=14)

    return shell

def action_button(parent, text, command, color=PRIMARY):
    is_primary = color == PRIMARY
    is_danger = color == RED
    is_success = color == GREEN
    filled = is_primary or is_danger or is_success
    return ctk.CTkButton(
        parent,
        text=text,
        height=BUTTON_HEIGHT,
        corner_radius=BUTTON_RADIUS,
        fg_color=color if filled else CARD,
        hover_color=PRIMARY_DARK if is_primary else "#BE123C" if is_danger else "#15803D" if is_success else CARD_HOVER,
        border_width=0 if filled else BORDER_WIDTH,
        border_color=BORDER,
        text_color=readable_text_color(color) if filled else TEXT,
        font=("Segoe UI Semibold", get_font_size(12)),
        command=command
    )

def option_card(parent, title, description, button_text, command, badge="Disponible"):
    shell, frame = elevated_card(parent)

    ctk.CTkLabel(frame, text=display_profile_text(title), text_color=TEXT, font=("Segoe UI Semibold", 18)).pack(anchor="w", padx=20, pady=(18, 4))
    ctk.CTkLabel(frame, text=display_profile_text(description), text_color=SUBTEXT, font=("Segoe UI", 12), wraplength=420, justify="left").pack(anchor="w", padx=20, pady=(0, 8))

    bottom = ctk.CTkFrame(frame, fg_color="transparent")
    bottom.pack(fill="x", padx=20, pady=(0, 18))

    if IS_MODERN_THEME:
        ctk.CTkLabel(
            bottom,
            text=display_profile_text(badge),
            text_color=MUTED,
            font=("Segoe UI", 12)
        ).pack(side="left")
    else:
        badge_label(bottom, badge, PRIMARY, 104).pack(side="left")

    ctk.CTkButton(
        bottom,
        text=button_text,
        height=34,
        corner_radius=BUTTON_RADIUS,
        fg_color=PRIMARY,
        hover_color=PRIMARY_DARK,
        text_color=readable_text_color(PRIMARY),
        font=("Segoe UI Semibold", 12),
        command=command
    ).pack(side="right")

    return shell

def modern_metric(parent, label, value, color=TEXT):
    block = ctk.CTkFrame(parent, fg_color="transparent")

    ctk.CTkLabel(
        block,
        text=label,
        text_color=MUTED,
        font=("Segoe UI", 11)
    ).pack(anchor="w")

    ctk.CTkLabel(
        block,
        text=value,
        text_color=TEXT if color == TEXT else readable_accent_on_surface(color, PANEL),
        font=("Segoe UI Semibold", 18),
        wraplength=160,
        justify="left"
    ).pack(anchor="w", pady=(2, 0))

    return block

def modern_panel(parent, title, subtitle=None):
    panel = ctk.CTkFrame(
        parent,
        fg_color=CARD,
        corner_radius=CARD_RADIUS,
        border_width=BORDER_WIDTH,
        border_color=BORDER
    )

    ctk.CTkLabel(
        panel,
        text=title,
        text_color=TEXT,
        font=("Segoe UI Semibold", 17)
    ).pack(anchor="w", padx=18, pady=(16, 0))

    if subtitle:
        ctk.CTkLabel(
            panel,
            text=subtitle,
            text_color=MUTED,
            font=("Segoe UI", 12),
            wraplength=420,
            justify="left"
        ).pack(anchor="w", padx=18, pady=(3, 12))
    else:
        ctk.CTkFrame(panel, fg_color="transparent", height=12).pack(fill="x")

    return panel

def modern_info_line(parent, label, value):
    row = ctk.CTkFrame(parent, fg_color="transparent", height=34)
    row.pack(fill="x", padx=18, pady=1)
    row.pack_propagate(False)
    row.grid_columnconfigure(1, weight=1)

    ctk.CTkLabel(
        row,
        text=label,
        text_color=MUTED,
        font=("Segoe UI", 12),
        width=108,
        anchor="w"
    ).grid(row=0, column=0, sticky="w")

    ctk.CTkLabel(
        row,
        text=value,
        text_color=TEXT,
        font=("Segoe UI Semibold", 13),
        anchor="e",
        justify="right",
        wraplength=360
    ).grid(row=0, column=1, sticky="ew")

    return row

def modern_divider(parent):
    ctk.CTkFrame(parent, fg_color=BORDER, height=1).pack(fill="x", padx=18, pady=8)

def modern_status_header(parent):
    panel = ctk.CTkFrame(
        parent,
        fg_color=PANEL,
        corner_radius=PANEL_RADIUS,
        border_width=BORDER_WIDTH,
        border_color=BORDER
    )
    panel.pack(fill="x", pady=(0, 14))
    panel.grid_columnconfigure(0, weight=1)
    panel.grid_columnconfigure(1, weight=0)

    left = ctk.CTkFrame(panel, fg_color="transparent")
    left.grid(row=0, column=0, sticky="nsew", padx=22, pady=20)

    device_name = app_state["device"] if app_state["device"] not in ("--", "") else "Esperando móvil"
    connection_text = app_state["adb"] if app_state["adb"] else "Esperando USB"
    status_color = GREEN if app_state["status"] == "ON" else SUBTEXT
    status_text_color = SUBTEXT if status_color == SUBTEXT else readable_accent_on_surface(status_color, PANEL)

    ctk.CTkLabel(
        left,
        text=device_name,
        text_color=TEXT,
        font=("Segoe UI Semibold", 28),
        wraplength=560,
        justify="left"
    ).pack(anchor="w")

    ctk.CTkLabel(
        left,
        text=f"{connection_text} · {app_state['android']} · {app_state['active_mode']}",
        text_color=status_text_color,
        font=("Segoe UI", 13),
        wraplength=600,
        justify="left"
    ).pack(anchor="w", pady=(6, 0))

    metrics = ctk.CTkFrame(panel, fg_color="transparent")
    metrics.grid(row=0, column=1, sticky="e", padx=(0, 22), pady=20)
    metrics.grid_columnconfigure((0, 1, 2), weight=1)

    modern_metric(metrics, "FPS", app_state["android_fps"], TEXT).grid(row=0, column=0, padx=14, sticky="w")
    modern_metric(metrics, "Temperatura", app_state["android_temp"], TEXT).grid(row=0, column=1, padx=14, sticky="w")
    modern_metric(metrics, "Estado", app_state["status"], status_color).grid(row=0, column=2, padx=(14, 0), sticky="w")

    return panel

def modern_quick_actions(parent):
    panel = modern_panel(parent, "Acciones rápidas", "Controles directos para conectar, reparar y lanzar el perfil recomendado.")

    row = ctk.CTkFrame(panel, fg_color="transparent")
    row.pack(fill="x", padx=18, pady=(0, 18))
    row.grid_columnconfigure((0, 1), weight=1)

    action_button(row, "Iniciar recomendado", start_recommended_mode).grid(row=0, column=0, sticky="ew", padx=(0, 8))
    action_button(row, "Reparar ADB", repair_adb, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=(8, 0))

    return panel

def sidebar_button(parent, text):
    btn = ctk.CTkButton(
        parent,
        text=text,
        height=36 if IS_MODERN_THEME else 38,
        corner_radius=BUTTON_RADIUS,
        fg_color="transparent",
        hover_color=SIDEBAR_BUTTON,
        border_width=0 if IS_MODERN_THEME else BORDER_WIDTH,
        border_color="#252B38",
        text_color=ON_DARK_SUBTEXT,
        anchor="w",
        font=("Segoe UI Semibold", get_font_size(12)),
        command=lambda value=text: schedule_render_page(value)
    )
    sidebar_buttons[text] = btn
    return btn

def visible_sidebar_sections():
    return normalize_sidebar_sections(app_state.get("visible_sections"))

def rebuild_sidebar():
    global sidebar_buttons
    if sidebar_nav_frame is None:
        return
    for widget in sidebar_nav_frame.winfo_children():
        widget.destroy()
    sidebar_buttons = {}
    for item in visible_sidebar_sections():
        sidebar_button(sidebar_nav_frame, item).pack(fill="x", padx=9 if IS_MODERN_THEME else 12, pady=3 if IS_MODERN_THEME else 5)
    set_active_sidebar(current_page)

def refresh_visual_shell():
    for widget, options in (
        (app, {"fg_color": BG}),
        (root, {"fg_color": ROOT_BG}),
        (sidebar, {"fg_color": SIDEBAR_BG, "corner_radius": SIDEBAR_RADIUS, "width": SIDEBAR_WIDTH}),
        (sidebar_divider, {"fg_color": BORDER}),
        (main, {"fg_color": ROOT_BG}),
        (header, {"fg_color": HEADER_BG, "corner_radius": HEADER_RADIUS, "border_color": BORDER}),
        (toast_label, {"fg_color": TOAST_BG, "text_color": TEXT}),
        (content_frame, {"fg_color": ROOT_BG}),
    ):
        try:
            widget.configure(**options)
        except Exception:
            pass

    try:
        root.pack_configure(padx=ROOT_PAD, pady=ROOT_PAD)
        sidebar.pack_configure(padx=(0, GAP))
        toast_label.pack_configure(pady=(0, GAP))
        connection_badge.configure(fg_color=PRIMARY, text_color=readable_text_color(PRIMARY))
        if theme_badge_label is not None:
            theme_badge_label.configure(text=VISUAL_THEME["name"], fg_color=SIDEBAR_BUTTON, text_color=ON_DARK_SUBTEXT)
        if sidebar_toggle_button is not None:
            sidebar_toggle_button.configure(fg_color=SIDEBAR_BUTTON, hover_color=PRIMARY_DARK, text_color=ON_DARK)
        if sidebar_restore_button is not None:
            sidebar_restore_button.configure(fg_color=CARD_HOVER, hover_color=PRIMARY_DARK, border_color=BORDER, text_color=TEXT)
        if sidebar_footer_label is not None:
            sidebar_footer_label.configure(text_color=ON_DARK_SUBTEXT)
    except Exception:
        pass

    rebuild_sidebar()

def set_sidebar_hidden(hidden):
    app_state["sidebar_hidden"] = bool(hidden)

    try:
        if hidden:
            sidebar.pack_forget()
            if sidebar_restore_button is not None and not sidebar_restore_button.winfo_ismapped():
                try:
                    sidebar_restore_button.pack(side="left", padx=(14 if IS_MODERN_THEME else 16, 0), before=header_left)
                except Exception:
                    sidebar_restore_button.pack(side="left", padx=(14 if IS_MODERN_THEME else 16, 0))
        else:
            if not sidebar.winfo_ismapped():
                try:
                    sidebar.pack(side="left", fill="y", padx=(0, GAP), before=main)
                except Exception:
                    sidebar.pack(side="left", fill="y", padx=(0, GAP))
            if sidebar_restore_button is not None and sidebar_restore_button.winfo_ismapped():
                sidebar_restore_button.pack_forget()

        if sidebar_toggle_button is not None:
            sidebar_toggle_button.configure(text="Ocultar" if not hidden else "Menú")
    except Exception as exc:
        try:
            write_technical_log("Sidebar toggle failed", [str(exc)])
        except Exception:
            pass

def toggle_setting(key):
    app_state[key] = not app_state[key]
    save_user_config()
    show_toast("Ajuste actualizado", PRIMARY)
    render_page("Ajustes")

def reset_visual_settings():
    app_state["animations"] = True
    app_state["sounds"] = False
    app_state["theme"] = VISUAL_THEME["name"]
    app_state["accent"] = VISUAL_THEME["accent_name"]
    save_user_config()
    show_toast("Configuración visual restaurada", GREEN)
    render_page("Ajustes")

def get_scrcpy_version_text():
    if not os.path.exists(SCRCPY_EXE):
        return ""

    try:
        output = subprocess.check_output(
            [SCRCPY_EXE, "--version"],
            cwd=SCRCPY_PATH,
            text=True,
            stderr=subprocess.STDOUT,
            creationflags=create_no_window_flags(),
            timeout=5,
        )
        return output.strip()
    except Exception:
        return ""

def diagnose_current_state():
    command = "adb version && scrcpy --version && adb devices"
    details = []
    hints = []
    summary_parts = []

    adb_ok = adb_exists()
    scrcpy_ok = os.path.exists(SCRCPY_EXE)

    details.append(f"adb_exists={adb_ok} path={ADB_EXE}")
    details.append(f"scrcpy_exists={scrcpy_ok} path={SCRCPY_EXE}")

    if not adb_ok:
        hints.append("Falta adb.exe en resources/platform-tools.")
    if not scrcpy_ok:
        hints.append("Falta scrcpy.exe en resources/scrcpy.")

    adb_version = ""
    scrcpy_version = ""
    devices = []

    if adb_ok:
        try:
            adb_version = ADB_SERVICE.adb_version()
            details.append("adb_version=" + adb_version.replace("\n", " / "))
        except Exception as exc:
            hints.append("ADB no responde correctamente.")
            details.append(f"adb_version_error={exc}")

        try:
            devices = ADB_SERVICE.devices()
            details.append("devices=" + adb_devices_summary(devices))
        except Exception as exc:
            hints.append("No se pudo listar dispositivos ADB.")
            details.append(f"devices_error={exc}")

    if scrcpy_ok:
        scrcpy_version = get_scrcpy_version_text()
        details.append("scrcpy_version=" + (scrcpy_version.replace("\n", " / ") or "unknown"))

    if devices:
        states = [item.get("state", "") for item in devices]

        if "unauthorized" in states:
            summary_parts.append("Dispositivo sin autorización")
            hints.append("Acepta el aviso de Depuración USB en el móvil.")
        elif "offline" in states:
            summary_parts.append("Dispositivo offline")
            hints.append("Reconecta el cable USB, cambia de puerto o usa Reparar ADB.")
        elif "device" in states:
            ready = next((item for item in devices if item.get("state") == "device"), devices[0])
            serial = ready.get("serial")
            model = ADB_SERVICE.getprop("ro.product.model", serial=serial) or "Desconocido"
            android = ADB_SERVICE.getprop("ro.build.version.release", serial=serial) or "Desconocido"
            battery = ADB_SERVICE.battery_level(serial=serial) or "No disponible"
            resolution = ADB_SERVICE.screen_resolution(serial=serial) or "No disponible"
            ip = ADB_SERVICE.android_ip(serial=serial) or "No detectada"

            app_state["device"] = model
            app_state["android"] = f"Android {android}"
            app_state["android_battery"] = battery
            app_state["android_resolution"] = resolution
            app_state["wifi_ip"] = ip if ip != "No detectada" else app_state.get("wifi_ip", "--")

            summary_parts.append(f"{model} listo")
            details.extend([
                f"selected_serial={serial}",
                f"model={model}",
                f"android={android}",
                f"battery={battery}",
                f"resolution={resolution}",
                f"ip={ip}",
            ])

            if ip == "No detectada":
                hints.append("No pude detectar IP WiFi; verifica que el móvil esté conectado a una red WiFi.")
        else:
            summary_parts.append("Estado ADB no reconocido")
            hints.append("Reinicia ADB o reconecta el móvil.")
    else:
        summary_parts.append("Sin dispositivos ADB")
        if adb_ok:
            hints.append("Conecta el móvil por USB, activa Depuración USB y acepta el permiso.")

    if adb_ok:
        summary_parts.append("ADB OK")
    if scrcpy_ok:
        summary_parts.append("scrcpy OK")

    summary = " | ".join(summary_parts) if summary_parts else "Diagnóstico completado"
    hint = " ".join(dict.fromkeys(hints)) if hints else "Todo parece listo para usar DaniVex."

    app_state["diagnostic_summary"] = shorten_text(summary, 170)
    app_state["diagnostic_hint"] = shorten_text(hint, 220)
    app_state["diagnostic_detail"] = shorten_text(" | ".join(details), 260)

    set_action_status(
        profile="Diagnosticar",
        command=command,
        error=app_state["diagnostic_hint"] if hints else "--",
        status="Diagnóstico actualizado",
    )
    write_technical_log("Deep diagnostic", details + [f"hint={hint}"])
    show_toast("Diagnóstico actualizado", PRIMARY)
    render_page(current_page)

def open_settings_from_center():
    set_action_status(
        profile="Configurar",
        command="Abrir Configuración",
        error="--",
        status="Configuración abierta",
    )
    render_page("Configuración")

def select_profile_for_editor(profile_name):
    app_state["profile_editor_selected"] = profile_name
    render_page("Perfiles y Logs")

def open_profile_editor_from_profiles():
    if not app_state.get("advanced_mode"):
        set_action_status(
            profile="Perfiles",
            command="Abrir editor avanzado",
            error="Modo Avanzado desactivado",
            status="Activa Modo Avanzado en Configuración",
        )
        show_toast("Activa Modo Avanzado en Configuración", YELLOW)
        render_page("Configuración")
        return
    render_page("Perfiles")

def make_textbox(parent, height=92):
    textbox = ctk.CTkTextbox(
        parent,
        height=height,
        corner_radius=BUTTON_RADIUS,
        fg_color=CARD,
        border_color=BORDER,
        border_width=BORDER_WIDTH,
        text_color=TEXT,
        font=("Segoe UI", 12),
    )
    return textbox

def set_checkbox_value(checkbox, value):
    if value:
        checkbox.select()
    else:
        checkbox.deselect()

# =========================================================
# PAGES
# =========================================================

def page_danivex_center():
    title_block(
        content_frame,
        "Centro DaniVex",
        "Centro operativo para jugar, transmitir, conectar por WiFi y reparar ADB sin ventanas negras"
    )

    status = panel_frame(content_frame)
    status.pack(fill="x", padx=8, pady=(0, 8))

    ctk.CTkLabel(
        status,
        text="Dispositivo y sesion",
        text_color=TEXT,
        font=("Segoe UI Semibold", 20 if IS_MODERN_THEME else 21)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    status_grid = ctk.CTkFrame(status, fg_color="transparent")
    status_grid.pack(fill="x", padx=14, pady=(8, 18))
    status_grid.grid_columnconfigure((0, 1, 2, 3), weight=1)

    connected_badge = "ON" if app_state["status"] == "ON" else "OFF"
    connected_color = GREEN if app_state["status"] == "ON" else PRIMARY
    make_card(status_grid, "Conexión", app_state["status"], connected_badge, connected_color).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    make_card(status_grid, "Modelo", app_state["device"], "Móvil", PRIMARY).grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    make_card(status_grid, "Android", app_state["android"], "Sistema", PRIMARY).grid(row=0, column=2, sticky="nsew", padx=6, pady=6)
    make_card(status_grid, "ADB", app_state["adb"], "USB", GREEN if app_state["adb"] == "Conectado" else PRIMARY).grid(row=0, column=3, sticky="nsew", padx=6, pady=6)

    actions = ctk.CTkFrame(content_frame, fg_color="transparent")
    actions.pack(fill="both", expand=True)
    actions.grid_columnconfigure((0, 1, 2), weight=1)

    action_items = [
        (
            "Jugar",
            "Jugar Competitivo",
            "Perfil de baja latencia para respuesta rápida en juegos.",
            "Jugar Competitivo",
            lambda: start_mode("Jugar Competitivo"),
        ),
        (
            "Transmitir",
            "Stream OBS/TikTok",
            "Configuración estable para capturar la ventana desde OBS.",
            "Stream OBS/TikTok",
            lambda: start_mode("Stream OBS"),
        ),
        (
            "Controlar",
            "Control sin video",
            "Teclado y mouse sin enviar video para reducir consumo.",
            "Control sin video",
            lambda: start_mode("Control sin video"),
        ),
        (
            "Conectar",
            "WiFi Guiado",
            "Prepara ADB por WiFi, detecta IP y conecta por IP:5555.",
            "WiFi Guiado",
            prepare_wifi_guided,
        ),
        (
            "Reparar",
            "Reparar ADB",
            "Reinicia ADB si el móvil no aparece o queda offline.",
            "Reparar ADB",
            repair_adb,
        ),
        (
            "Diagnosticar",
            "Diagnosticar",
            "Resume conexión, dispositivo, Android y estado ADB actual.",
            "Diagnosticar",
            diagnose_current_state,
        ),
        (
            "Configurar",
            "Configurar",
            "Edita perfiles y revisa logs internos de DaniVex.",
            "Configurar",
            open_settings_from_center,
        ),
    ]

    for index, item in enumerate(action_items):
        badge, title, description, button_text, command = item
        option_card(actions, title, description, button_text, command, badge).grid(
            row=index // 3,
            column=index % 3,
            sticky="nsew",
            padx=8,
            pady=8,
        )

    wifi_panel = panel_frame(content_frame)
    wifi_panel.pack(fill="x", padx=8, pady=(18, 0))

    ctk.CTkLabel(
        wifi_panel,
        text="WiFi guiado",
        text_color=TEXT,
        font=("Segoe UI Semibold", 19 if IS_MODERN_THEME else 20)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    ctk.CTkLabel(
        wifi_panel,
        text="Conecta primero por USB, prepara ADB TCP/IP y luego conecta usando la IP del móvil.",
        text_color=SUBTEXT,
        font=("Segoe UI", 12),
        wraplength=860,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 12))

    wifi_status_grid = ctk.CTkFrame(wifi_panel, fg_color="transparent")
    wifi_status_grid.pack(fill="x", padx=14, pady=(0, 8))
    wifi_status_grid.grid_columnconfigure((0, 1, 2), weight=1)

    make_card(wifi_status_grid, "IP detectada", app_state["wifi_ip"], "Android", PRIMARY).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    make_card(wifi_status_grid, "Objetivo", app_state["wifi_target"], "IP:5555", PRIMARY).grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    make_card(wifi_status_grid, "Estado WiFi", app_state["wifi_status"], "Conectar", GREEN if app_state["wifi_status"] == "Conectado por WiFi" else PRIMARY).grid(row=0, column=2, sticky="nsew", padx=6, pady=6)

    wifi_controls = ctk.CTkFrame(wifi_panel, fg_color="transparent")
    wifi_controls.pack(fill="x", padx=20, pady=(4, 20))
    wifi_controls.grid_columnconfigure(0, weight=2)
    wifi_controls.grid_columnconfigure((1, 2, 3, 4), weight=1)

    detected_target = app_state["wifi_target"] if app_state["wifi_target"] != "--" else app_state["wifi_ip"]
    if detected_target == "--":
        detected_target = ""

    wifi_entry = ctk.CTkEntry(
        wifi_controls,
        height=BUTTON_HEIGHT,
        corner_radius=BUTTON_RADIUS,
        fg_color=CARD,
        border_color=BORDER,
        border_width=BORDER_WIDTH,
        text_color=TEXT,
        placeholder_text="192.168.1.50:5555"
    )
    wifi_entry.insert(0, detected_target)
    wifi_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

    action_button(wifi_controls, "Preparar USB", prepare_wifi_guided).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(wifi_controls, "Conectar IP", lambda entry=wifi_entry: connect_wifi_guided(entry.get())).grid(row=0, column=2, sticky="ew", padx=6)
    action_button(wifi_controls, "Volver USB", return_to_usb_mode, CARD).grid(row=0, column=3, sticky="ew", padx=6)
    action_button(wifi_controls, "Iniciar WiFi", lambda: start_mode("WiFi Guiado"), CARD).grid(row=0, column=4, sticky="ew", padx=(6, 0))

    result_panel = panel_frame(content_frame)
    result_panel.pack(fill="x", padx=8, pady=(18, 0))

    ctk.CTkLabel(
        result_panel,
        text="Resultado",
        text_color=TEXT,
        font=("Segoe UI Semibold", 19 if IS_MODERN_THEME else 20)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    result_grid = ctk.CTkFrame(result_panel, fg_color="transparent")
    result_grid.pack(fill="x", padx=14, pady=(8, 18))
    result_grid.grid_columnconfigure((0, 1, 2), weight=1)

    make_card(result_grid, "Diagnóstico", app_state["diagnostic_summary"], "Estado", PRIMARY).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    make_card(result_grid, "Sugerencia", app_state["diagnostic_hint"], "Ayuda", YELLOW if app_state["diagnostic_hint"] != "--" else PRIMARY).grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    make_card(result_grid, "Detalle técnico", "Guardado en logs internos", "Logs", PRIMARY).grid(row=0, column=2, sticky="nsew", padx=6, pady=6)

    status_log = panel_frame(content_frame)
    status_log.pack(fill="x", padx=8, pady=(18, 0))

    ctk.CTkLabel(
        status_log,
        text="Estado de acción",
        text_color=TEXT,
        font=("Segoe UI Semibold", 19 if IS_MODERN_THEME else 20)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    log_grid = ctk.CTkFrame(status_log, fg_color="transparent")
    log_grid.pack(fill="x", padx=14, pady=(8, 18))
    log_grid.grid_columnconfigure((0, 1), weight=1)

    make_card(log_grid, "Perfil iniciado", app_state["last_profile"], "Perfil", PRIMARY).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    make_card(log_grid, "Estado", app_state["action_status"], "Acción", GREEN if app_state["last_error"] == "--" else YELLOW).grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    make_card(log_grid, "Comando resumido", app_state["last_command"], "scrcpy", PRIMARY).grid(row=1, column=0, sticky="nsew", padx=6, pady=6)
    make_card(log_grid, "Errores principales", app_state["last_error"], "Último", RED if app_state["last_error"] != "--" else PRIMARY).grid(row=1, column=1, sticky="nsew", padx=6, pady=6)

def page_profiles_logs():
    title_block(
        content_frame,
        "Editor avanzado",
        "Ajusta, exporta e importa perfiles DaniVex. Revisa eventos internos sin abrir carpetas manualmente"
    )

    profile_names = visible_profile_names()
    selected = app_state.get("profile_editor_selected") or "Jugar Competitivo"
    if selected not in profile_names:
        selected = profile_names[0] if profile_names else "Jugar Competitivo"
        app_state["profile_editor_selected"] = selected

    profile = PROFILE_STORE.get_profile_for_edit(selected)

    editor = panel_frame(content_frame)
    editor.pack(fill="x", padx=8, pady=(0, 8))

    ctk.CTkLabel(
        editor,
        text="Perfiles DaniVex",
        text_color=TEXT,
        font=("Segoe UI Semibold", 20 if IS_MODERN_THEME else 21)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    ctk.CTkLabel(
        editor,
        text="Edita calidad, latencia y compatibilidad. Los cambios se guardan en el JSON de perfiles de DaniVex.",
        text_color=SUBTEXT,
        font=("Segoe UI", 12),
        wraplength=860,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 14))

    selector_row = ctk.CTkFrame(editor, fg_color="transparent")
    selector_row.pack(fill="x", padx=22, pady=(0, 14))
    selector_row.grid_columnconfigure(0, weight=2)
    selector_row.grid_columnconfigure((1, 2), weight=1)

    profile_selector = ctk.CTkOptionMenu(
        selector_row,
        values=profile_names or [selected],
        command=select_profile_for_editor,
        fg_color=CARD,
        button_color=PRIMARY,
        button_hover_color=PRIMARY_DARK,
        text_color=TEXT,
        dropdown_fg_color=CARD,
        dropdown_text_color=TEXT,
        dropdown_hover_color=CARD_HOVER,
        height=BUTTON_HEIGHT,
        corner_radius=BUTTON_RADIUS,
    )
    profile_selector.set(selected)
    profile_selector.grid(row=0, column=0, sticky="ew", padx=(0, 8))

    form = ctk.CTkFrame(editor, fg_color="transparent")
    form.pack(fill="x", padx=16, pady=(0, 8))
    form.grid_columnconfigure((0, 1, 2), weight=1)

    def labeled_entry(row, column, label, value):
        cell = ctk.CTkFrame(form, fg_color="transparent")
        cell.grid(row=row, column=column, sticky="ew", padx=6, pady=6)
        ctk.CTkLabel(cell, text=label, text_color=SUBTEXT, font=("Segoe UI", 12)).pack(anchor="w")
        entry = ctk.CTkEntry(
            cell,
            height=BUTTON_HEIGHT,
            corner_radius=BUTTON_RADIUS,
            fg_color=CARD,
            border_color=BORDER,
            border_width=BORDER_WIDTH,
            text_color=TEXT,
        )
        entry.insert(0, str(value))
        entry.pack(fill="x", pady=(4, 0))
        return entry

    name_entry = labeled_entry(0, 0, "Nombre", profile.get("name", selected))
    fps_entry = labeled_entry(0, 1, "FPS", profile.get("fps", 45))
    bitrate_entry = labeled_entry(0, 2, "Bitrate video", profile.get("bitrate", "2M"))
    max_size_entry = labeled_entry(1, 0, "Max-size / resolución", profile.get("max_size", 960))
    audio_bitrate_entry = labeled_entry(1, 1, "Bitrate audio", profile.get("audio_bit_rate", "96K"))
    resolution_entry = labeled_entry(1, 2, "Etiqueta resolución", profile.get("resolution", "960p"))

    description_cell = ctk.CTkFrame(editor, fg_color="transparent")
    description_cell.pack(fill="x", padx=22, pady=(2, 12))
    ctk.CTkLabel(description_cell, text="Descripción", text_color=SUBTEXT, font=("Segoe UI", 12)).pack(anchor="w")
    description_box = make_textbox(description_cell, height=72)
    description_box.insert("1.0", profile.get("description", ""))
    description_box.pack(fill="x", pady=(4, 0))

    toggles = ctk.CTkFrame(editor, fg_color="transparent")
    toggles.pack(fill="x", padx=22, pady=(0, 18))
    toggles.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

    audio_check = ctk.CTkCheckBox(toggles, text="Audio", text_color=TEXT, fg_color=PRIMARY, hover_color=PRIMARY_DARK)
    video_check = ctk.CTkCheckBox(toggles, text="Video", text_color=TEXT, fg_color=PRIMARY, hover_color=PRIMARY_DARK)
    latency_check = ctk.CTkCheckBox(toggles, text="Baja latencia", text_color=TEXT, fg_color=PRIMARY, hover_color=PRIMARY_DARK)
    legacy_check = ctk.CTkCheckBox(toggles, text="Legacy", text_color=TEXT, fg_color=PRIMARY, hover_color=PRIMARY_DARK)
    modern_check = ctk.CTkCheckBox(toggles, text="Modern", text_color=TEXT, fg_color=PRIMARY, hover_color=PRIMARY_DARK)

    checks = [
        (audio_check, profile.get("audio_enabled", True)),
        (video_check, profile.get("video_enabled", True)),
        (latency_check, profile.get("low_latency", False)),
        (legacy_check, "Legacy" in profile.get("compatibility", [])),
        (modern_check, "Modern" in profile.get("compatibility", [])),
    ]

    for index, (check, value) in enumerate(checks):
        set_checkbox_value(check, value)
        check.grid(row=0, column=index, sticky="w", padx=6, pady=4)

    advanced = panel_frame(content_frame)
    advanced.pack(fill="x", padx=8, pady=(0, 8))

    ctk.CTkLabel(
        advanced,
        text="Opciones avanzadas seguras",
        text_color=TEXT,
        font=("Segoe UI Semibold", 19 if IS_MODERN_THEME else 20)
    ).pack(anchor="w", padx=22, pady=(20, 4))
    ctk.CTkLabel(
        advanced,
        text="Argumentos extra opcionales. DaniVex bloquea duplicados, separadores de consola y opciones que ya controla el editor.",
        text_color=SUBTEXT,
        font=("Segoe UI", 12),
        wraplength=860,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 8))

    extra_box = make_textbox(advanced, height=72)
    extra_box.insert("1.0", " ".join(profile.get("extra_args", [])))
    extra_box.pack(fill="x", padx=22, pady=(0, 12))

    existing_extra, _ = parse_extra_args(" ".join(profile.get("extra_args", [])))
    legacy_warning = legacy_unsupported_args(existing_extra) if "Legacy" in profile.get("compatibility", []) else []
    warning_text = "Aviso Legacy: " + ", ".join(legacy_warning) if legacy_warning else "Sin avisos de compatibilidad Legacy en argumentos extra."
    ctk.CTkLabel(
        advanced,
        text=warning_text,
        text_color=readable_accent_on_surface(YELLOW) if legacy_warning else SUBTEXT,
        font=("Segoe UI", 12),
        wraplength=860,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 12))

    def collect_and_save_profile():
        extra_args, extra_errors = parse_extra_args(extra_box.get("1.0", "end").strip())
        if extra_errors:
            set_action_status(
                profile="Editor de perfiles",
                command="Validar argumentos extra",
                error=" ".join(extra_errors),
                status="No se guardó el perfil",
            )
            show_toast("Revisa argumentos extra", RED)
            render_page("Perfiles y Logs")
            return

        compatibility = []
        if legacy_check.get():
            compatibility.append("Legacy")
        if modern_check.get():
            compatibility.append("Modern")

        data = {
            "name": name_entry.get().strip(),
            "description": description_box.get("1.0", "end").strip(),
            "fps": fps_entry.get().strip(),
            "bitrate": bitrate_entry.get().strip(),
            "max_size": max_size_entry.get().strip(),
            "resolution": resolution_entry.get().strip(),
            "audio_enabled": bool(audio_check.get()),
            "video_enabled": bool(video_check.get()),
            "low_latency": bool(latency_check.get()),
            "audio_bit_rate": audio_bitrate_entry.get().strip(),
            "extra_args": extra_args,
            "compatibility": compatibility,
        }
        save_profile_from_editor(selected, data)

    buttons = ctk.CTkFrame(advanced, fg_color="transparent")
    buttons.pack(fill="x", padx=22, pady=(0, 20))
    buttons.grid_columnconfigure((0, 1, 2), weight=1)

    action_button(buttons, "Guardar perfil", collect_and_save_profile).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Probar perfil", lambda value=selected: start_mode(value), CARD).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(buttons, "Restaurar base", confirm_restore_default_profiles, CARD).grid(row=0, column=2, sticky="ew", padx=(6, 0))
    action_button(buttons, "Exportar perfiles", export_profiles, CARD).grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(8, 0))
    action_button(buttons, "Importar perfiles", import_profiles, CARD).grid(row=1, column=1, sticky="ew", padx=6, pady=(8, 0))

    logs_panel = panel_frame(content_frame)
    logs_panel.pack(fill="x", padx=8, pady=(0, 8))

    ctk.CTkLabel(
        logs_panel,
        text="Logs internos",
        text_color=TEXT,
        font=("Segoe UI Semibold", 20 if IS_MODERN_THEME else 21)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    log_summary = ctk.CTkFrame(logs_panel, fg_color="transparent")
    log_summary.pack(fill="x", padx=14, pady=(6, 8))
    log_summary.grid_columnconfigure((0, 1, 2), weight=1)

    errors = recent_error_lines(20)
    make_card(log_summary, "Último comando scrcpy", app_state["last_command"], "Comando", PRIMARY).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    make_card(log_summary, "Errores recientes", str(len(errors)), "Errores", RED if errors else PRIMARY).grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    make_card(log_summary, "Carpeta", "Disponible desde el boton Abrir logs", "Logs", PRIMARY).grid(row=0, column=2, sticky="nsew", padx=6, pady=6)

    filter_row = ctk.CTkFrame(logs_panel, fg_color="transparent")
    filter_row.pack(fill="x", padx=22, pady=(2, 12))
    filter_row.grid_columnconfigure((0, 1, 2, 3), weight=1)

    current_filter = app_state.get("log_filter", "Todos")
    for index, value in enumerate(("Todos", "Eventos", "Errores")):
        color = PRIMARY if current_filter == value and not app_state.get("log_view_cleared") else CARD
        action_button(filter_row, value, lambda selected=value: set_log_filter(selected), color).grid(
            row=0,
            column=index,
            sticky="ew",
            padx=(0 if index == 0 else 6, 6),
        )
    action_button(filter_row, "Limpiar vista", clear_log_view, CARD).grid(row=0, column=3, sticky="ew", padx=(6, 0))

    events_box = make_textbox(logs_panel, height=170)
    event_lines = filtered_log_lines(70)
    events_box.insert("1.0", "\n".join(event_lines) if event_lines else "Sin eventos recientes.")
    events_box.configure(state="disabled")
    events_box.pack(fill="x", padx=22, pady=(0, 12))

    errors_box = make_textbox(logs_panel, height=90)
    errors_box.insert("1.0", "\n".join(errors) if errors else "Sin errores recientes.")
    errors_box.configure(state="disabled")
    errors_box.pack(fill="x", padx=22, pady=(0, 12))

    log_buttons = ctk.CTkFrame(logs_panel, fg_color="transparent")
    log_buttons.pack(fill="x", padx=22, pady=(0, 20))
    log_buttons.grid_columnconfigure((0, 1, 2, 3), weight=1)

    action_button(log_buttons, "Abrir carpeta de logs", open_logs_folder).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(log_buttons, "Copiar diagnóstico", copy_diagnostic_to_clipboard, CARD).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(log_buttons, "Copiar último error", copy_last_error_to_clipboard, CARD).grid(row=0, column=2, sticky="ew", padx=6)
    action_button(log_buttons, "Actualizar logs", lambda: render_page("Perfiles y Logs"), CARD).grid(row=0, column=3, sticky="ew", padx=(6, 0))

def page_home_modern():
    modern_status_header(content_frame)

    layout = ctk.CTkFrame(content_frame, fg_color="transparent")
    layout.pack(fill="both", expand=True)
    layout.grid_columnconfigure(0, weight=5)
    layout.grid_columnconfigure(1, weight=4)

    left = ctk.CTkFrame(layout, fg_color="transparent")
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))

    right = ctk.CTkFrame(layout, fg_color="transparent")
    right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

    android_panel = modern_panel(left, "Android", "Estado del dispositivo y perfil de juego actual.")
    android_panel.pack(fill="x", pady=(0, 14))
    modern_info_line(android_panel, "Conexión", app_state["adb"])
    modern_info_line(android_panel, "Dispositivo", app_state["device"])
    modern_info_line(android_panel, "Android", app_state["android"])
    modern_info_line(android_panel, "Perfil", app_state["recommended"])
    modern_info_line(android_panel, "Modo", app_state["active_mode"])
    modern_divider(android_panel)
    modern_info_line(android_panel, "HUD DaniVex", app_state["overlay"])
    modern_info_line(android_panel, "Última acción", app_state["last_optimization"])
    ctk.CTkFrame(android_panel, fg_color="transparent", height=12).pack(fill="x")

    modern_quick_actions(left).pack(fill="x")

    pc_panel = modern_panel(right, "PC", "Hardware principal reunido en una vista compacta.")
    pc_panel.pack(fill="x")
    modern_info_line(pc_panel, "Sistema", app_state["system"])
    modern_info_line(pc_panel, "RAM", app_state["ram"])
    modern_info_line(pc_panel, "CPU", app_state["cpu"])
    modern_info_line(pc_panel, "GPU", app_state.get("gpu", "--"))
    modern_info_line(pc_panel, "Monitor", app_state["monitor"])
    modern_info_line(pc_panel, "Teclado", app_state["keyboard"])
    modern_info_line(pc_panel, "Mouse", app_state["mouse"])
    modern_divider(pc_panel)
    modern_info_line(pc_panel, "Optimización", app_state["pc_optimization"])
    ctk.CTkFrame(pc_panel, fg_color="transparent", height=12).pack(fill="x")

def page_home():
    if IS_MODERN_THEME:
        page_home_modern()
        return

    title_block(content_frame, "Inicio", "Información separada de PC y Android")

    columns = ctk.CTkFrame(content_frame, fg_color="transparent")
    columns.pack(fill="both", expand=True)
    columns.grid_columnconfigure((0, 1), weight=1)

    android_panel = section_panel(columns, "Android", "Datos del móvil conectado por USB")
    android_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=8)

    info_row(android_panel, "Estado", app_state["status"], "ON" if app_state["status"] == "ON" else "OFF", GREEN if app_state["status"] == "ON" else PRIMARY)
    info_row(android_panel, "Dispositivo", app_state["device"], "Móvil", PRIMARY)
    info_row(android_panel, "Versión Android", app_state["android"], "Android", PRIMARY)
    info_row(android_panel, "ADB", app_state["adb"], "USB", GREEN if app_state["adb"] == "Conectado" else PRIMARY)
    info_row(android_panel, "Perfil recomendado", app_state["recommended"], "Smart", PRIMARY)
    info_row(android_panel, "Modo activo", app_state["active_mode"], "Actual", PRIMARY)

    pc_panel = section_panel(columns, "PC", "Datos principales del equipo")
    pc_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=8)

    info_row(pc_panel, "RAM", app_state["ram"], "Memoria", PRIMARY)
    info_row(pc_panel, "Procesador", app_state["cpu"], "CPU", PRIMARY)
    info_row(pc_panel, "Monitor", app_state["monitor"], "Display", PRIMARY)
    info_row(pc_panel, "Teclado", app_state["keyboard"], "Keyboard", PRIMARY)
    info_row(pc_panel, "Mouse", app_state["mouse"], "Mouse", PRIMARY)
    info_row(pc_panel, "Sistema", app_state["system"], "Windows", PRIMARY)
    info_row(pc_panel, "Optimización PC", app_state["pc_optimization"], "Estado", PRIMARY)
    info_row(pc_panel, "Última optimización", app_state["last_optimization"], "Registro", PRIMARY)

    panel = panel_frame(content_frame)
    panel.pack(fill="x", pady=(22, 0), padx=8)

    ctk.CTkLabel(panel, text="Acciones principales", text_color=TEXT, font=("Segoe UI Black", 20)).pack(anchor="w", padx=22, pady=(20, 4))
    ctk.CTkLabel(panel, text="El HUD DaniVex funciona en tiempo real solo encima de scrcpy", text_color=SUBTEXT, font=("Segoe UI", 13)).pack(anchor="w", padx=22, pady=(0, 8))

    row = ctk.CTkFrame(panel, fg_color="transparent")
    row.pack(fill="x", padx=22, pady=(0, 22))
    row.grid_columnconfigure((0, 1), weight=1)

    action_button(row, "Iniciar recomendado", start_recommended_mode).grid(row=0, column=0, sticky="ew", padx=6)
    action_button(row, "Reparar ADB", repair_adb, CARD).grid(row=0, column=1, sticky="ew", padx=6)

def page_mobilador():
    title_block(content_frame, "Modo legado avanzado", "Selecciona un modo heredado para jugar desde tu móvil en PC")

    grid = ctk.CTkFrame(content_frame, fg_color="transparent")
    grid.pack(fill="both", expand=True)
    grid.grid_columnconfigure((0, 1), weight=1)

    modes = [
        ("Modo Suave", "Máxima estabilidad para PCs y Android de bajos recursos. Menor resolución, menor consumo y mejor fluidez.", "720p · 30 FPS · 1M", lambda: start_mode("Modo Suave")),
        ("Modo Standar", "Equilibrio entre calidad, FPS y estabilidad. Recomendado para la mayoría de usuarios.", "960p · 45 FPS · 2M", lambda: start_mode("Modo Standar")),
        ("Modo Ultra", "Más calidad visual y mejor experiencia. Ideal para PCs y móviles de gama media o superior.", "1280p · 60 FPS · 4M", lambda: start_mode("Modo Ultra")),
        ("Modo Máximo", "Máximo rendimiento posible. Puede aumentar consumo, temperatura y exigencia del sistema.", "1920p · 90 FPS · 8M", lambda: start_mode("Modo Máximo")),
    ]

    for i, mode in enumerate(modes):
        badge = "Activo" if app_state["active_mode"] == mode[0] else mode[2]
        option_card(grid, mode[0], mode[1], "Iniciar", mode[3], badge).grid(row=i // 2, column=i % 2, sticky="nsew", padx=8, pady=8)

    bottom = panel_frame(content_frame)
    bottom.pack(fill="x", padx=8, pady=(18, 0))

    ctk.CTkLabel(bottom, text="Control rápido", text_color=TEXT, font=("Segoe UI Black", 20)).pack(anchor="w", padx=22, pady=(20, 4))
    ctk.CTkLabel(bottom, text=f"Perfil recomendado actual: {last_recommendation}", text_color=SUBTEXT, font=("Segoe UI", 13)).pack(anchor="w", padx=22, pady=(0, 8))

    row = ctk.CTkFrame(bottom, fg_color="transparent")
    row.pack(fill="x", padx=22, pady=(0, 22))
    row.grid_columnconfigure((0, 1, 2), weight=1)

    action_button(row, "Iniciar recomendado", start_recommended_mode).grid(row=0, column=0, sticky="ew", padx=6)
    action_button(row, "HUD DaniVex", toggle_overlay, CARD).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(row, "Detener", disable_mobilador, CARD).grid(row=0, column=2, sticky="ew", padx=6)

def page_pc_optimization():
    title_block(content_frame, "Optimización PC", "Limpieza segura de temporales, caché y recursos básicos del sistema")

    grid = ctk.CTkFrame(content_frame, fg_color="transparent")
    grid.pack(fill="x")
    grid.grid_columnconfigure((0, 1, 2), weight=1)

    make_card(grid, "Estado optimización", app_state["pc_optimization"], "PC", PRIMARY).grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
    make_card(grid, "Última ejecución", app_state["last_optimization"], "Registro", PRIMARY).grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
    make_card(grid, "Memoria RAM", app_state["ram"], "Actual", PRIMARY).grid(row=0, column=2, sticky="nsew", padx=8, pady=8)

    options = ctk.CTkFrame(content_frame, fg_color="transparent")
    options.pack(fill="both", expand=True, pady=(14, 0))
    options.grid_columnconfigure((0, 1), weight=1)

    option_card(
        options,
        "Optimización segura",
        "Ejecuta limpieza de temporales, caché DNS, papelera y residuos básicos sin cerrar programas importantes.",
        "Ejecutar",
        optimize_pc,
        "Seguro"
    ).grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

    option_card(
        options,
        "Limpiar caché visual",
        "Actualiza el estado del launcher y prepara integración futura para limpieza avanzada.",
        "Aplicar",
        clean_temp_visual,
        "Preparado"
    ).grid(row=0, column=1, sticky="nsew", padx=8, pady=8)

    option_card(
        options,
        "Reparar ADB",
        "Reinicia el servidor ADB para solucionar errores de conexión USB con Android.",
        "Reparar",
        repair_adb,
        "USB"
    ).grid(row=1, column=0, sticky="nsew", padx=8, pady=8)

    option_card(
        options,
        "Restaurar estado normal",
        "Devuelve los indicadores del sistema a un estado normal dentro de DaniVex.",
        "Restaurar",
        restore_normal,
        "Normal"
    ).grid(row=1, column=1, sticky="nsew", padx=8, pady=8)

def page_settings():
    title_block(content_frame, "Ajustes", "Personalización visual e información del software")

    grid = ctk.CTkFrame(content_frame, fg_color="transparent")
    grid.pack(fill="both", expand=True)
    grid.grid_columnconfigure((0, 1), weight=1)

    make_card(grid, "Nombre de ventana", "DaniVex", "Activo", PRIMARY).grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
    make_card(grid, "Tema visual", app_state["theme"], "Premium", PRIMARY).grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
    make_card(grid, "Monitor", app_state["monitor"], "Realtime", GREEN).grid(row=1, column=0, sticky="nsew", padx=8, pady=8)
    make_card(grid, "Color principal", app_state["accent"], "Marca", PRIMARY).grid(row=1, column=1, sticky="nsew", padx=8, pady=8)

    option_card(grid, "HUD DaniVex", "Solo aparece cuando scrcpy esta activo. Actualiza estado, FPS y temperatura durante la sesion.", "Activar/Desactivar", toggle_overlay, "HUD").grid(row=2, column=0, sticky="nsew", padx=8, pady=8)
    option_card(grid, "Animaciones", f"Estado actual: {'Activadas' if app_state['animations'] else 'Desactivadas'}", "Cambiar", lambda: toggle_setting("animations"), "UI").grid(row=2, column=1, sticky="nsew", padx=8, pady=8)
    option_card(grid, "Restaurar visual", "Restaura la apariencia premium minimal de DANIVEX.", "Restaurar", reset_visual_settings, "Sistema").grid(row=3, column=0, sticky="nsew", padx=8, pady=8)
    option_card(grid, "Información", "RC3 · DaniVex · Perfiles, WiFi guiado, diagnostico y logs internos", "OK", lambda: show_toast("DaniVex RC3", PRIMARY), "Versión").grid(row=3, column=1, sticky="nsew", padx=8, pady=8)


def page_information():
    title_block(content_frame, "Información", "Guía rápida para usar DaniVex correctamente")

    intro = panel_frame(content_frame)
    intro.pack(fill="x", padx=8, pady=(0, 8))

    ctk.CTkLabel(
        intro,
        text="Guía de uso rápido",
        text_color=TEXT,
        font=("Segoe UI Black", 22)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    ctk.CTkLabel(
        intro,
        text="Sigue estos pasos para conectar tu móvil, iniciar un modo y usar el HUD DaniVex.",
        text_color=SUBTEXT,
        font=("Segoe UI", 13),
        wraplength=820,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 20))

    grid = ctk.CTkFrame(content_frame, fg_color="transparent")
    grid.pack(fill="both", expand=True)
    grid.grid_columnconfigure((0, 1), weight=1)

    option_card(
        grid,
        "1. Conecta el móvil por USB",
        "Usa un cable USB que sirva para transferencia de datos. Algunos cables solo cargan y no permiten detectar el dispositivo.",
        "Entendido",
        lambda: show_toast("Usa un cable USB de datos", PRIMARY),
        "Paso 1"
    ).grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

    option_card(
        grid,
        "2. Activa Depuración USB",
        "En Android activa Opciones de desarrollador y luego Depuración USB. Cuando salga el aviso en el móvil, pulsa Permitir.",
        "Entendido",
        lambda: show_toast("Acepta la depuración USB en el móvil", PRIMARY),
        "Paso 2"
    ).grid(row=0, column=1, sticky="nsew", padx=8, pady=8)

    option_card(
        grid,
        "3. Revisa Inicio",
        "En Inicio verás la información separada: Android a la izquierda y PC a la derecha. Si todo está correcto, el estado debe aparecer ON.",
        "Ver Inicio",
        lambda: render_page("Inicio"),
        "Estado"
    ).grid(row=1, column=0, sticky="nsew", padx=8, pady=8)

    option_card(
        grid,
        "4. Elige un perfil",
        "Aplica un perfil DaniVex y pulsa Iniciar. Al abrir scrcpy aparecerá el HUD DaniVex.",
        "Ver perfiles",
        lambda: render_page("Perfiles"),
        "Perfiles"
    ).grid(row=1, column=1, sticky="nsew", padx=8, pady=8)

    option_card(
        grid,
        "5. HUD DaniVex",
        "El HUD solo aparece cuando DaniVex esta ejecutando scrcpy. Puedes moverlo arrastrandolo con el mouse.",
        "HUD",
        lambda: show_toast("El HUD aparece solo con scrcpy abierto", PRIMARY),
        "HUD"
    ).grid(row=2, column=0, sticky="nsew", padx=8, pady=8)

    option_card(
        grid,
        "6. Si no detecta el móvil",
        "Prueba otro cable, cambia el modo USB, acepta permisos ADB o usa el botón Reparar ADB. También revisa que los drivers estén instalados.",
        "Reparar ADB",
        repair_adb,
        "Ayuda"
    ).grid(row=2, column=1, sticky="nsew", padx=8, pady=8)

    tips = panel_frame(content_frame)
    tips.pack(fill="x", padx=8, pady=(18, 0))

    ctk.CTkLabel(
        tips,
        text="Recomendaciones",
        text_color=TEXT,
        font=("Segoe UI Black", 20)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    ctk.CTkLabel(
        tips,
        text=(
            "• Para PCs muy bajas usa Modo Suave.\n"
            "• Para la mayoría de usuarios usa Modo Standar.\n"
            "• Para mejor calidad usa Modo Ultra.\n"
            "• Modo Máximo puede consumir más recursos y calentar más el móvil.\n"
            "• Si el HUD marca temperatura alta, baja el modo o deja descansar el dispositivo.\n"
            "• Si sientes delay, prueba otro puerto USB o baja resolución/FPS."
        ),
        text_color=SUBTEXT,
        font=("Segoe UI", 13),
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 22))

    controls = panel_frame(content_frame)
    controls.pack(fill="x", padx=8, pady=(18, 0))

    ctk.CTkLabel(
        controls,
        text="Controles importantes de scrcpy",
        text_color=TEXT,
        font=("Segoe UI Black", 20)
    ).pack(anchor="w", padx=22, pady=(20, 4))

    ctk.CTkLabel(
        controls,
        text=(
            "ATAJOS PRINCIPALES\n"
            "• Entrar a pantalla completa: Alt + F\n"
            "• También puedes entrar con doble clic sobre la ventana de scrcpy\n"
            "• Salir de pantalla completa: Alt + F nuevamente\n"
            "• Salir rápido de pantalla completa: Esc\n"
            "\n"
            "MOUSE Y TECLADO\n"
            "• Liberar mouse / capturar mouse: Ctrl + Shift + M\n"
            "• Si el mouse queda atrapado: Ctrl + Shift + M y luego Alt + Tab\n"
            "• Cambiar a otra ventana de Windows: Alt + Tab\n"
            "• Volver al launcher: Alt + Tab hasta seleccionar DaniVex\n"
            "\n"
            "CERRAR O SALIR\n"
            "• Cerrar scrcpy: Alt + F4 o usar Detener en DaniVex\n"
            "• Si scrcpy se cierra, el HUD DaniVex se cierra automáticamente\n"
            "\n"
            "PROBLEMAS COMUNES\n"
            "• Si el teclado no responde: desconecta y vuelve a conectar el USB, luego reabre el modo\n"
            "• Si no aparece el permiso ADB: desactiva y activa nuevamente Depuración USB en el móvil\n"
            "• Si hay delay: usa Modo Suave o Modo Standar y cambia de puerto USB\n"
            "• El HUD DaniVex se puede mover arrastrándolo con el mouse"
        ),
        text_color=SUBTEXT,
        font=("Segoe UI", 13),
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 22))


# =========================================================
# RC3 UX - ACCIONES Y PANTALLAS
# =========================================================

RELEASE_VERSION = "Version 0.0.0.1"

def select_profile_rc2(profile_name):
    app_state["profile_editor_selected"] = safe_profile_name(profile_name)
    set_action_status("Perfiles", "Seleccionar perfil", "--", f"Perfil activo en UI: {app_state['profile_editor_selected']}")
    render_page("Perfiles")

def launch_selected_profile():
    selected = app_state.get("profile_editor_selected") or active_profile_name()
    start_mode(selected)

def clear_old_wifi_connections():
    command = "adb disconnect"

    if not adb_exists():
        set_action_status("Conexion", command, "No se encontro adb.exe", "No se pudieron limpiar conexiones")
        show_toast("No se encontro adb.exe", RED)
        render_page(current_page)
        return

    try:
        result = ADB_SERVICE.disconnect()
        output = (result.stdout or "").strip()
        app_state["wifi_target"] = "--"
        app_state["wifi_status"] = "Conexiones WiFi antiguas limpiadas"
        set_action_status("Conexion", command, output or "--", app_state["wifi_status"])
        write_technical_log("WiFi disconnect all", [output])
        show_toast("Conexiones WiFi limpiadas", GREEN)
    except Exception as exc:
        set_action_status("Conexion", command, str(exc), "No se pudieron limpiar conexiones")
        write_technical_log("WiFi disconnect failed", [str(exc)])
        show_toast("No se pudieron limpiar conexiones", RED)

    render_page(current_page)

def duplicate_selected_profile():
    selected = app_state.get("profile_editor_selected") or active_profile_name()
    profiles = PROFILE_STORE.load()
    resolved = safe_profile_name(selected)

    if resolved not in profiles:
        show_toast("Perfil no encontrado", RED)
        render_page("Perfiles")
        return

    source = PROFILE_STORE.get_profile_for_edit(resolved)
    base_name = f"{source.get('name', resolved)} Copia"
    new_name = base_name
    index = 2
    while new_name in profiles:
        new_name = f"{base_name} {index}"
        index += 1

    new_profile = copy.deepcopy(source)
    new_profile["name"] = new_name
    new_profile["description"] = f"Duplicado DaniVex de {source.get('name', resolved)}."
    profiles[new_name] = new_profile
    PROFILE_STORE.save(profiles)
    app_state["profile_editor_selected"] = new_name
    set_action_status("Perfiles", "Duplicar perfil", "--", f"Perfil duplicado: {new_name}")
    write_technical_log("Profile duplicated", [resolved, new_name])
    show_toast("Perfil duplicado", GREEN)
    render_page("Perfiles")

def delete_selected_profile():
    selected = app_state.get("profile_editor_selected") or active_profile_name()
    profiles = PROFILE_STORE.load()
    resolved = safe_profile_name(selected)

    if resolved not in profiles:
        show_toast("Perfil no encontrado", RED)
        render_page("Perfiles")
        return

    if len(profiles) <= 1:
        show_toast("Debe quedar al menos un perfil", YELLOW)
        render_page("Perfiles")
        return

    confirmed = messagebox.askyesno(
        "DaniVex",
        f"Eliminar el perfil '{resolved}'?\n\nLos perfiles exportados no se borran.",
        parent=app,
    )
    if not confirmed:
        set_action_status("Perfiles", "Eliminar perfil", "--", "Eliminacion cancelada")
        show_toast("Eliminacion cancelada", YELLOW)
        render_page("Perfiles")
        return

    profiles.pop(resolved, None)
    PROFILE_STORE.save(profiles)
    app_state["profile_editor_selected"] = next(iter(profiles.keys()))
    set_action_status("Perfiles", "Eliminar perfil", "--", f"Perfil eliminado: {resolved}")
    write_technical_log("Profile deleted", [resolved])
    show_toast("Perfil eliminado", GREEN)
    render_page("Perfiles")

def set_log_filter_current_page(value):
    app_state["log_filter"] = value
    app_state["log_view_cleared"] = False
    set_action_status("Logs internos", f"Filtro {value}", "--", f"Vista: {value}")
    render_page(current_page)

def clear_log_view_current_page():
    app_state["log_view_cleared"] = True
    set_action_status("Logs internos", "Limpiar vista", "--", "Vista de logs limpiada")
    show_toast("Vista de logs limpiada", PRIMARY)
    render_page(current_page)

def profile_extra_value(profile, option):
    video = profile_section_data(profile, "video")
    audio = profile_section_data(profile, "audio")
    screen = profile_section_data(profile, "screen")
    controls = profile_section_data(profile, "controls")
    mapped = {
        "--fullscreen": "Activado" if screen.get("fullscreen") else "",
        "--crop": screen.get("crop", ""),
        "--display-dpi": screen.get("dpi", ""),
        "--window-width": screen.get("window_width", ""),
        "--window-height": screen.get("window_height", ""),
        "--video-codec": "" if str(video.get("codec", "auto")).lower() == "auto" else video.get("codec", ""),
        "--video-encoder": "" if str(video.get("encoder", "auto")).lower() == "auto" else video.get("encoder", ""),
        "--audio-codec": "" if str(audio.get("codec", "auto")).lower() == "auto" else audio.get("codec", ""),
        "--keyboard": controls.get("keyboard", ""),
        "--mouse": controls.get("mouse", ""),
    }
    if option in mapped and mapped[option]:
        return mapped[option]

    prefix = f"{option}="
    for arg in profile.get("extra_args", []):
        text = str(arg)
        if text == option:
            return "Activado"
        if text.startswith(prefix):
            return text.split("=", 1)[1] or "--"
    return "--"

def profile_mode_label(profile):
    if not profile.get("video_enabled", True):
        return "Control"
    if profile.get("low_latency"):
        return "Baja latencia"
    return "Calidad estable"

def rc2_status_color():
    if app_state.get("status") == "ON":
        return GREEN
    if "offline" in str(app_state.get("adb", "")).lower() or "error" in str(app_state.get("adb", "")).lower():
        return RED
    return YELLOW

def rc2_small_stat(parent, title, value, color=TEXT):
    item = ctk.CTkFrame(parent, fg_color="transparent")
    ctk.CTkLabel(item, text=title, text_color=MUTED, font=("Segoe UI", 11)).pack(anchor="w")
    ctk.CTkLabel(
        item,
        text=display_profile_text(value),
        text_color=TEXT if color == TEXT else readable_accent_on_surface(color),
        font=("Segoe UI Semibold", 17),
        wraplength=180,
        justify="left",
    ).pack(anchor="w", pady=(2, 0))
    return item

def rc2_section_title(parent, title, subtitle=None):
    ctk.CTkLabel(parent, text=title, text_color=TEXT, font=("Segoe UI Semibold", 21 if IS_MODERN_THEME else 20)).pack(anchor="w", padx=24, pady=(22, 4))
    if subtitle:
        ctk.CTkLabel(parent, text=display_profile_text(subtitle), text_color=SUBTEXT, font=("Segoe UI", 12), wraplength=900, justify="left").pack(anchor="w", padx=24, pady=(0, 14))

SETTINGS_MAX_SIZE_VALUES = ["Auto", "720", "960", "1024", "1280", "1600", "1920", "2160"]

def settings_profile_context():
    selected = app_state.get("profile_editor_selected") or active_profile_name()
    return selected, active_profile_data(selected, for_edit=True)

def ensure_profile_v2_sections(profile):
    data = copy.deepcopy(profile or {})
    data["schema_version"] = 2
    for section in ("video", "audio", "screen", "controls", "connection", "hud", "advanced"):
        if not isinstance(data.get(section), dict):
            data[section] = {}
    return data

def sync_profile_settings_fields(profile):
    video = profile_section_data(profile, "video")
    audio = profile_section_data(profile, "audio")
    screen = profile_section_data(profile, "screen")
    advanced = profile_section_data(profile, "advanced")

    max_size = parse_int_field(screen.get("max_size", video.get("max_size", profile.get("max_size", 0))), 0)
    resolution = str(screen.get("resolution") or video.get("resolution") or ("Auto" if max_size <= 0 else f"{max_size}p"))
    fps = parse_int_field(video.get("fps", profile.get("fps", 60)), 60)

    video["fps"] = fps
    video["bitrate"] = str(video.get("bitrate") or profile.get("bitrate") or "6M")
    video["max_size"] = max_size
    video["resolution"] = resolution
    audio["bitrate"] = str(audio.get("bitrate") or profile.get("audio_bit_rate") or "96K")
    screen["max_size"] = max_size
    screen["resolution"] = resolution

    profile["video"] = video
    profile["audio"] = audio
    profile["screen"] = screen
    profile["advanced"] = advanced
    profile["fps"] = fps
    profile["bitrate"] = video["bitrate"]
    profile["max_size"] = max_size
    profile["resolution"] = resolution
    profile["video_enabled"] = bool(video.get("enabled", profile.get("video_enabled", True)))
    profile["audio_enabled"] = bool(audio.get("enabled", profile.get("audio_enabled", True)))
    profile["audio_bit_rate"] = audio["bitrate"]
    profile["low_latency"] = bool(video.get("low_latency", profile.get("low_latency", False)))
    profile["extra_args"] = list(advanced.get("extra_args", profile.get("extra_args", [])) or [])
    profile.setdefault("compatibility", ["Legacy", "Modern"])
    profile.setdefault("name", profile.get("display_name") or "Perfil Personalizado")
    profile.setdefault("display_name", profile.get("name"))
    return profile

def save_profile_settings_page(selected, profile, page_name, on_success=None):
    data = sync_profile_settings_fields(profile)
    field_errors, field_warnings = validate_profile_fields(data)
    advanced_errors, advanced_warnings = validate_advanced_profile_fields(data)
    errors = field_errors + advanced_errors
    warnings = field_warnings + advanced_warnings

    if errors:
        set_action_status(page_name, "Guardar cambios", " ".join(errors), "No se guardaron los ajustes")
        show_toast("Revisa los ajustes", RED)
        render_page(page_name)
        return None

    saved_name = PROFILE_STORE.save_profile(selected, data)
    app_state["profile_editor_selected"] = saved_name

    if on_success:
        try:
            on_success(saved_name)
        except Exception as exc:
            warnings.append(f"No se pudo guardar ajuste externo: {exc}")

    try:
        command_summary = shorten_text("scrcpy.exe " + " ".join(SCRCPY_SERVICE.profile_to_args(data)), 220)
    except Exception:
        command_summary = "Perfil guardado"

    status = "Cambios guardados"
    if warnings:
        status += " con aviso"
    set_action_status(saved_name, command_summary, " ".join(warnings) if warnings else "--", status)
    write_technical_log(f"{page_name} settings saved", [saved_name, command_summary] + warnings)
    show_toast(status, YELLOW if warnings else GREEN)
    render_page(page_name)
    return saved_name

def normalize_window_dimension(value):
    text = str(value or "").strip()
    if text in ("", "0"):
        return "0"
    normalized = normalize_optional_int_text(text, 0, 10000)
    if normalized is None:
        return None
    if normalized != "0" and int(normalized) < 200:
        return None
    return normalized

def fps_settings_recommendation(value):
    fps = int(round(float(value or 1)))
    if fps <= 30:
        return "Bajo consumo."
    if fps <= 60:
        return "Recomendado."
    if fps <= 90:
        return "Fluidez alta."
    if fps <= 120:
        return "Competitivo."
    if fps <= 144:
        return "Alta frecuencia."
    return "Extremo."

def bitrate_settings_recommendation(value):
    bitrate = int(round(float(value or 1)))
    if bitrate <= 3:
        return "Bajo consumo."
    if bitrate <= 8:
        return "Recomendado."
    if bitrate <= 16:
        return "Streaming OBS/TikTok."
    if bitrate <= 30:
        return "Alta calidad."
    return "Extremo / experimental. Puede aumentar latencia o cortes."

def max_size_from_label(value):
    text = str(value or "Auto").strip()
    return 0 if text == "Auto" else parse_int_field(text, 0)

def max_size_to_label(value):
    size = parse_int_field(value, 0)
    label = "Auto" if size <= 0 else str(size)
    return label if label in SETTINGS_MAX_SIZE_VALUES else "Auto"

def clear_widget_children(parent):
    for widget in list(parent.winfo_children()):
        try:
            widget.destroy()
        except Exception:
            pass

def settings_panel_shell(parent, categories, title=None, subtitle=None):
    panel = panel_frame(parent)
    panel.pack(fill="x", padx=4, pady=(0, 18))
    if title:
        rc2_section_title(panel, title, subtitle)

    layout = ctk.CTkFrame(panel, fg_color="transparent")
    layout.pack(fill="x", padx=get_card_padding(), pady=(0 if title else get_section_gap(), get_card_padding()))
    layout.grid_columnconfigure(0, weight=0)
    layout.grid_columnconfigure(1, weight=1)

    rail = ctk.CTkFrame(layout, fg_color=CARD, corner_radius=ROW_RADIUS, border_width=BORDER_WIDTH, border_color=BORDER)
    rail.grid(row=0, column=0, sticky="ns", padx=(0, get_section_gap()))
    nav_buttons = {}
    active_category = {"value": categories[0] if categories else ""}
    render_request = {"token": 0}
    for index, label in enumerate(categories):
        button = ctk.CTkButton(
            rail,
            text=label,
            text_color=TEXT,
            fg_color="transparent",
            hover_color=CARD_HOVER,
            corner_radius=BUTTON_RADIUS,
            font=("Segoe UI Semibold", get_font_size(12)),
            width=150,
            height=38,
            anchor="w",
        )
        button.pack(fill="x", padx=8, pady=(8 if index == 0 else 4, 8 if index == len(categories) - 1 else 4))
        nav_buttons[label] = button

    editor = ctk.CTkFrame(layout, fg_color="transparent")
    editor.grid(row=0, column=1, sticky="nsew")
    editor.grid_columnconfigure(0, weight=1)

    def set_active_nav(category):
        active_category["value"] = category
        for label, button in nav_buttons.items():
            active = label == category
            button.configure(
                fg_color=PRIMARY if active else "transparent",
                hover_color=PRIMARY_DARK if active else CARD_HOVER,
                text_color=readable_text_color(PRIMARY) if active else TEXT,
            )

    def bind_renderer(renderer, initial=None):
        def activate(category):
            render_request["token"] += 1
            token = render_request["token"]
            set_active_nav(category)

            def render_now():
                if token != render_request["token"]:
                    return
                try:
                    clear_widget_children(editor)
                    renderer(category)
                except Exception as exc:
                    try:
                        write_technical_log("Settings section render failed", [category, str(exc)])
                    except Exception:
                        pass
                    show_toast("No se pudo abrir la sección", RED)

            try:
                editor.after(1, render_now)
            except Exception:
                render_now()

        for label, button in nav_buttons.items():
            button.configure(command=lambda value=label: activate(value))

        first = initial if initial in categories else (categories[0] if categories else "")
        if first:
            activate(first)

    return panel, editor, bind_renderer

def settings_row(parent, title, description, row):
    frame = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=ROW_RADIUS, border_width=BORDER_WIDTH, border_color=BORDER)
    frame.grid(row=row, column=0, sticky="ew", padx=0, pady=(0, get_section_gap()))
    frame.grid_columnconfigure(0, weight=1)
    frame.grid_columnconfigure(1, weight=2)

    text_box = ctk.CTkFrame(frame, fg_color="transparent")
    text_box.grid(row=0, column=0, sticky="nsew", padx=(16, 10), pady=12)
    ctk.CTkLabel(text_box, text=title, text_color=TEXT, font=("Segoe UI Semibold", get_font_size(13))).pack(anchor="w")
    ctk.CTkLabel(
        text_box,
        text=description,
        text_color=SUBTEXT,
        font=("Segoe UI", get_font_size(11)),
        wraplength=320,
        justify="left",
    ).pack(anchor="w", pady=(2, 0))

    control_box = ctk.CTkFrame(frame, fg_color="transparent")
    control_box.grid(row=0, column=1, sticky="ew", padx=(8, 16), pady=12)
    control_box.grid_columnconfigure(0, weight=1)
    return control_box

def settings_slider_row(parent, title, description, value, from_, to, row, formatter, recommendation=None, steps=None):
    control_box = settings_row(parent, title, description, row)
    top = ctk.CTkFrame(control_box, fg_color="transparent")
    top.grid(row=0, column=0, sticky="ew")
    top.grid_columnconfigure(0, weight=1)
    value_label = ctk.CTkLabel(top, text=formatter(value), text_color=readable_accent_on_surface(PRIMARY), font=("Segoe UI Semibold", get_font_size(13)))
    value_label.grid(row=0, column=1, sticky="e")
    rec_label = ctk.CTkLabel(
        control_box,
        text=recommendation(value) if recommendation else "",
        text_color=MUTED,
        font=("Segoe UI", get_font_size(10)),
        wraplength=430,
        justify="left",
    )
    rec_label.grid(row=1, column=0, sticky="w", pady=(0, 6))
    slider = ctk.CTkSlider(
        control_box,
        from_=from_,
        to=to,
        number_of_steps=steps,
        progress_color=PRIMARY,
        button_color=PRIMARY,
        button_hover_color=PRIMARY_DARK,
        fg_color=CARD_HOVER,
    )
    slider.grid(row=2, column=0, sticky="ew")

    def update_value(raw):
        numeric = float(raw)
        value_label.configure(text=formatter(numeric))
        if recommendation:
            rec_label.configure(text=recommendation(numeric))

    slider.configure(command=update_value)
    slider.set(float(value))
    return slider

def settings_switch_row(parent, title, description, value, row):
    control_box = settings_row(parent, title, description, row)
    variable = BooleanVar(value=bool(value))
    switch = ctk.CTkSwitch(
        control_box,
        text="Activado" if bool(value) else "Desactivado",
        variable=variable,
        progress_color=PRIMARY,
        button_color="#FFFFFF",
        button_hover_color=CARD_HOVER,
        text_color=TEXT,
        font=("Segoe UI Semibold", get_font_size(12)),
    )
    switch.configure(command=lambda: switch.configure(text="Activado" if variable.get() else "Desactivado"))
    switch.grid(row=0, column=0, sticky="e")
    return variable

def settings_option_row(parent, title, description, value, values, row):
    control_box = settings_row(parent, title, description, row)
    variable = StringVar(value=value if value in values else values[0])
    menu = ctk.CTkOptionMenu(
        control_box,
        values=values,
        variable=variable,
        height=get_button_height(),
        corner_radius=BUTTON_RADIUS,
        fg_color=CARD_HOVER,
        button_color=PRIMARY,
        button_hover_color=PRIMARY_DARK,
        text_color=TEXT,
    )
    menu.grid(row=0, column=0, sticky="ew")
    return variable

def settings_entry_row(parent, title, description, value, row, placeholder=""):
    control_box = settings_row(parent, title, description, row)
    entry = ctk.CTkEntry(
        control_box,
        height=get_button_height(),
        corner_radius=BUTTON_RADIUS,
        fg_color=CARD_HOVER,
        border_color=BORDER,
        border_width=BORDER_WIDTH,
        text_color=TEXT,
        placeholder_text=placeholder,
    )
    entry.insert(0, str(value if value is not None else ""))
    entry.grid(row=0, column=0, sticky="ew")
    return entry

def settings_metrics_row(parent, selected_metrics, row):
    control_box = settings_row(
        parent,
        "Metricas visibles",
        "Elige que datos aparecen en el HUD durante la sesion.",
        row,
    )
    control_box.grid_columnconfigure((0, 1, 2), weight=1)
    variables = {}
    normalized = set(normalize_hud_metrics(selected_metrics))
    for index, (metric_key, metric_label) in enumerate(HUD_METRIC_LABELS):
        variable = BooleanVar(value=metric_key in normalized)
        variables[metric_key] = variable
        ctk.CTkCheckBox(
            control_box,
            text=metric_label,
            variable=variable,
            fg_color=PRIMARY,
            hover_color=PRIMARY_DARK,
            text_color=TEXT,
            font=("Segoe UI", get_font_size(11)),
        ).grid(row=index // 3, column=index % 3, sticky="w", padx=4, pady=4)
    return variables

def render_settings_hud_section(parent, selected, profile, page_name):
    hud = profile_section_data(profile, "hud")
    stored_hud = app_state.get("hud_config") or HUD_CONFIG or {}
    opacity_value = normalize_opacity(hud.get("opacity", stored_hud.get("opacity", 0.94))) or 0.94
    position_value = str(hud.get("position") or stored_hud.get("position") or "top_left").replace("-", "_")
    size_value = str(hud.get("size") or stored_hud.get("size") or "normal")
    metrics_value = hud.get("metrics") or stored_hud.get("metrics") or ["fps", "bitrate", "connection", "profile"]

    opacity_slider = settings_slider_row(
        parent,
        "Opacidad HUD",
        "Controla la visibilidad del HUD DaniVex durante la sesion.",
        opacity_value,
        0.5,
        1.0,
        0,
        opacity_label,
        lambda value: "Mas visible." if float(value) >= 0.85 else "Mas discreto.",
        50,
    )
    position_var = settings_option_row(
        parent,
        "Posicion",
        "Ubicacion inicial del HUD al iniciar una sesion.",
        HUD_POSITION_LABEL_BY_VALUE.get(position_value, "Superior izquierda"),
        list(HUD_POSITION_VALUE_BY_LABEL.keys()),
        1,
    )
    size_var = settings_option_row(
        parent,
        "Tamano",
        "Escala visual del HUD compacto y expandido.",
        HUD_SIZE_LABEL_BY_VALUE.get(size_value, "Normal"),
        list(HUD_SIZE_VALUE_BY_LABEL.keys()),
        2,
    )
    metric_vars = settings_metrics_row(parent, metrics_value, 3)

    def save_hud_settings():
        global HUD_CONFIG

        data = ensure_profile_v2_sections(profile)
        hud_data = profile_section_data(data, "hud")
        hud_data.update({
            "opacity": round(float(opacity_slider.get()), 2),
            "position": HUD_POSITION_VALUE_BY_LABEL.get(position_var.get(), "top_left"),
            "size": HUD_SIZE_VALUE_BY_LABEL.get(size_var.get(), "normal"),
            "metrics": normalize_hud_metrics([key for key, variable in metric_vars.items() if variable.get()]),
        })
        data["hud"] = hud_data

        def save_hud_store(_saved_name):
            global HUD_CONFIG
            stored = HUD_CONFIG_STORE.load()
            stored.update({
                "opacity": hud_data["opacity"],
                "position": hud_data["position"],
                "size": hud_data["size"],
                "metrics": hud_data["metrics"],
            })
            HUD_CONFIG = HUD_CONFIG_STORE.save(stored)
            app_state["hud_config"] = HUD_CONFIG
            config_data = PERSONALIZATION_STORE.load()
            config_data["hud"] = HUD_CONFIG
            PERSONALIZATION_STORE.save(config_data)

        save_profile_settings_page(selected, data, page_name, on_success=save_hud_store)

    return save_hud_settings

def rc2_profile_card(parent, profile_name, profile):
    summary = profile_summary_values(profile)
    active_mode = app_state.get("active_mode")
    active_running_profile = (
        active_mode
        and active_mode not in ("--", "Sin modo activo")
        and safe_profile_name(active_mode) == profile_name
    )
    active = app_state.get("profile_editor_selected") == profile_name or active_running_profile
    shell, frame = elevated_card(parent, ROW_RADIUS)
    frame.configure(border_color=PRIMARY if active else BORDER)

    ctk.CTkLabel(frame, text=display_profile_name(profile.get("name", profile_name)), text_color=TEXT, font=("Segoe UI Semibold", 15)).pack(anchor="w", padx=14, pady=(12, 2))
    if profile.get("favorite"):
        ctk.CTkLabel(frame, text="Favorito", text_color=readable_accent_on_surface(PRIMARY), font=("Segoe UI Semibold", 10)).pack(anchor="w", padx=14, pady=(0, 2))
    ctk.CTkLabel(frame, text=display_profile_text(shorten_text(profile.get("description", ""), 95)), text_color=SUBTEXT, font=("Segoe UI", 11), wraplength=260, justify="left").pack(anchor="w", padx=14, pady=(0, 8))

    meta = f"{summary['fps']} | {summary['bitrate']} | {profile_mode_label(profile)} | {summary['codec']} | {summary['compatibility']}"
    ctk.CTkLabel(frame, text=meta, text_color=MUTED, font=("Segoe UI", 10), wraplength=260, justify="left").pack(anchor="w", padx=14, pady=(0, 8))

    ctk.CTkButton(
        frame,
        text="Seleccionar",
        height=30,
        corner_radius=BUTTON_RADIUS,
        fg_color=PRIMARY if active else CARD_HOVER,
        hover_color=PRIMARY_DARK,
        text_color=readable_text_color(PRIMARY) if active else TEXT,
        font=("Segoe UI Semibold", 11),
        command=lambda value=profile_name: select_profile_rc2(value),
    ).pack(fill="x", padx=14, pady=(0, 12))
    return shell

def render_control_sin_video_quick_panel(parent, pady=(0, 18)):
    panel = panel_frame(parent)
    panel.pack(fill="x", padx=4, pady=pady)
    rc2_section_title(panel, "Control sin video", "Acceso rápido para controlar sin transmitir imagen.")

    buttons = ctk.CTkFrame(panel, fg_color="transparent")
    buttons.pack(fill="x", padx=get_card_padding(), pady=(0, get_card_padding()))
    buttons.grid_columnconfigure((0, 1), weight=1)
    action_button(buttons, "Iniciar control sin video", lambda: start_mode("Control sin video")).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Configuración avanzada", lambda: render_page("Configuración"), CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=(6, 0))
    return panel

def page_rc2_inicio():
    selected_name = app_state.get("profile_editor_selected") or safe_profile_name(last_recommendation)
    profile = active_profile_data(selected_name)
    summary = profile_summary_values(profile)
    status_color = rc2_status_color()

    title_block(content_frame, "Inicio", "Estado principal para jugar, transmitir o controlar sin ruido técnico.")

    hero = panel_frame(content_frame)
    hero.configure(border_color=mix_hex_color(PRIMARY, BORDER, 0.48))
    hero.pack(fill="x", padx=4, pady=(0, get_section_gap()))
    hero.grid_columnconfigure(0, weight=4)
    hero.grid_columnconfigure(1, weight=2)

    left = ctk.CTkFrame(hero, fg_color="transparent")
    pad = get_card_padding()
    left.grid(row=0, column=0, sticky="nsew", padx=pad + 6, pady=pad + 4)

    state_row = ctk.CTkFrame(left, fg_color="transparent")
    state_row.pack(anchor="w", fill="x")
    status_dot_label(state_row, status_color, 15).pack(side="left", padx=(0, 8))
    ctk.CTkLabel(state_row, text=app_state.get("device") or "Esperando dispositivo", text_color=TEXT, font=("Segoe UI Semibold", 31 if IS_MODERN_THEME else 29), wraplength=620, justify="left").pack(side="left", anchor="w")

    ctk.CTkLabel(
        left,
        text=f"{app_state['adb']}  ·  {app_state['android']}",
        text_color=readable_accent_on_surface(status_color, PANEL),
        font=("Segoe UI", 13),
        wraplength=620,
        justify="left",
    ).pack(anchor="w", pady=(8, 0))
    ctk.CTkLabel(left, text=f"Perfil actual: {display_profile_name(profile.get('name', selected_name))}", text_color=SUBTEXT, font=("Segoe UI Semibold", get_font_size(14)), wraplength=620, justify="left").pack(anchor="w", pady=(get_spacing(0.9), 0))

    buttons = ctk.CTkFrame(left, fg_color="transparent")
    buttons.pack(fill="x", pady=(get_spacing(1.2), 0))
    buttons.grid_columnconfigure((0, 1), weight=1)
    action_button(buttons, "Iniciar DaniVex", launch_selected_profile).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Detener", disable_mobilador, RED).grid(row=0, column=1, sticky="ew", padx=(6, 0))

    right = ctk.CTkFrame(hero, fg_color="transparent")
    right.grid(row=0, column=1, sticky="nsew", padx=(0, pad + 6), pady=pad + 4)
    right.grid_columnconfigure(0, weight=1)

    make_card(right, "USB/WiFi", connection_mode_text(), "Conexión", BLUE if connection_mode_text() == "WiFi" else status_color).grid(row=0, column=0, sticky="ew", pady=(0, 8))
    make_card(right, "FPS", summary["fps"], "Fluidez", PRIMARY).grid(row=1, column=0, sticky="ew", pady=(0, 8))
    make_card(right, "Bitrate", summary["bitrate"], "Video", BLUE).grid(row=2, column=0, sticky="ew")

    render_control_sin_video_quick_panel(content_frame, pady=(0, get_section_gap()))

def page_rc2_conexion():
    title_block(content_frame, "Conexión", "USB, ADB y WiFi Guiado en un flujo limpio.")

    panel = panel_frame(content_frame)
    panel.pack(fill="x", padx=4, pady=(0, 18))
    rc2_section_title(panel, "Estado", None)

    grid = ctk.CTkFrame(panel, fg_color="transparent")
    grid.pack(fill="x", padx=18, pady=(0, 18))
    grid.grid_columnconfigure((0, 1, 2, 3), weight=1)
    make_card(grid, "ADB", app_state["adb"], "Estado", rc2_status_color()).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    make_card(grid, "USB", "Listo" if app_state["status"] == "ON" else "Esperando", "Cable", GREEN if app_state["status"] == "ON" else YELLOW).grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    make_card(grid, "WiFi", connection_mode_text(), "Ruta", GREEN if connection_mode_text() == "WiFi" else BLUE).grid(row=0, column=2, sticky="nsew", padx=6, pady=6)
    make_card(grid, "IP", app_state["wifi_target"] if app_state["wifi_target"] != "--" else app_state["wifi_ip"], "IP:5555", BLUE).grid(row=0, column=3, sticky="nsew", padx=6, pady=6)

    buttons = ctk.CTkFrame(panel, fg_color="transparent")
    buttons.pack(fill="x", padx=24, pady=(0, 24))
    buttons.grid_columnconfigure((0, 1, 2), weight=1)
    action_button(buttons, "Reiniciar ADB", repair_adb).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Preparar WiFi", prepare_wifi_guided, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(buttons, "Limpiar conexiones antiguas", clear_old_wifi_connections, CARD_HOVER).grid(row=0, column=2, sticky="ew", padx=(6, 0))

    wifi = panel_frame(content_frame)
    wifi.pack(fill="x", padx=4, pady=(0, 18))
    rc2_section_title(wifi, "WiFi Guiado", "Prepara por USB, conecta por IP y vuelve a cable cuando quieras.")

    target = app_state["wifi_target"] if app_state["wifi_target"] != "--" else app_state["wifi_ip"]
    if target == "--":
        target = ""

    row = ctk.CTkFrame(wifi, fg_color="transparent")
    row.pack(fill="x", padx=24, pady=(0, 20))
    row.grid_columnconfigure(0, weight=2)
    row.grid_columnconfigure((1, 2, 3), weight=1)
    wifi_entry = ctk.CTkEntry(row, height=BUTTON_HEIGHT, corner_radius=BUTTON_RADIUS, fg_color=CARD, border_color=BORDER, border_width=BORDER_WIDTH, text_color=TEXT, placeholder_text="192.168.1.50:5555")
    wifi_entry.insert(0, target)
    wifi_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
    action_button(row, "Conectar IP", lambda entry=wifi_entry: connect_wifi_guided(entry.get())).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(row, "Volver USB", return_to_usb_mode, CARD_HOVER).grid(row=0, column=2, sticky="ew", padx=6)
    action_button(row, "Diagnosticar", diagnose_current_state, CARD_HOVER).grid(row=0, column=3, sticky="ew", padx=(6, 0))

    make_card(wifi, "Estado WiFi", app_state["wifi_status"], "Resultado", GREEN if app_state["wifi_status"] == "Conectado por WiFi" else PRIMARY).pack(fill="x", padx=24, pady=(0, 24))

def page_rc2_pantalla():
    selected, profile = settings_profile_context()
    profile = ensure_profile_v2_sections(profile)

    title_block(content_frame, "Pantalla", "Panel de ajustes visuales del perfil seleccionado.")

    panel, editor, bind_section = settings_panel_shell(
        content_frame,
        ["Pantalla", "Ventana", "Recorte", "HUD"],
        display_profile_name(profile.get("name", selected)),
        "Los cambios se guardan en el perfil y se aplican al iniciar DaniVex.",
    )
    current_save = {"fn": None}
    state_key = "pantalla_settings_section"

    def render_section(category):
        app_state[state_key] = category
        screen = profile_section_data(profile, "screen")
        video = profile_section_data(profile, "video")

        if category == "Pantalla":
            fullscreen_var = settings_switch_row(
                editor,
                "Pantalla completa",
                "Inicia scrcpy directamente en pantalla completa.",
                bool(screen.get("fullscreen", False)),
                0,
            )
            max_size_var = settings_option_row(
                editor,
                "Max-size",
                "Limita la resolucion enviada por Android. Auto deja que scrcpy decida.",
                max_size_to_label(screen.get("max_size", video.get("max_size", profile.get("max_size", 960)))),
                SETTINGS_MAX_SIZE_VALUES,
                1,
            )
            dpi_slider = settings_slider_row(
                editor,
                "DPI",
                "Ajusta la escala visual enviada a scrcpy si la version lo soporta.",
                clamp_int(screen.get("dpi") or 420, 120, 800, 420),
                120,
                800,
                2,
                lambda value: f"{int(round(float(value)))} DPI",
                lambda value: "Legacy puede ignorar este ajuste si scrcpy 2.5 no lo soporta." if APP_EDITION == "Legacy" else "Escala de pantalla personalizada.",
                680,
            )
            if APP_EDITION == "Legacy":
                ctk.CTkLabel(
                    editor,
                    text="Legacy limita max-size superior a 1920 y puede filtrar DPI si scrcpy no lo soporta.",
                    text_color=readable_accent_on_surface(YELLOW),
                    font=("Segoe UI", get_font_size(11)),
                    wraplength=760,
                    justify="left",
                ).grid(row=3, column=0, sticky="w", pady=(0, get_section_gap()))

            def save_screen_basic():
                data = ensure_profile_v2_sections(profile)
                screen_data = profile_section_data(data, "screen")
                video_data = profile_section_data(data, "video")
                max_size = max_size_from_label(max_size_var.get())
                resolution = "Auto" if max_size <= 0 else f"{max_size}p"
                screen_data.update({
                    "fullscreen": bool(fullscreen_var.get()),
                    "resolution": resolution,
                    "max_size": max_size,
                    "dpi": str(int(round(float(dpi_slider.get())))),
                })
                video_data["max_size"] = max_size
                video_data["resolution"] = resolution
                data["screen"] = screen_data
                data["video"] = video_data
                save_profile_settings_page(selected, data, "Pantalla")

            current_save["fn"] = save_screen_basic

        elif category == "Ventana":
            width_value = str(screen.get("window_width") or "0")
            height_value = str(screen.get("window_height") or "0")
            window_mode = "Automatico" if width_value in ("", "0") and height_value in ("", "0") else "Personalizado"
            window_mode_var = settings_option_row(
                editor,
                "Modo ventana",
                "Automatico deja que scrcpy decida. Personalizado usa ancho y alto.",
                window_mode,
                ["Automatico", "Personalizado"],
                0,
            )
            window_width_entry = settings_entry_row(
                editor,
                "Ancho de ventana",
                "0 significa automatico. Si defines ancho, usa al menos 200 px.",
                width_value,
                1,
                "1280",
            )
            window_height_entry = settings_entry_row(
                editor,
                "Alto de ventana",
                "0 significa automatico. Si defines alto, usa al menos 200 px.",
                height_value,
                2,
                "720",
            )

            def save_window_settings():
                width = "0"
                height = "0"
                if window_mode_var.get() == "Personalizado":
                    width = normalize_window_dimension(window_width_entry.get())
                    height = normalize_window_dimension(window_height_entry.get())
                    if width is None or height is None:
                        set_action_status("Pantalla", "Guardar cambios", "Ancho y alto deben ser 0, vacio o estar entre 200 y 10000.", "No se guardaron los ajustes")
                        show_toast("Revisa el tamano de ventana", RED)
                        render_page("Pantalla")
                        return

                data = ensure_profile_v2_sections(profile)
                screen_data = profile_section_data(data, "screen")
                screen_data.update({"window_width": width, "window_height": height})
                data["screen"] = screen_data
                save_profile_settings_page(selected, data, "Pantalla")

            current_save["fn"] = save_window_settings

        elif category == "Recorte":
            crop_box = settings_row(editor, "Crop / recorte", "Formato width:height:x:y. Dejalo vacio para usar toda la pantalla.", 0)
            crop_box.grid_columnconfigure(0, weight=1)
            crop_entry = ctk.CTkEntry(
                crop_box,
                height=get_button_height(),
                corner_radius=BUTTON_RADIUS,
                fg_color=CARD_HOVER,
                border_color=BORDER,
                border_width=BORDER_WIDTH,
                text_color=TEXT,
                placeholder_text="1080:1920:0:0",
            )
            crop_entry.insert(0, str(screen.get("crop") or ""))
            crop_entry.grid(row=0, column=0, sticky="ew")
            action_button(crop_box, "Limpiar crop", lambda: crop_entry.delete(0, "end"), CARD_HOVER).grid(row=0, column=1, sticky="e", padx=(8, 0))
            ctk.CTkLabel(
                editor,
                text="Ayuda: usa ancho:alto:x:y. Ejemplo: 1080:1920:0:0. Dejalo vacio para desactivar recorte.",
                text_color=SUBTEXT,
                font=("Segoe UI", get_font_size(11)),
                wraplength=760,
                justify="left",
            ).grid(row=1, column=0, sticky="w", pady=(0, get_section_gap()))

            def save_crop_settings():
                data = ensure_profile_v2_sections(profile)
                screen_data = profile_section_data(data, "screen")
                screen_data["crop"] = crop_entry.get().strip()
                data["screen"] = screen_data
                save_profile_settings_page(selected, data, "Pantalla")

            current_save["fn"] = save_crop_settings

        else:
            current_save["fn"] = render_settings_hud_section(editor, selected, profile, "Pantalla")

    actions = ctk.CTkFrame(panel, fg_color="transparent")
    actions.pack(fill="x", padx=get_card_padding(), pady=(0, get_card_padding()))
    actions.grid_columnconfigure((0, 1, 2), weight=1)

    def save_current_section():
        if callable(current_save.get("fn")):
            current_save["fn"]()

    bind_section(render_section, app_state.get(state_key, "Pantalla"))

    action_button(actions, "Guardar cambios", save_current_section).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(actions, "Aplicar perfil", launch_selected_profile, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(actions, "Editar avanzado", lambda: render_page("Perfiles"), CARD_HOVER).grid(row=0, column=2, sticky="ew", padx=(6, 0))

def page_rc2_video_audio():
    selected, profile = settings_profile_context()
    profile = ensure_profile_v2_sections(profile)

    title_block(content_frame, "Video y Audio", "Fluidez, calidad, sonido y HUD del perfil seleccionado.")

    panel, editor, bind_section = settings_panel_shell(
        content_frame,
        ["Video", "Audio", "HUD"],
        display_profile_name(profile.get("name", selected)),
        "Sliders largos, valores en tiempo real y guardado directo en el perfil.",
    )
    current_save = {"fn": None}
    state_key = "video_audio_settings_section"

    def render_section(category):
        app_state[state_key] = category
        video = profile_section_data(profile, "video")
        audio = profile_section_data(profile, "audio")

        if category == "Video":
            video_enabled_var = settings_switch_row(
                editor,
                "Video activado",
                "Desactivalo solo para perfiles de control sin video.",
                bool(video.get("enabled", profile.get("video_enabled", True))),
                0,
            )
            fps_slider = settings_slider_row(
                editor,
                "FPS",
                "Define el limite de fotogramas de scrcpy. Legacy se limita de forma segura a 120.",
                clamp_int(video.get("fps", profile.get("fps", 60)) or 60, 1, 240, 60),
                1,
                240,
                1,
                lambda value: f"{int(round(float(value)))} FPS",
                fps_settings_recommendation,
                239,
            )
            bitrate_slider = settings_slider_row(
                editor,
                "Bitrate de video",
                "Controla calidad y consumo. Mas bitrate requiere mejor cable y dispositivo.",
                clamp_int(parse_unit_int(video.get("bitrate", profile.get("bitrate", "6M")), "M", 6), 1, 90, 6),
                1,
                90,
                2,
                lambda value: f"{int(round(float(value)))}M",
                bitrate_settings_recommendation,
                89,
            )
            video_buffer_slider = settings_slider_row(
                editor,
                "Buffer de video",
                "0 ms prioriza latencia baja; valores altos priorizan estabilidad.",
                clamp_int(parse_unit_int(video.get("buffer", "0"), "MS", 0), 0, 1000, 0),
                0,
                1000,
                3,
                lambda value: f"{int(round(float(value)))} ms",
                buffer_recommendation,
                1000,
            )
            video_codec_var = settings_option_row(
                editor,
                "Codec video",
                "Auto suele ser lo mas estable; h264/h265/av1 dependen del dispositivo.",
                normalize_profile_choice(video.get("codec", "auto"), ("auto", "h264", "h265", "av1")),
                ["auto", "h264", "h265", "av1"],
                4,
            )
            encoder_entry = settings_entry_row(
                editor,
                "Encoder",
                "Usa auto salvo que conozcas el encoder exacto del dispositivo.",
                video.get("encoder", "auto"),
                5,
                "auto",
            )
            if APP_EDITION == "Legacy":
                ctk.CTkLabel(
                    editor,
                    text="Legacy limita FPS mayor a 120 y bitrate mayor a 30M antes de lanzar scrcpy.",
                    text_color=readable_accent_on_surface(YELLOW),
                    font=("Segoe UI", get_font_size(11)),
                    wraplength=760,
                    justify="left",
                ).grid(row=6, column=0, sticky="w", pady=(0, get_section_gap()))

            def save_video_settings():
                data = ensure_profile_v2_sections(profile)
                video_data = profile_section_data(data, "video")
                video_enabled = bool(video_enabled_var.get())
                video_data.update({
                    "enabled": video_enabled,
                    "fps": int(round(float(fps_slider.get()))) if video_enabled else 0,
                    "bitrate": f"{int(round(float(bitrate_slider.get())))}M",
                    "buffer": str(int(round(float(video_buffer_slider.get())))),
                    "codec": normalize_profile_choice(video_codec_var.get(), ("auto", "h264", "h265", "av1")),
                    "encoder": encoder_entry.get().strip() or "auto",
                    "low_latency": int(round(float(video_buffer_slider.get()))) == 0,
                })
                data["video"] = video_data
                save_profile_settings_page(selected, data, "Video y Audio")

            current_save["fn"] = save_video_settings

        elif category == "Audio":
            audio_enabled_var = settings_switch_row(
                editor,
                "Audio activado",
                "Activa o desactiva audio enviado por scrcpy.",
                bool(audio.get("enabled", profile.get("audio_enabled", True))),
                0,
            )
            audio_bitrate_slider = settings_slider_row(
                editor,
                "Bitrate de audio",
                "32K consume menos; 96K a 160K es equilibrado; 320K prioriza calidad.",
                clamp_int(parse_unit_int(audio.get("bitrate", profile.get("audio_bit_rate", "96K")), "K", 96), 32, 320, 96),
                32,
                320,
                1,
                lambda value: f"{int(round(float(value)))}K",
                lambda value: "Bajo consumo." if int(round(float(value))) < 96 else "Recomendado." if int(round(float(value))) <= 160 else "Alta calidad.",
                288,
            )
            audio_buffer_slider = settings_slider_row(
                editor,
                "Buffer de audio",
                "0 ms reduce latencia; 40-80 ms suele dar audio mas estable.",
                clamp_int(parse_unit_int(audio.get("buffer", "50"), "MS", 50), 0, 1000, 50),
                0,
                1000,
                2,
                lambda value: f"{int(round(float(value)))} ms",
                lambda value: buffer_recommendation(value, audio=True),
                1000,
            )
            audio_codec_var = settings_option_row(
                editor,
                "Codec audio",
                "Auto elige la opcion mas compatible. Cambialo solo si lo necesitas.",
                normalize_profile_choice(audio.get("codec", "auto"), ("auto", "opus", "aac", "flac", "raw")),
                ["auto", "opus", "aac", "flac", "raw"],
                3,
            )
            audio_duplicate_var = settings_switch_row(
                editor,
                "Audio duplicado",
                "Duplica el audio si scrcpy y el dispositivo lo soportan.",
                bool(audio.get("duplicate", False)),
                4,
            )

            def save_audio_settings():
                data = ensure_profile_v2_sections(profile)
                audio_data = profile_section_data(data, "audio")
                audio_data.update({
                    "enabled": bool(audio_enabled_var.get()),
                    "bitrate": f"{int(round(float(audio_bitrate_slider.get())))}K",
                    "buffer": str(int(round(float(audio_buffer_slider.get())))),
                    "codec": normalize_profile_choice(audio_codec_var.get(), ("auto", "opus", "aac", "flac", "raw")),
                    "duplicate": bool(audio_duplicate_var.get()),
                })
                data["audio"] = audio_data
                save_profile_settings_page(selected, data, "Video y Audio")

            current_save["fn"] = save_audio_settings

        else:
            current_save["fn"] = render_settings_hud_section(editor, selected, profile, "Video y Audio")

    actions = ctk.CTkFrame(panel, fg_color="transparent")
    actions.pack(fill="x", padx=get_card_padding(), pady=(0, get_card_padding()))
    actions.grid_columnconfigure((0, 1, 2), weight=1)

    def save_current_section():
        if callable(current_save.get("fn")):
            current_save["fn"]()

    bind_section(render_section, app_state.get(state_key, "Video"))

    action_button(actions, "Guardar cambios", save_current_section).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(actions, "Aplicar perfil", launch_selected_profile, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(actions, "Editar avanzado", lambda: render_page("Perfiles"), CARD_HOVER).grid(row=0, column=2, sticky="ew", padx=(6, 0))

def page_rc2_controles():
    title_block(content_frame, "Controles", "Control ligero cuando no necesitas ver la pantalla.")
    render_control_sin_video_quick_panel(content_frame)

def render_advanced_profile_editor(parent, selected, profile):
    video = profile_section_data(profile, "video")
    audio = profile_section_data(profile, "audio")
    screen = profile_section_data(profile, "screen")
    controls = profile_section_data(profile, "controls")
    connection = profile_section_data(profile, "connection")
    hud = profile_section_data(profile, "hud")
    advanced = profile_section_data(profile, "advanced")

    entries = {}
    menus = {}
    switches = {}
    sliders = {}
    metric_switches = {}

    ctk.CTkLabel(
        parent,
        text="Modo Avanzado",
        text_color=TEXT,
        font=("Segoe UI Semibold", 18 if IS_MODERN_THEME else 17),
    ).pack(anchor="w", padx=24, pady=(4, 4))
    ctk.CTkLabel(
        parent,
        text="Edita el perfil seleccionado. Los cambios se guardan en JSON y se usan al iniciar scrcpy.",
        text_color=SUBTEXT,
        font=("Segoe UI", 12),
        wraplength=760,
        justify="left",
    ).pack(anchor="w", padx=24, pady=(0, 12))

    tabs = ctk.CTkTabview(
        parent,
        fg_color=PANEL,
        segmented_button_fg_color=CARD,
        segmented_button_selected_color=PRIMARY,
        segmented_button_selected_hover_color=PRIMARY_DARK,
        segmented_button_unselected_color=CARD,
        segmented_button_unselected_hover_color=CARD_HOVER,
        text_color=TEXT,
        corner_radius=PANEL_RADIUS,
        border_width=BORDER_WIDTH,
        border_color=BORDER,
        height=420,
    )
    tabs.pack(fill="x", padx=22, pady=(0, 14))

    for tab_name in ("Video", "Audio", "Pantalla", "Controles", "Conexion", "HUD", "Extra"):
        tabs.add(tab_name)

    def tab_grid(tab_name, columns=2):
        frame = ctk.CTkFrame(tabs.tab(tab_name), fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=10, pady=10)
        frame.grid_columnconfigure(tuple(range(columns)), weight=1)
        return frame

    def help_text(key):
        text = help_hint(key)
        return display_profile_text(text) if text else ""

    def add_entry(parent_frame, key, label, value, row, column, help_key=None, placeholder=""):
        cell = ctk.CTkFrame(parent_frame, fg_color="transparent")
        cell.grid(row=row, column=column, sticky="ew", padx=6, pady=6)
        ctk.CTkLabel(cell, text=label, text_color=TEXT, font=("Segoe UI Semibold", 12)).pack(anchor="w")
        hint = help_text(help_key or key)
        if hint:
            ctk.CTkLabel(cell, text=hint, text_color=MUTED, font=("Segoe UI", 10), wraplength=300, justify="left").pack(anchor="w", pady=(1, 4))
        entry = ctk.CTkEntry(
            cell,
            height=36,
            corner_radius=BUTTON_RADIUS,
            fg_color=CARD,
            border_color=BORDER,
            border_width=BORDER_WIDTH,
            text_color=TEXT,
            placeholder_text=placeholder,
        )
        entry.insert(0, str(value if value is not None else ""))
        entry.pack(fill="x")
        entries[key] = entry
        return entry

    def add_menu(parent_frame, key, label, value, values, row, column, help_key=None):
        cell = ctk.CTkFrame(parent_frame, fg_color="transparent")
        cell.grid(row=row, column=column, sticky="ew", padx=6, pady=6)
        ctk.CTkLabel(cell, text=label, text_color=TEXT, font=("Segoe UI Semibold", 12)).pack(anchor="w")
        hint = help_text(help_key or key)
        if hint:
            ctk.CTkLabel(cell, text=hint, text_color=MUTED, font=("Segoe UI", 10), wraplength=300, justify="left").pack(anchor="w", pady=(1, 4))
        variable = StringVar(value=str(value or values[0]))
        menu = ctk.CTkOptionMenu(
            cell,
            values=values,
            variable=variable,
            height=36,
            corner_radius=BUTTON_RADIUS,
            fg_color=CARD,
            button_color=PRIMARY,
            button_hover_color=PRIMARY_DARK,
            text_color=TEXT,
        )
        menu.pack(fill="x")
        menus[key] = variable
        return variable

    def add_switch(parent_frame, key, label, value, row, column, help_key=None):
        cell = ctk.CTkFrame(parent_frame, fg_color="transparent")
        cell.grid(row=row, column=column, sticky="ew", padx=6, pady=6)
        variable = BooleanVar(value=bool(value))
        switch = ctk.CTkSwitch(
            cell,
            text=label,
            variable=variable,
            progress_color=PRIMARY,
            button_color="#FFFFFF",
            button_hover_color=CARD_HOVER,
            text_color=TEXT,
            font=("Segoe UI Semibold", 12),
        )
        switch.pack(anchor="w", pady=(2, 2))
        hint = help_text(help_key or key)
        if hint:
            ctk.CTkLabel(cell, text=hint, text_color=MUTED, font=("Segoe UI", 10), wraplength=300, justify="left").pack(anchor="w")
        switches[key] = variable
        return variable

    def add_slider(parent_frame, key, label, value, from_, to, row, column, formatter, recommendation=None, steps=None, help_key=None, marks=None):
        cell = ctk.CTkFrame(parent_frame, fg_color=CARD, corner_radius=ROW_RADIUS, border_width=BORDER_WIDTH, border_color=BORDER)
        cell.grid(row=row, column=column, sticky="ew", padx=6, pady=6)
        cell.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(cell, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 2))
        top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(top, text=label, text_color=TEXT, font=("Segoe UI Semibold", 12)).grid(row=0, column=0, sticky="w")
        value_label = ctk.CTkLabel(top, text=formatter(value), text_color=readable_accent_on_surface(PRIMARY), font=("Segoe UI Semibold", 12))
        value_label.grid(row=0, column=1, sticky="e")

        hint = help_text(help_key or key)
        if hint:
            ctk.CTkLabel(cell, text=hint, text_color=MUTED, font=("Segoe UI", 10), wraplength=300, justify="left").grid(row=1, column=0, sticky="w", padx=14, pady=(0, 4))

        rec_label = ctk.CTkLabel(
            cell,
            text=recommendation(value) if recommendation else "",
            text_color=SUBTEXT,
            font=("Segoe UI", 10),
            wraplength=300,
            justify="left",
        )
        rec_label.grid(row=2, column=0, sticky="w", padx=14, pady=(0, 6))

        slider = ctk.CTkSlider(
            cell,
            from_=from_,
            to=to,
            number_of_steps=steps,
            progress_color=PRIMARY,
            button_color=PRIMARY,
            button_hover_color=PRIMARY_DARK,
            fg_color=CARD_HOVER,
        )
        slider.grid(row=3, column=0, sticky="ew", padx=14, pady=(0, 8))

        def update_labels(raw):
            value_now = float(raw)
            value_label.configure(text=formatter(value_now))
            if recommendation:
                rec_label.configure(text=recommendation(value_now))

        slider.configure(command=update_labels)
        slider.set(float(value or 0))
        if marks:
            ctk.CTkLabel(
                cell,
                text=marks,
                text_color=MUTED,
                font=("Segoe UI", 9),
                wraplength=300,
                justify="left",
            ).grid(row=4, column=0, sticky="w", padx=14, pady=(0, 8))
        sliders[key] = slider
        return slider

    def add_max_size_select(parent_frame, key, label, value, row, column):
        values = ["Auto", "720", "960", "1024", "1280", "1600", "1920", "2160"]
        current = "Auto" if int(value or 0) <= 0 else str(value)
        if current not in values:
            current = "Auto"
        return add_menu(parent_frame, key, label, current, values, row, column, "max_size")

    video_tab = tab_grid("Video")
    add_switch(video_tab, "video.enabled", "Video activado", video.get("enabled", profile.get("video_enabled", True)), 0, 0, "video")
    add_switch(video_tab, "video.low_latency", "Baja latencia", video.get("low_latency", profile.get("low_latency", False)), 0, 1, "fps")
    add_slider(video_tab, "video.fps", "Frecuencia de fotogramas", clamp_int(video.get("fps", profile.get("fps", 45)), 0, 240, 45), 0, 240, 1, 0, format_fps_label, fps_recommendation, 240, "fps", "0 · 30 · 60 · 90 · 120 · 144 · 165 · 240")
    add_slider(video_tab, "video.bitrate", "Bitrate de video", clamp_int(parse_unit_int(video.get("bitrate", profile.get("bitrate", "2M")), "M", 2), 1, 90, 2), 1, 90, 1, 1, lambda value: f"{int(round(float(value)))}M", bitrate_recommendation, 89, "bitrate", "1M · 6M · 12M · 30M · 90M")
    add_menu(video_tab, "video.codec", "Codec video", video.get("codec", "auto"), ["auto", "h264", "h265", "av1"], 2, 0, "video_codec")
    add_entry(video_tab, "video.encoder", "Encoder", video.get("encoder", "auto"), 2, 1, "video_encoder", "auto")
    add_max_size_select(video_tab, "video.max_size", "Max-size / resolución máxima", screen.get("max_size", video.get("max_size", profile.get("max_size", 960))), 3, 0)
    add_slider(video_tab, "video.buffer", "Video buffer", clamp_int(parse_unit_int(video.get("buffer", "0" if profile.get("low_latency") else "auto"), "MS", 0), 0, 1000, 0), 0, 1000, 3, 1, lambda value: f"{int(round(float(value)))} ms", buffer_recommendation, 1000, "video_buffer")

    audio_tab = tab_grid("Audio")
    add_switch(audio_tab, "audio.enabled", "Audio activado", audio.get("enabled", profile.get("audio_enabled", True)), 0, 0, "audio")
    add_switch(audio_tab, "audio.duplicate", "Duplicar audio", audio.get("duplicate", False), 0, 1, "audio_duplicate")
    add_slider(audio_tab, "audio.bitrate", "Bitrate de audio", clamp_int(parse_unit_int(audio.get("bitrate", profile.get("audio_bit_rate", "96K")), "K", 96), 32, 320, 96), 32, 320, 1, 0, lambda value: f"{int(round(float(value)))}K", lambda value: "Recomendado." if 96 <= int(round(float(value))) <= 160 else "Bajo consumo." if int(round(float(value))) < 96 else "Alta calidad.", 288, "audio_bitrate")
    add_menu(audio_tab, "audio.codec", "Codec audio", audio.get("codec", "auto"), ["auto", "opus", "aac", "flac", "raw"], 1, 1, "audio_codec")
    add_slider(audio_tab, "audio.buffer", "Audio buffer", clamp_int(parse_unit_int(audio.get("buffer", "50"), "MS", 50), 0, 1000, 50), 0, 1000, 2, 0, lambda value: f"{int(round(float(value)))} ms", lambda value: buffer_recommendation(value, audio=True), 1000, "audio_buffer")

    screen_tab = tab_grid("Pantalla")
    add_switch(screen_tab, "screen.fullscreen", "Pantalla completa", screen.get("fullscreen", False), 0, 0, "fullscreen")
    add_entry(screen_tab, "screen.resolution", "Resolucion personalizada", screen.get("resolution", profile.get("resolution", "")), 0, 1, "resolution", "1280p")
    add_entry(screen_tab, "screen.crop", "Crop / recorte", screen.get("crop", ""), 1, 0, "crop", "1080:1920:0:0")
    add_slider(screen_tab, "screen.dpi", "DPI", clamp_int(screen.get("dpi", 0) or 0, 0, 800, 0), 0, 800, 1, 1, dpi_label, lambda value: "Auto." if int(round(float(value))) <= 0 else "Puede no estar disponible en Legacy.", 800, "dpi")
    add_entry(screen_tab, "screen.window_width", "Ancho de ventana", screen.get("window_width", ""), 2, 0, "window_size", "1280")
    add_entry(screen_tab, "screen.window_height", "Alto de ventana", screen.get("window_height", ""), 2, 1, "window_size", "720")

    controls_tab = tab_grid("Controles")
    add_menu(controls_tab, "controls.keyboard", "Teclado", controls.get("keyboard", "uhid"), ["uhid", "sdk", "disabled"], 0, 0, "keyboard")
    add_menu(controls_tab, "controls.mouse", "Mouse", controls.get("mouse", "uhid"), ["uhid", "sdk", "disabled"], 0, 1, "mouse")
    add_menu(controls_tab, "controls.gamepad", "Gamepad", controls.get("gamepad", "auto"), ["auto", "disabled", "uhid", "aoa"], 1, 0, "gamepad")
    add_switch(controls_tab, "controls.keep_active", "Keep-active", controls.get("keep_active", False), 1, 1, "keep_active")
    add_menu(controls_tab, "controls.mod_key", "Tecla MOD / liberar mouse", controls.get("mod_key", "auto"), ["auto", "lalt,lsuper", "lalt", "ralt", "lctrl", "rctrl", "lshift", "rshift", "lsuper", "rsuper"], 2, 0, "mod_key")

    connection_tab = tab_grid("Conexion")
    add_menu(connection_tab, "connection.mode", "Modo de conexion", connection.get("mode", "auto"), ["auto", "usb", "wifi"], 0, 0, "connection")
    add_switch(connection_tab, "connection.prefer_wifi", "Preferir WiFi", connection.get("prefer_wifi", False), 0, 1, "connection")
    add_entry(connection_tab, "connection.wifi_port", "Puerto WiFi", connection.get("wifi_port", 5555), 1, 0, "wifi_port", "5555")
    ctk.CTkLabel(
        connection_tab,
        text="La conexion WiFi se prepara desde Conexión > WiFi Guiado; aqui solo se guarda la preferencia del perfil.",
        text_color=readable_accent_on_surface(YELLOW),
        font=("Segoe UI", 11),
        wraplength=620,
        justify="left",
    ).grid(row=2, column=0, columnspan=2, sticky="w", padx=6, pady=(8, 2))

    hud_tab = tab_grid("HUD")
    add_switch(hud_tab, "hud.enabled", "Mostrar HUD", hud.get("enabled", True), 0, 0, "hud")
    add_menu(hud_tab, "hud.mode", "Modo HUD", hud.get("mode", "compact"), ["compact", "expanded"], 0, 1, "hud")
    add_menu(hud_tab, "hud.position", "Posicion", hud.get("position", "top_left"), ["top_left", "top_right", "bottom_left", "bottom_right"], 1, 0, "hud")
    add_slider(hud_tab, "hud.opacity", "Opacidad HUD", normalize_opacity(hud.get("opacity", 0.94)) or 0.94, 0.5, 1.0, 1, 1, opacity_label, lambda value: "Más visible." if float(value) >= 0.85 else "Más discreto.", 50, "hud")

    metrics_box = ctk.CTkFrame(hud_tab, fg_color="transparent")
    metrics_box.grid(row=2, column=0, columnspan=2, sticky="ew", padx=6, pady=8)
    metrics_box.grid_columnconfigure((0, 1, 2), weight=1)
    ctk.CTkLabel(metrics_box, text="Metricas visibles", text_color=TEXT, font=("Segoe UI Semibold", 12)).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
    selected_metrics = normalize_hud_metrics(hud.get("metrics"))
    metric_labels = [
        ("fps", "FPS"),
        ("bitrate", "Bitrate"),
        ("connection", "Conexion"),
        ("profile", "Perfil"),
        ("battery", "Bateria"),
        ("temperature", "Temperatura"),
        ("model", "Modelo"),
        ("android", "Android"),
        ("session", "Sesion"),
    ]
    for index, (metric_key, metric_label) in enumerate(metric_labels):
        var = BooleanVar(value=metric_key in selected_metrics)
        metric_switches[metric_key] = var
        ctk.CTkCheckBox(
            metrics_box,
            text=metric_label,
            variable=var,
            fg_color=PRIMARY,
            hover_color=PRIMARY_DARK,
            text_color=TEXT,
            font=("Segoe UI", 11),
        ).grid(row=1 + index // 3, column=index % 3, sticky="w", padx=4, pady=4)

    extra_tab = tab_grid("Extra")
    compatibility = profile.get("compatibility", ["Legacy", "Modern"])
    add_switch(extra_tab, "compat.legacy", "Compatible Legacy", "Legacy" in compatibility, 0, 0, "extra_args")
    add_switch(extra_tab, "compat.modern", "Compatible Modern", "Modern" in compatibility, 0, 1, "extra_args")
    ctk.CTkLabel(extra_tab, text="Argumentos extra de scrcpy", text_color=TEXT, font=("Segoe UI Semibold", 12)).grid(row=1, column=0, columnspan=2, sticky="w", padx=6, pady=(8, 2))
    hint = help_text("extra_args")
    if hint:
        ctk.CTkLabel(extra_tab, text=hint, text_color=MUTED, font=("Segoe UI", 10), wraplength=620, justify="left").grid(row=2, column=0, columnspan=2, sticky="w", padx=6, pady=(0, 4))
    extra_box = make_textbox(extra_tab, height=90)
    extra_box.grid(row=3, column=0, columnspan=2, sticky="ew", padx=6, pady=6)
    extra_box.insert("1.0", extra_args_to_text(advanced.get("extra_args", profile.get("extra_args", []))))
    ctk.CTkLabel(
        extra_tab,
        text="DaniVex bloquea opciones duplicadas con el editor y caracteres peligrosos.",
        text_color=readable_accent_on_surface(YELLOW),
        font=("Segoe UI", 11),
        wraplength=620,
        justify="left",
    ).grid(row=4, column=0, columnspan=2, sticky="w", padx=6, pady=(4, 2))

    def entry_value(key):
        return entries[key].get().strip()

    def menu_value(key):
        return menus[key].get().strip()

    def switch_value(key):
        return bool(switches[key].get())

    def slider_int(key):
        return int(round(float(sliders[key].get())))

    def slider_float(key):
        return round(float(sliders[key].get()), 2)

    def collect_and_save_advanced_profile():
        global HUD_CONFIG

        extra_args, extra_errors = parse_extra_args(extra_box.get("1.0", "end").strip())
        if extra_errors:
            set_action_status("Editor avanzado", "Validar argumentos extra", " ".join(extra_errors), "No se guardo el perfil")
            show_toast("Revisa argumentos extra", RED)
            render_page("Perfiles")
            return

        compatibility_out = []
        if switch_value("compat.legacy"):
            compatibility_out.append("Legacy")
        if switch_value("compat.modern"):
            compatibility_out.append("Modern")

        max_size = 0 if menu_value("video.max_size") == "Auto" else parse_int_field(menu_value("video.max_size"), 0)
        fps = slider_int("video.fps")
        video_bitrate = f"{slider_int('video.bitrate')}M"
        audio_bitrate = f"{slider_int('audio.bitrate')}K"
        video_buffer = str(slider_int("video.buffer"))
        audio_buffer = str(slider_int("audio.buffer"))
        dpi_value = slider_int("screen.dpi")
        if 0 < dpi_value < 120:
            dpi_value = 120
        opacity = slider_float("hud.opacity")
        wifi_port = parse_int_field(entry_value("connection.wifi_port"), 5555)

        data = copy.deepcopy(profile)
        data["schema_version"] = 2
        data["name"] = profile.get("name", selected)
        data["display_name"] = profile.get("display_name", data["name"])
        data["video"] = {
            "enabled": switch_value("video.enabled"),
            "fps": fps,
            "bitrate": video_bitrate,
            "codec": normalize_profile_choice(menu_value("video.codec"), ("auto", "h264", "h265", "av1")),
            "encoder": entry_value("video.encoder") or "auto",
            "max_size": max_size,
            "resolution": entry_value("screen.resolution") or profile.get("resolution", ""),
            "buffer": video_buffer,
            "low_latency": switch_value("video.low_latency"),
        }
        data["audio"] = {
            "enabled": switch_value("audio.enabled"),
            "bitrate": audio_bitrate,
            "codec": normalize_profile_choice(menu_value("audio.codec"), ("auto", "opus", "aac", "flac", "raw")),
            "buffer": audio_buffer,
            "duplicate": switch_value("audio.duplicate"),
        }
        data["screen"] = {
            "fullscreen": switch_value("screen.fullscreen"),
            "resolution": entry_value("screen.resolution"),
            "max_size": max_size,
            "crop": entry_value("screen.crop"),
            "dpi": "" if dpi_value <= 0 else str(dpi_value),
            "window_width": entry_value("screen.window_width"),
            "window_height": entry_value("screen.window_height"),
        }
        data["controls"] = {
            "keyboard": normalize_profile_choice(menu_value("controls.keyboard"), ("uhid", "sdk", "disabled"), "uhid"),
            "mouse": normalize_profile_choice(menu_value("controls.mouse"), ("uhid", "sdk", "disabled"), "uhid"),
            "uhid": menu_value("controls.keyboard") == "uhid" or menu_value("controls.mouse") == "uhid",
            "otg": False,
            "gamepad": normalize_profile_choice(menu_value("controls.gamepad"), ("auto", "disabled", "uhid", "aoa"), "auto"),
            "keep_active": switch_value("controls.keep_active"),
            "mod_key": menu_value("controls.mod_key") or "auto",
        }
        data["connection"] = {
            "mode": normalize_profile_choice(menu_value("connection.mode"), ("auto", "usb", "wifi"), "auto"),
            "prefer_wifi": switch_value("connection.prefer_wifi"),
            "wifi_port": wifi_port,
        }
        data["hud"] = {
            "enabled": switch_value("hud.enabled"),
            "mode": normalize_profile_choice(menu_value("hud.mode"), ("compact", "expanded"), "compact"),
            "position": normalize_profile_choice(menu_value("hud.position"), ("top_left", "top_right", "bottom_left", "bottom_right"), "top_left"),
            "opacity": opacity,
            "metrics": normalize_hud_metrics([key for key, var in metric_switches.items() if var.get()]),
        }
        data["advanced"] = {"extra_args": extra_args}
        data["extra_args"] = extra_args
        data["compatibility"] = compatibility_out
        data["fps"] = fps
        data["bitrate"] = data["video"]["bitrate"]
        data["max_size"] = max_size
        data["resolution"] = data["screen"]["resolution"]
        data["audio_enabled"] = data["audio"]["enabled"]
        data["video_enabled"] = data["video"]["enabled"]
        data["audio_bit_rate"] = data["audio"]["bitrate"]
        data["low_latency"] = data["video"]["low_latency"]

        try:
            hud_data = HUD_CONFIG_STORE.load()
            hud_data["opacity"] = opacity
            HUD_CONFIG = HUD_CONFIG_STORE.save(hud_data)
            app_state["hud_config"] = HUD_CONFIG
            config_data = PERSONALIZATION_STORE.load()
            config_data["hud"] = HUD_CONFIG
            PERSONALIZATION_STORE.save(config_data)
        except Exception as exc:
            write_technical_log("HUD opacity save failed", [str(exc)])

        save_advanced_profile_from_editor(selected, data)

    buttons = ctk.CTkFrame(parent, fg_color="transparent")
    buttons.pack(fill="x", padx=22, pady=(0, 20))
    buttons.grid_columnconfigure((0, 1), weight=1)
    action_button(buttons, "Guardar avanzado", collect_and_save_advanced_profile).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Probar perfil", lambda value=selected: start_mode(value), CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=(6, 0))

def render_shortcut_editor(parent):
    panel = panel_frame(parent)
    panel.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(panel, "Atajos internos", "Se guardan en DaniVex. No son atajos globales de Windows.")

    shortcuts = SHORTCUT_STORE.load()
    app_state["shortcuts"] = shortcuts

    body = ctk.CTkFrame(panel, fg_color="transparent")
    body.pack(fill="x", padx=22, pady=(0, 18))
    body.grid_columnconfigure(0, weight=1)
    body.grid_columnconfigure(1, weight=1)
    body.grid_columnconfigure(2, weight=1)

    action_label_to_key = {SHORTCUT_ACTIONS[key]: key for key in VISIBLE_SHORTCUT_ACTION_KEYS}
    action_values = list(action_label_to_key.keys())
    action_var = StringVar(value=SHORTCUT_ACTIONS["release_mouse"])

    value_var = StringVar(value=shortcut_display_value("release_mouse", shortcuts.get("release_mouse", "lalt")))
    preset_var = StringVar(value=value_var.get())

    def preset_values_for(action_key):
        if action_key == "release_mouse":
            return list(MOD_KEY_PRESETS.keys())
        return SHORTCUT_PRESETS

    def current_action_key():
        return action_label_to_key.get(action_var.get(), "release_mouse")

    ctk.CTkLabel(body, text="Accion", text_color=TEXT, font=("Segoe UI Semibold", 12)).grid(row=0, column=0, sticky="w", padx=6, pady=(0, 4))
    action_menu = ctk.CTkOptionMenu(
        body,
        values=action_values,
        variable=action_var,
        height=BUTTON_HEIGHT,
        corner_radius=BUTTON_RADIUS,
        fg_color=CARD,
        button_color=PRIMARY,
        button_hover_color=PRIMARY_DARK,
        text_color=TEXT,
    )
    action_menu.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 8))

    ctk.CTkLabel(body, text="Elegir desde lista", text_color=TEXT, font=("Segoe UI Semibold", 12)).grid(row=0, column=1, sticky="w", padx=6, pady=(0, 4))
    preset_menu = ctk.CTkOptionMenu(
        body,
        values=preset_values_for("release_mouse"),
        variable=preset_var,
        height=BUTTON_HEIGHT,
        corner_radius=BUTTON_RADIUS,
        fg_color=CARD,
        button_color=PRIMARY,
        button_hover_color=PRIMARY_DARK,
        text_color=TEXT,
        command=lambda value: value_var.set(value),
    )
    preset_menu.grid(row=1, column=1, sticky="ew", padx=6, pady=(0, 8))

    ctk.CTkLabel(body, text="Valor", text_color=TEXT, font=("Segoe UI Semibold", 12)).grid(row=0, column=2, sticky="w", padx=6, pady=(0, 4))
    value_entry = ctk.CTkEntry(
        body,
        textvariable=value_var,
        height=BUTTON_HEIGHT,
        corner_radius=BUTTON_RADIUS,
        fg_color=CARD,
        border_color=BORDER,
        border_width=BORDER_WIDTH,
        text_color=TEXT,
    )
    value_entry.grid(row=1, column=2, sticky="ew", padx=6, pady=(0, 8))

    help_label = ctk.CTkLabel(
        body,
        text=help_hint("shortcuts") or "Usa combinaciones como Ctrl+Alt+S, Shift+F1 o F8.",
        text_color=SUBTEXT,
        font=("Segoe UI", 11),
        wraplength=820,
        justify="left",
    )
    help_label.grid(row=2, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 8))

    def refresh_action(value=None):
        action_key = current_action_key()
        value_var.set(shortcut_display_value(action_key, shortcuts.get(action_key, "")))
        preset_values = preset_values_for(action_key)
        preset_var.set(value_var.get() if value_var.get() in preset_values else preset_values[0])
        preset_menu.configure(values=preset_values)
        if action_key == "release_mouse":
            help_label.configure(text="Esta tecla se guarda como --shortcut-mod para liberar el mouse en scrcpy.")
        else:
            help_label.configure(text=help_hint("shortcuts") or "Atajo interno activo solo cuando DaniVex tiene foco.")

    action_menu.configure(command=refresh_action)

    def start_capture():
        app_state["shortcut_capture_action"] = current_action_key()
        value_entry.focus_set()
        value_entry.select_range(0, "end")
        set_action_status("Atajos internos", "Capturar tecla", "--", "Pulsa la tecla o combinacion")
        show_toast("Pulsa la tecla o combinacion", PRIMARY)

    def capture_key(event):
        action_key = app_state.get("shortcut_capture_action")
        if not action_key:
            return
        captured = shortcut_event_value(event, action_key)
        if captured:
            value_var.set(shortcut_display_value(action_key, captured))
            app_state["shortcut_capture_action"] = ""
            show_toast("Tecla capturada", GREEN)
            return "break"
        return "break"

    value_entry.bind("<KeyPress>", capture_key)

    buttons = ctk.CTkFrame(panel, fg_color="transparent")
    buttons.pack(fill="x", padx=22, pady=(0, 20))
    buttons.grid_columnconfigure((0, 1, 2), weight=1)
    action_button(buttons, "Guardar atajo", lambda: save_shortcut_value(current_action_key(), value_var.get())).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Capturar tecla", start_capture, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(buttons, "Restaurar atajos", restore_default_shortcuts, CARD_HOVER).grid(row=0, column=2, sticky="ew", padx=(6, 0))

    list_frame = ctk.CTkFrame(panel, fg_color="transparent")
    list_frame.pack(fill="x", padx=22, pady=(0, 18))
    list_frame.grid_columnconfigure((0, 1), weight=1)

    for index, action_key in enumerate(VISIBLE_SHORTCUT_ACTION_KEYS):
        label = SHORTCUT_ACTIONS[action_key]
        text = shortcut_display_value(action_key, shortcuts.get(action_key, ""))
        make_card(list_frame, label, text, "Atajo", PRIMARY).grid(row=index // 2, column=index % 2, sticky="nsew", padx=6, pady=6)

def page_rc2_perfiles():
    title_block(content_frame, "Perfiles", "Elige, aplica y administra tus modos DaniVex.")

    profile_names = visible_profile_names()
    selected = app_state.get("profile_editor_selected") or (profile_names[0] if profile_names else "Jugar Competitivo")
    if selected not in profile_names:
        selected = safe_profile_name(selected)
    if selected not in profile_names and profile_names:
        selected = profile_names[0]
    app_state["profile_editor_selected"] = selected

    profile = active_profile_data(selected, for_edit=True)
    summary = profile_summary_values(profile)

    layout = ctk.CTkFrame(content_frame, fg_color="transparent")
    layout.pack(fill="both", expand=True)
    layout.grid_columnconfigure(0, weight=2)
    layout.grid_columnconfigure(1, weight=3)
    layout.grid_rowconfigure(0, weight=1)

    left_panel = panel_frame(layout)
    left_panel.grid(row=0, column=0, sticky="nsew", padx=(8, 8), pady=(0, 8))
    rc2_section_title(left_panel, "Tus perfiles", None)

    for name in profile_names:
        card = rc2_profile_card(left_panel, name, PROFILE_STORE.get_profile_for_edit(name))
        card.pack(fill="x", padx=14, pady=6)

    right_panel = panel_frame(layout)
    right_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 8), pady=(0, 8))
    rc2_section_title(right_panel, display_profile_name(profile.get("name", selected)), display_profile_text(profile.get("description", "Perfil DaniVex.")))

    grid = ctk.CTkFrame(right_panel, fg_color="transparent")
    grid.pack(fill="x", padx=14, pady=(0, 14))
    grid.grid_columnconfigure((0, 1, 2), weight=1)
    make_card(grid, "FPS", summary["fps"], "Fluidez", PRIMARY).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    make_card(grid, "Bitrate", summary["bitrate"], "Video", PRIMARY).grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    make_card(grid, "Modo", profile_mode_label(profile), "Uso", PRIMARY).grid(row=0, column=2, sticky="nsew", padx=6, pady=6)
    make_card(grid, "Codec", summary["codec"], "Codec", PRIMARY).grid(row=1, column=0, sticky="nsew", padx=6, pady=6)
    make_card(grid, "Conexión", connection_mode_text(), "Actual", PRIMARY).grid(row=1, column=1, sticky="nsew", padx=6, pady=6)
    make_card(grid, "Compatibilidad", summary["compatibility"], "Build", PRIMARY).grid(row=1, column=2, sticky="nsew", padx=6, pady=6)

    actions = ctk.CTkFrame(right_panel, fg_color="transparent")
    actions.pack(fill="x", padx=22, pady=(0, 20))
    actions.grid_columnconfigure((0, 1, 2), weight=1)
    action_button(actions, "Aplicar", lambda value=selected: start_mode(value)).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(actions, "Editar", open_profile_editor_from_profiles, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(actions, "Duplicar", duplicate_selected_profile, CARD_HOVER).grid(row=0, column=2, sticky="ew", padx=(6, 0))
    action_button(actions, "Eliminar", delete_selected_profile, CARD_HOVER).grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(8, 0))
    action_button(actions, "Importar", import_profiles, CARD_HOVER).grid(row=1, column=1, sticky="ew", padx=6, pady=(8, 0))
    action_button(actions, "Exportar", export_profiles, CARD_HOVER).grid(row=1, column=2, sticky="ew", padx=(6, 0), pady=(8, 0))
    action_button(actions, "Nuevo Perfil", open_new_profile_wizard, CARD_HOVER).grid(row=2, column=0, sticky="ew", padx=(0, 6), pady=(8, 0))
    favorite_label = "Quitar favorito" if profile.get("favorite") else "Marcar favorito"
    action_button(actions, favorite_label, toggle_selected_profile_favorite, CARD_HOVER).grid(row=2, column=1, sticky="ew", padx=6, pady=(8, 0))
    action_button(actions, "Restaurar base", confirm_restore_default_profiles, CARD_HOVER).grid(row=2, column=2, sticky="ew", padx=(6, 0), pady=(8, 0))

    if app_state.get("advanced_mode"):
        render_advanced_profile_editor(right_panel, selected, profile)
    else:
        easy_note = ctk.CTkFrame(right_panel, fg_color="transparent")
        easy_note.pack(fill="x", padx=22, pady=(0, 20))
        ctk.CTkLabel(
            easy_note,
            text="Modo Facil activo",
            text_color=TEXT,
            font=("Segoe UI Semibold", 14),
        ).pack(anchor="w")
        ctk.CTkLabel(
            easy_note,
            text="Activa Modo Avanzado en Configuración para editar video, audio, pantalla, controles, conexion, HUD y argumentos extra.",
            text_color=SUBTEXT,
            font=("Segoe UI", 11),
            wraplength=720,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

def page_rc2_optimizacion():
    title_block(content_frame, "Optimización", "Ajustes seguros y mantenimiento avanzado.")

    basic = panel_frame(content_frame)
    basic.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(basic, "Básico", "Acciones ligeras y reversibles.")

    grid = ctk.CTkFrame(basic, fg_color="transparent")
    grid.pack(fill="x", padx=14, pady=(0, 18))
    grid.grid_columnconfigure((0, 1, 2), weight=1)
    option_card(grid, "Limpieza segura", "Temporales y estado visual sin acciones agresivas.", "Ejecutar", optimize_pc, "Seguro").grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    option_card(grid, "Actualizar estado", "Refresca indicadores internos.", "Aplicar", clean_temp_visual, "Ligero").grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    option_card(grid, "Restaurar normal", "Devuelve indicadores de DaniVex a estado normal.", "Restaurar", restore_normal, "Seguro").grid(row=0, column=2, sticky="nsew", padx=6, pady=6)

    advanced = panel_frame(content_frame)
    advanced.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(advanced, "Avanzado", "Mantenimiento para problemas de conexión.")

    warning = ctk.CTkLabel(
        advanced,
        text="DaniVex no aplica optimizaciones agresivas de Android. Usa estas acciones solo si hay fallos de conexión.",
        text_color=readable_accent_on_surface(YELLOW),
        font=("Segoe UI", 12),
        wraplength=900,
        justify="left",
    )
    warning.pack(anchor="w", padx=22, pady=(0, 12))

    row = ctk.CTkFrame(advanced, fg_color="transparent")
    row.pack(fill="x", padx=22, pady=(0, 20))
    row.grid_columnconfigure((0, 1), weight=1)
    action_button(row, "Reparar ADB", repair_adb, CARD_HOVER).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(row, "Limpiar conexiones WiFi", clear_old_wifi_connections, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=(6, 0))

def page_rc2_configuracion():
    title_block(content_frame, "Configuración", "Preferencias, atajos, diagnóstico y soporte técnico.")

    preferences = panel_frame(content_frame)
    preferences.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(preferences, "Preferencias generales", "Ajustes seguros de interfaz y modo avanzado.")

    pref_row = ctk.CTkFrame(preferences, fg_color="transparent")
    pref_row.pack(fill="x", padx=22, pady=(0, 18))
    pref_row.grid_columnconfigure(0, weight=1)
    pref_row.grid_columnconfigure(1, weight=0)

    pref_text = ctk.CTkFrame(pref_row, fg_color="transparent")
    pref_text.grid(row=0, column=0, sticky="ew")
    ctk.CTkLabel(pref_text, text="Modo Avanzado", text_color=TEXT, font=("Segoe UI Semibold", 15)).pack(anchor="w")
    ctk.CTkLabel(
        pref_text,
        text="Muestra editor avanzado de perfiles y opciones técnicas editables.",
        text_color=SUBTEXT,
        font=("Segoe UI", 12),
        wraplength=720,
        justify="left",
    ).pack(anchor="w", pady=(3, 0))

    advanced_var = BooleanVar(value=bool(app_state.get("advanced_mode", False)))
    ctk.CTkSwitch(
        pref_row,
        text="",
        variable=advanced_var,
        command=lambda var=advanced_var: set_advanced_mode(var.get()),
        progress_color=PRIMARY,
        button_color="#FFFFFF",
        button_hover_color=CARD_HOVER,
    ).grid(row=0, column=1, sticky="e", padx=(18, 0))

    rpc_config = discord_rpc_config()
    discord_panel = panel_frame(content_frame)
    discord_panel.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(discord_panel, "Discord RPC", "Actividad opcional e interna. No muestra serial, IP, rutas ni logs.")

    discord_body = ctk.CTkFrame(discord_panel, fg_color="transparent")
    discord_body.pack(fill="x", padx=22, pady=(0, 20))
    discord_body.grid_columnconfigure(0, weight=1)
    discord_body.grid_columnconfigure(1, weight=0)

    rpc_enabled_var = BooleanVar(value=bool(rpc_config.get("enabled", False)))

    ctk.CTkSwitch(
        discord_body,
        text="Mostrar actividad en Discord",
        variable=rpc_enabled_var,
        command=lambda var=rpc_enabled_var: save_discord_rpc_settings(var.get()),
        progress_color=PRIMARY,
        button_color="#FFFFFF",
        button_hover_color=CARD_HOVER,
        text_color=TEXT,
        font=("Segoe UI Semibold", 13),
    ).grid(row=0, column=0, sticky="w", padx=6, pady=6)

    ctk.CTkLabel(
        discord_body,
        text=refresh_discord_rpc_status(),
        text_color=SUBTEXT,
        font=("Segoe UI", 12),
    ).grid(row=0, column=1, sticky="e", padx=6, pady=6)

    discord_actions = ctk.CTkFrame(discord_panel, fg_color="transparent")
    discord_actions.pack(fill="x", padx=22, pady=(0, 20))
    discord_actions.grid_columnconfigure((0, 1), weight=1)
    action_button(discord_actions, "Probar RPC", test_discord_rpc_connection).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(discord_actions, "Actualizar estado", lambda: render_page("Configuración"), CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=(6, 0))

    render_shortcut_editor(content_frame)

    diagnostic = panel_frame(content_frame)
    diagnostic.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(diagnostic, "Diagnóstico", "El comando completo se muestra solo en esta zona.")

    grid = ctk.CTkFrame(diagnostic, fg_color="transparent")
    grid.pack(fill="x", padx=14, pady=(0, 14))
    grid.grid_columnconfigure((0, 1, 2), weight=1)
    make_card(grid, "Resumen", app_state["diagnostic_summary"], "Diagnóstico", PRIMARY).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    make_card(grid, "Sugerencia", app_state["diagnostic_hint"], "Ayuda", YELLOW if app_state["diagnostic_hint"] != "--" else PRIMARY).grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
    make_card(grid, "Último error", app_state["last_error"], "Error", RED if app_state["last_error"] != "--" else PRIMARY).grid(row=0, column=2, sticky="nsew", padx=6, pady=6)

    command_box = make_textbox(diagnostic, height=72)
    command_box.insert("1.0", app_state["last_command"] if app_state["last_command"] != "--" else "Sin comando reciente.")
    command_box.configure(state="disabled")
    command_box.pack(fill="x", padx=22, pady=(0, 12))

    buttons = ctk.CTkFrame(diagnostic, fg_color="transparent")
    buttons.pack(fill="x", padx=22, pady=(0, 20))
    buttons.grid_columnconfigure((0, 1, 2), weight=1)
    action_button(buttons, "Diagnóstico completo", diagnose_current_state).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Copiar reporte", copy_diagnostic_to_clipboard, CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=6)
    action_button(buttons, "Abrir logs", open_logs_folder, CARD_HOVER).grid(row=0, column=2, sticky="ew", padx=(6, 0))

    logs = panel_frame(content_frame)
    logs.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(logs, "Logs internos", "Eventos recientes y acceso a carpeta de logs.")

    filters = ctk.CTkFrame(logs, fg_color="transparent")
    filters.pack(fill="x", padx=22, pady=(0, 12))
    filters.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)
    for index, value in enumerate(("Todos", "Eventos", "Errores")):
        color = PRIMARY if app_state.get("log_filter") == value and not app_state.get("log_view_cleared") else CARD_HOVER
        action_button(filters, value, lambda selected=value: set_log_filter_current_page(selected), color).grid(row=0, column=index, sticky="ew", padx=4)
    action_button(filters, "Limpiar vista", clear_log_view_current_page, CARD_HOVER).grid(row=0, column=3, sticky="ew", padx=4)
    action_button(filters, "Copiar último error", copy_last_error_to_clipboard, CARD_HOVER).grid(row=0, column=4, sticky="ew", padx=4)

    log_box = make_textbox(logs, height=210)
    lines = filtered_log_lines(90)
    log_box.insert("1.0", "\n".join(lines) if lines else "Sin eventos recientes.")
    log_box.configure(state="disabled")
    log_box.pack(fill="x", padx=22, pady=(0, 20))

def page_rc2_acerca_de():
    title_block(content_frame, "Acerca de", "DaniVex")

    intro = panel_frame(content_frame)
    intro.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(intro, "DaniVex", "Herramienta para jugar, transmitir y controlar Android desde PC con baja fricción.")

    grid = ctk.CTkFrame(intro, fg_color="transparent")
    grid.pack(fill="x", padx=14, pady=(0, 18))
    grid.grid_columnconfigure(0, weight=1)
    make_card(grid, "Versión", RELEASE_VERSION, color=PRIMARY).grid(row=0, column=0, sticky="nsew", padx=6, pady=6)

    links = panel_frame(content_frame)
    links.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(links, "Redes oficiales", None)

    link_grid = ctk.CTkFrame(links, fg_color="transparent")
    link_grid.pack(fill="x", padx=16, pady=(0, 20))
    link_grid.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

    def official_link_card(parent, asset_name, fallback_icon, title, url, column):
        open_link = lambda link=url, name=title: open_external_link(link, name)
        shell, card = elevated_card(parent, ROW_RADIUS)
        shell.grid(row=0, column=column, sticky="nsew", padx=6, pady=6)

        logo = load_social_image(asset_name, (58, 58))
        icon_label = ctk.CTkLabel(
            card,
            text="" if logo else fallback_icon,
            image=logo,
            width=58,
            height=58,
            corner_radius=18,
            fg_color="transparent" if logo else PRIMARY,
            text_color=readable_text_color(PRIMARY),
            font=("Segoe UI Semibold", 15),
        )
        icon_label.pack(padx=16, pady=(18, 14))

        action_button(card, "Abrir", open_link, CARD_HOVER).pack(fill="x", padx=16, pady=(0, 16))
        for clickable in (card, icon_label):
            make_clickable(clickable, open_link)
        return shell

    official_link_card(link_grid, "discord.png", "D", "Discord", "https://discord.gg/AmTUUANzRr", 0)
    official_link_card(link_grid, "tiktok.png", "TT", "TikTok", "https://www.tiktok.com/@.mashesp", 1)
    official_link_card(link_grid, "youtube.png", "YT", "YouTube", "https://www.youtube.com/@mdanivex", 2)
    official_link_card(link_grid, "web.png", "WEB", "Web", "https://danivex.com/", 3)
    official_link_card(link_grid, "paypal.png", "$", "Donar", "https://paypal.me/mdanivex", 4)

    credits = panel_frame(content_frame)
    credits.pack(fill="x", padx=8, pady=(0, 8))
    rc2_section_title(credits, "Créditos", "Componentes principales usados por DaniVex.")
    ctk.CTkLabel(
        credits,
        text="DANIVEX MOBILADOR",
        text_color=TEXT,
        font=("Space Grotesk", 28 if IS_MODERN_THEME else 26, "bold"),
    ).pack(anchor="w", padx=22, pady=(0, 4))
    ctk.CTkLabel(
        credits,
        text=(
            "scrcpy: visualización y control Android.\n"
            "Android Debug Bridge: comunicación con el dispositivo.\n"
            "Python y CustomTkinter: interfaz de DaniVex.\n"
            "PyInstaller e Inno Setup: compilación e instalador."
        ),
        text_color=SUBTEXT,
        font=("Segoe UI", 13),
        justify="left",
        wraplength=900,
    ).pack(anchor="w", padx=22, pady=(0, 20))

    buttons = ctk.CTkFrame(credits, fg_color="transparent")
    buttons.pack(fill="x", padx=22, pady=(0, 20))
    buttons.grid_columnconfigure((0, 1), weight=1)
    action_button(buttons, "Abrir Configuración", lambda: render_page("Configuración")).grid(row=0, column=0, sticky="ew", padx=(0, 6))
    action_button(buttons, "Abrir Perfiles", lambda: render_page("Perfiles"), CARD_HOVER).grid(row=0, column=1, sticky="ew", padx=(6, 0))


# =========================================================
# LAYOUT
# =========================================================

root = ctk.CTkFrame(app, fg_color=ROOT_BG)
root.pack(fill="both", expand=True, padx=ROOT_PAD, pady=ROOT_PAD)

sidebar = ctk.CTkFrame(root, width=SIDEBAR_WIDTH, fg_color=SIDEBAR_BG, corner_radius=SIDEBAR_RADIUS, border_width=0)
sidebar.pack(side="left", fill="y", padx=(0, GAP))
sidebar.pack_propagate(False)

sidebar_pad_x = 18 if IS_MODERN_THEME else 20
brand_size = 22 if IS_MODERN_THEME else 24
brand_top = 24 if IS_MODERN_THEME else 24
theme_height = 24 if IS_MODERN_THEME else 28
theme_pad_x = 14 if IS_MODERN_THEME else 16

sidebar_header = ctk.CTkFrame(sidebar, fg_color="transparent")
sidebar_header.pack(fill="x", padx=sidebar_pad_x, pady=(brand_top, 16 if IS_MODERN_THEME else 18))
sidebar_header.grid_columnconfigure(0, weight=1)

ctk.CTkLabel(sidebar_header, text="DaniVex", text_color=ON_DARK, font=("Segoe UI Semibold", brand_size)).grid(row=0, column=0, sticky="w")
sidebar_toggle_button = ctk.CTkButton(
    sidebar_header,
    text="Ocultar",
    width=70,
    height=28,
    corner_radius=999,
    fg_color=SIDEBAR_BUTTON,
    hover_color=PRIMARY_DARK,
    text_color=ON_DARK,
    font=("Segoe UI Semibold", 10 if IS_MODERN_THEME else 11),
    command=lambda: set_sidebar_hidden(True),
)
sidebar_toggle_button.grid(row=0, column=1, sticky="e")

sidebar_nav_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
sidebar_nav_frame.pack(fill="x")
rebuild_sidebar()

sidebar_footer_label = ctk.CTkLabel(sidebar, text="© DANIVEX", text_color=ON_DARK_SUBTEXT, font=("Segoe UI Semibold", 10 if IS_MODERN_THEME else 11))
sidebar_footer_label.pack(side="bottom", pady=18 if IS_MODERN_THEME else 22)

sidebar_divider = ctk.CTkFrame(root, width=1, fg_color=BORDER, corner_radius=0)
sidebar_divider.pack(side="left", fill="y")
sidebar_divider.pack_propagate(False)

main = ctk.CTkFrame(root, fg_color=ROOT_BG)
main.pack(side="right", fill="both", expand=True)

header_height = 72 if IS_MODERN_THEME else 76
header = ctk.CTkFrame(main, fg_color=HEADER_BG, corner_radius=HEADER_RADIUS, border_width=BORDER_WIDTH, border_color=BORDER, height=header_height)
header.pack(fill="x", pady=(0, GAP))
header.pack_propagate(False)

sidebar_restore_button = ctk.CTkButton(
    header,
    text="Menú",
    width=76,
    height=34 if IS_MODERN_THEME else 36,
    corner_radius=999,
    fg_color=CARD_HOVER,
    hover_color=PRIMARY_DARK,
    border_width=BORDER_WIDTH,
    border_color=BORDER,
    text_color=TEXT,
    font=("Segoe UI Semibold", 11 if IS_MODERN_THEME else 12),
    command=lambda: set_sidebar_hidden(False),
)

header_left = ctk.CTkFrame(header, fg_color="transparent")
header_left.pack(side="left", padx=20 if IS_MODERN_THEME else 24, pady=12 if IS_MODERN_THEME else 18)

ctk.CTkLabel(header_left, text="DaniVex", text_color=TEXT, font=("Segoe UI Semibold", 22 if IS_MODERN_THEME else 23)).pack(anchor="w")
ctk.CTkLabel(header_left, text="Ligero · gamers y streamers", text_color=SUBTEXT, font=("Segoe UI", 12 if IS_MODERN_THEME else 13)).pack(anchor="w", pady=(3, 0))

connection_badge = ctk.CTkLabel(header, text="Inicializando", width=150 if IS_MODERN_THEME else 160, height=34 if IS_MODERN_THEME else 36, corner_radius=999, fg_color=PRIMARY, text_color=readable_text_color(PRIMARY), font=("Segoe UI Semibold", 11 if IS_MODERN_THEME else 12))
connection_badge.pack(side="right", padx=20 if IS_MODERN_THEME else 24)

toast_label = ctk.CTkLabel(main, text="Sistema listo", height=34 if IS_MODERN_THEME else 36, corner_radius=999, fg_color=TOAST_BG, text_color=TEXT, font=("Segoe UI Semibold", 11 if IS_MODERN_THEME else 12))
toast_label.pack(fill="x", pady=(0, GAP))

content_frame = ctk.CTkScrollableFrame(main, fg_color=ROOT_BG, corner_radius=0)
content_frame.pack(fill="both", expand=True)

def on_app_close():
    save_user_config()
    stop_scrcpy_process()
    stop_discord_rpc_session()
    ADB_SERVICE.cleanup()
    close_fps_overlay()
    app.destroy()

app.protocol("WM_DELETE_WINDOW", on_app_close)
atexit.register(save_user_config)
atexit.register(stop_scrcpy_process)
atexit.register(DISCORD_RPC.stop_session)
atexit.register(ADB_SERVICE.cleanup)
app.bind_all("<KeyPress>", handle_internal_shortcut, add="+")

# =========================================================
# START
# =========================================================

render_page("Inicio")

threading.Thread(target=detect_device, daemon=True).start()
app.after(2000, discord_rpc_heartbeat)

app.mainloop()
