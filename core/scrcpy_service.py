import os
import platform
import re
import subprocess
import time

import psutil

from .shortcut_store import normalize_mod_key


KNOWN_SCRCPY_25_OPTIONS = {
    "--always-on-top",
    "--audio-bit-rate",
    "--audio-buffer",
    "--audio-codec",
    "--fullscreen",
    "--keyboard",
    "--max-fps",
    "--max-size",
    "--mouse",
    "--no-audio",
    "--no-video",
    "--stay-awake",
    "--crop",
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


def create_no_window_flags():
    if platform.system().lower() != "windows":
        return 0
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def stop_process_tree(process, timeout=3):
    if process is None:
        return

    try:
        if process.poll() is not None:
            return
    except Exception:
        return

    try:
        parent = psutil.Process(process.pid)
        children = parent.children(recursive=True)

        for child in children:
            try:
                child.terminate()
            except Exception:
                pass

        try:
            parent.terminate()
        except Exception:
            pass

        gone, alive = psutil.wait_procs([parent] + children, timeout=timeout)

        for proc in alive:
            try:
                proc.kill()
            except Exception:
                pass

    except Exception:
        try:
            process.terminate()
            process.wait(timeout=timeout)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass


def option_name(arg):
    value = str(arg or "").strip()
    if not value.startswith("--"):
        return value
    return value.split("=", 1)[0]


def append_or_replace_arg(args, arg):
    value = str(arg or "").strip()
    if not value:
        return

    option = option_name(value)
    if option.startswith("--"):
        args[:] = [item for item in args if option_name(item) != option]

    args.append(value)


def quote_bat_arg(arg):
    value = str(arg)
    if any(char.isspace() for char in value) or '"' in value:
        return '"' + value.replace('"', '\\"') + '"'
    return value


def profile_section(profile, section):
    value = profile.get(section)
    return value if isinstance(value, dict) else {}


def as_bool(value, fallback=False):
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


def as_int(value, fallback=0):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return fallback


def clean_text(value, fallback=""):
    text = str(value if value is not None else "").strip()
    return text if text else fallback


def option_value(value):
    text = clean_text(value).lower()
    if text in ("", "auto", "--", "none", "ninguno"):
        return ""
    return text


def cap_video_bitrate_for_legacy(value, maximum_m=30):
    text = clean_text(value).upper().replace(" ", "")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)M", text)
    if not match:
        return value
    try:
        number = float(match.group(1))
    except ValueError:
        return value
    if number > maximum_m:
        return f"{maximum_m}M"
    return value


