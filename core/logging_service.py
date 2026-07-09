import os
import time


DEFAULT_MAX_LOG_FILES = 40


def get_danivex_root():
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        base = os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "DaniVex")


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path


def get_logs_path(edition):
    safe_edition = (edition or "App").strip() or "App"
    return ensure_dir(os.path.join(get_danivex_root(), "logs", safe_edition))


def get_profiles_path(edition):
    safe_edition = (edition or "App").strip() or "App"
    return ensure_dir(os.path.join(get_danivex_root(), "profiles", safe_edition))


def rotate_logs(logs_path, prefix=None, max_files=DEFAULT_MAX_LOG_FILES):
    if not logs_path or not os.path.isdir(logs_path):
        return

    try:
        files = []
        for name in os.listdir(logs_path):
            if not name.lower().endswith(".log"):
                continue
            if prefix and not name.startswith(prefix):
                continue

            path = os.path.join(logs_path, name)
            if os.path.isfile(path):
                files.append(path)

        files.sort(key=lambda item: os.path.getmtime(item), reverse=True)

        for old_path in files[max_files:]:
            try:
                os.remove(old_path)
            except OSError:
                pass
    except OSError:
        pass


class RotatingLogManager:
    def __init__(self, edition, logs_path=None, max_files=DEFAULT_MAX_LOG_FILES):
        self.edition = edition or "App"
        self.logs_path = ensure_dir(logs_path or get_logs_path(self.edition))
        self.max_files = max_files

    def make_log_path(self, prefix):
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        safe_prefix = prefix.strip().replace(" ", "-").lower()
        return os.path.join(self.logs_path, f"{safe_prefix}-{timestamp}.log")

    def open_log(self, prefix, header_lines=None):
        rotate_logs(self.logs_path, prefix=prefix.strip().replace(" ", "-").lower(), max_files=self.max_files)
        path = self.make_log_path(prefix)
        handle = open(path, "w", encoding="utf-8", errors="replace")

        for line in header_lines or []:
            handle.write(f"{line}\n")

        if header_lines:
            handle.write("\n")

        handle.flush()
        return path, handle

    def write_event(self, message):
        path = os.path.join(self.logs_path, f"internal-{time.strftime('%Y%m%d')}.log")
        try:
            rotate_logs(self.logs_path, prefix="internal", max_files=self.max_files)
            with open(path, "a", encoding="utf-8", errors="replace") as handle:
                handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
        except OSError:
            pass