class ScrcpyService:
    def __init__(
        self,
        scrcpy_exe,
        scrcpy_path,
        log_manager,
        profile_store=None,
        edition="App",
        theme_key="app",
        shortcut_store=None,
    ):
        self.scrcpy_exe = scrcpy_exe
        self.scrcpy_path = scrcpy_path
        self.log_manager = log_manager
        self.profile_store = profile_store
        self.edition = edition
        self.theme_key = theme_key
        self.shortcut_store = shortcut_store
        self.process = None
        self.log_handle = None
        self.log_path = None
        self._help_loaded = False
        self._help_output = ""

    def exists(self):
        return bool(self.scrcpy_exe and os.path.exists(self.scrcpy_exe))

    def _profile(self, mode):
        if self.profile_store:
            return self.profile_store.get_profile(mode)

        fallback = {
            "Modo Suave": {
                "name": "Modo Suave",
                "max_size": 720,
                "fps": 30,
                "bitrate": "1M",
                "audio_bit_rate": "64K",
                "audio_enabled": True,
                "video_enabled": True,
                "low_latency": True,
                "extra_args": [],
            },
            "Modo Standar": {
                "name": "Modo Standar",
                "max_size": 960,
                "fps": 45,
                "bitrate": "2M",
                "audio_bit_rate": "96K",
                "audio_enabled": True,
                "video_enabled": True,
                "low_latency": True,
                "extra_args": [],
            },
            "Modo Ultra": {
                "name": "Modo Ultra",
                "max_size": 1280,
                "fps": 60,
                "bitrate": "4M",
                "audio_bit_rate": "128K",
                "audio_enabled": True,
                "video_enabled": True,
                "low_latency": False,
                "extra_args": [],
            },
            "Modo Maximo": {
                "name": "Modo Maximo",
                "max_size": 1920,
                "fps": 90,
                "bitrate": "8M",
                "audio_bit_rate": "192K",
                "audio_enabled": True,
                "video_enabled": True,
                "low_latency": False,
                "extra_args": [],
            },
        }

        if mode == "Modo Máximo":
            mode = "Modo Maximo"

        return fallback.get(mode, fallback["Modo Standar"])

    def mode_to_fps(self, mode):
        profile = self._profile(mode)
        video = profile_section(profile, "video")
        return int(video.get("fps", profile.get("fps", 45)) or 0)

    def _load_help_output(self):
        if self._help_loaded:
            return self._help_output

        self._help_loaded = True
        self._help_output = ""

        if not self.exists():
            return self._help_output

        try:
            self._help_output = subprocess.check_output(
                [self.scrcpy_exe, "--help"],
                cwd=self.scrcpy_path,
                text=True,
                stderr=subprocess.STDOUT,
                creationflags=create_no_window_flags(),
                timeout=4,
            )
        except Exception:
            self._help_output = ""

        return self._help_output

    def _is_arg_supported(self, arg):
        option = option_name(arg)
        if not option.startswith("--"):
            return True

        help_output = self._load_help_output()
        if help_output:
            return option in help_output

        if str(self.edition or "").strip().lower() == "legacy":
            return option in KNOWN_SCRCPY_25_OPTIONS

        return True

    def _filter_supported_args(self, args):
        filtered = []
        skipped = []

        for arg in args:
            if self._is_arg_supported(arg):
                filtered.append(arg)
            else:
                skipped.append(arg)

        if skipped and self.log_manager:
            try:
                self.log_manager.write_event(
                    f"scrcpy args skipped for {self.edition}: {', '.join(skipped)}"
                )
            except Exception:
                pass

        return filtered

    def shortcut_mod_key(self):
        if not self.shortcut_store:
            return ""

        try:
            shortcuts = self.shortcut_store.load()
        except Exception:
            shortcuts = {}

        mod_key = normalize_mod_key(shortcuts.get("release_mouse", ""))
        if mod_key in ("", "auto"):
            return ""
        return mod_key

    def mode_to_args(self, mode):
        return self.profile_to_args(self._profile(mode))

    def profile_to_args(self, profile):
        args = []
        video = profile_section(profile, "video")
        audio = profile_section(profile, "audio")
        screen = profile_section(profile, "screen")
        controls = profile_section(profile, "controls")
        is_legacy = str(self.edition or "").strip().lower() == "legacy"

        keyboard = option_value(controls.get("keyboard", "uhid")) or "uhid"
        mouse = option_value(controls.get("mouse", "uhid")) or "uhid"
        append_or_replace_arg(args, f"--keyboard={keyboard}")
        append_or_replace_arg(args, f"--mouse={mouse}")
        append_or_replace_arg(args, "--window-title=DaniVex")

        video_enabled = as_bool(video.get("enabled"), as_bool(profile.get("video_enabled"), True))
        if video_enabled:
            max_size = as_int(screen.get("max_size", video.get("max_size", profile.get("max_size"))), 0)
            fps = as_int(video.get("fps", profile.get("fps")), 0)
            bitrate = clean_text(video.get("bitrate", profile.get("bitrate")))
            video_codec = option_value(video.get("codec"))
            video_encoder = option_value(video.get("encoder"))
            crop = clean_text(screen.get("crop"))
            dpi = clean_text(screen.get("dpi"))
            window_width = as_int(screen.get("window_width"), 0)
            window_height = as_int(screen.get("window_height"), 0)

            if is_legacy:
                if max_size > 1920:
                    max_size = 1920
                if fps > 120:
                    fps = 120
                bitrate = cap_video_bitrate_for_legacy(bitrate)

            if max_size > 0:
                append_or_replace_arg(args, f"--max-size={max_size}")
            if fps > 0:
                append_or_replace_arg(args, f"--max-fps={fps}")
            if bitrate and bitrate != "0":
                append_or_replace_arg(args, f"--video-bit-rate={bitrate}")
            if video_codec:
                append_or_replace_arg(args, f"--video-codec={video_codec}")
            if video_encoder:
                append_or_replace_arg(args, f"--video-encoder={video_encoder}")
            if as_bool(screen.get("fullscreen"), False):
                append_or_replace_arg(args, "--fullscreen")
            if crop:
                append_or_replace_arg(args, f"--crop={crop}")
            if dpi:
                append_or_replace_arg(args, f"--display-dpi={dpi}")
            if window_width > 0:
                append_or_replace_arg(args, f"--window-width={window_width}")
            if window_height > 0:
                append_or_replace_arg(args, f"--window-height={window_height}")
        else:
            append_or_replace_arg(args, "--no-video")

        audio_enabled = as_bool(audio.get("enabled"), as_bool(profile.get("audio_enabled"), True))
        if audio_enabled:
            audio_bitrate = clean_text(audio.get("bitrate", profile.get("audio_bit_rate")))
            audio_codec = option_value(audio.get("codec"))
            if audio_bitrate and audio_bitrate != "0":
                append_or_replace_arg(args, f"--audio-bit-rate={audio_bitrate}")
            if audio_codec:
                append_or_replace_arg(args, f"--audio-codec={audio_codec}")
            if as_bool(audio.get("duplicate"), False):
                append_or_replace_arg(args, "--audio-dup")
        else:
            append_or_replace_arg(args, "--no-audio")

        low_latency = as_bool(video.get("low_latency"), as_bool(profile.get("low_latency"), False))
        video_buffer = clean_text(video.get("buffer"))
        audio_buffer = clean_text(audio.get("buffer"))

        if low_latency and video_enabled:
            append_or_replace_arg(args, "--video-buffer=0")
            if audio_enabled:
                append_or_replace_arg(args, "--audio-buffer=50")
        if video_enabled and video_buffer and video_buffer.lower() != "auto":
            append_or_replace_arg(args, f"--video-buffer={video_buffer}")
        if audio_enabled and audio_buffer and audio_buffer.lower() != "auto":
            append_or_replace_arg(args, f"--audio-buffer={audio_buffer}")

        gamepad = option_value(controls.get("gamepad"))
        if gamepad and gamepad != "disabled":
            append_or_replace_arg(args, f"--gamepad={gamepad}")
        elif gamepad == "disabled":
            append_or_replace_arg(args, "--gamepad=disabled")

        if as_bool(controls.get("keep_active"), False):
            append_or_replace_arg(args, "--stay-awake")

        mod_key = clean_text(controls.get("mod_key"))
        if not mod_key or mod_key.lower() in ("auto", "--", "default"):
            mod_key = self.shortcut_mod_key()
        else:
            mod_key = normalize_mod_key(mod_key)
        if mod_key and mod_key.lower() not in ("auto", "--", "default"):
            append_or_replace_arg(args, f"--shortcut-mod={mod_key}")

        for extra_arg in profile.get("extra_args", []):
            append_or_replace_arg(args, extra_arg)

        return self._filter_supported_args(args)

    def make_log_path(self):
        if self.log_manager:
            return self.log_manager.make_log_path(f"scrcpy-{self.theme_key}")
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        return os.path.join(self.scrcpy_path, f"scrcpy-{self.theme_key}-{timestamp}.log")

    def open_log(self, mode):
        profile = self._profile(mode)
        header = [
            f"DANIVEX {self.edition} - {mode}",
            f"Perfil: {profile.get('name', mode)}",
            f"Fecha: {time.strftime('%Y-%m-%d %H:%M:%S')}",
            f"Scrcpy: {self.scrcpy_exe}",
        ]

        if self.log_manager:
            self.log_path, self.log_handle = self.log_manager.open_log(f"scrcpy-{self.theme_key}", header)
        else:
            self.log_path = self.make_log_path()
            self.log_handle = open(self.log_path, "w", encoding="utf-8", errors="replace")
            for line in header:
                self.log_handle.write(f"{line}\n")
            self.log_handle.write("\n")
            self.log_handle.flush()

        return self.log_path, self.log_handle

    def close_log_handle(self):
        try:
            if self.log_handle:
                self.log_handle.close()
        except Exception:
            pass

        self.log_handle = None

    def start(self, mode):
        if not self.exists():
            raise FileNotFoundError("scrcpy.exe no encontrado")

        if self.process is not None and self.process.poll() is None:
            self.stop()

        log_path, log_handle = self.open_log(mode)
        args = self.mode_to_args(mode)
        command = [self.scrcpy_exe] + args

        try:
            log_handle.write("Comando: scrcpy.exe " + " ".join(args) + "\n\n")
            log_handle.flush()
        except Exception:
            pass

        self.process = subprocess.Popen(
            command,
            cwd=self.scrcpy_path,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            creationflags=create_no_window_flags(),
        )

        return self.process

    def stop(self):
        stop_process_tree(self.process)
        self.process = None
        self.close_log_handle()

    def cleanup(self):
        self.stop()

    def write_mode_bat(self, mode, generated_path, logs_path):
        os.makedirs(generated_path, exist_ok=True)
        os.makedirs(logs_path, exist_ok=True)

        bat_path = os.path.join(generated_path, "danivex_start_mode.bat")
        log_path = os.path.join(logs_path, "danivex_scrcpy_log.txt")
        args = " ".join(quote_bat_arg(arg) for arg in self.mode_to_args(mode))

        bat_content = (
            '@echo off\n'
            f'cd /d "{self.scrcpy_path}"\n'
            f'echo =============================== > "{log_path}"\n'
            f'echo DANIVEX - {mode} >> "{log_path}"\n'
            f'echo Fecha: %date% %time% >> "{log_path}"\n'
            f'echo =============================== >> "{log_path}"\n'
            f'echo. >> "{log_path}"\n'
            'if not exist scrcpy.exe (\n'
            f'    echo ERROR: No se encontro scrcpy.exe >> "{log_path}"\n'
            '    pause\n'
            '    exit /b\n'
            ')\n'
            f'scrcpy.exe {args} >> "{log_path}" 2>&1\n'
        )

        with open(bat_path, "w", encoding="utf-8") as handle:
            handle.write(bat_content)

        return bat_path
