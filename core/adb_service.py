import os
import platform
import re
import subprocess
import threading
import time

import psutil


def create_no_window_flags():
    if platform.system().lower() != "windows":
        return 0
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def parse_adb_devices(output):
    devices = []

    for line in (output or "").splitlines():
        line = line.strip()
        if not line or line.lower().startswith("list of devices"):
            continue

        parts = line.split()
        if len(parts) >= 2:
            devices.append({"serial": parts[0], "state": parts[1]})

    return devices


class AdbService:
    def __init__(self, adb_exe, default_cwd=None, logger=None):
        self.adb_exe = adb_exe
        self.default_cwd = default_cwd or os.path.dirname(adb_exe or "")
        self.logger = logger
        self.lock = threading.RLock()

    def exists(self):
        return bool(self.adb_exe and os.path.exists(self.adb_exe))

    def _log(self, message):
        if self.logger:
            try:
                self.logger.write_event(message)
            except Exception:
                pass

    def run_process(self, command, cwd=None, timeout=None):
        return subprocess.run(
            command,
            cwd=cwd or self.default_cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=create_no_window_flags(),
            timeout=timeout,
        )

    def check_output(self, args, timeout=4):
        if not self.exists():
            raise FileNotFoundError("adb.exe no encontrado")

        with self.lock:
            return subprocess.check_output(
                [self.adb_exe] + list(args),
                cwd=self.default_cwd,
                text=True,
                stderr=subprocess.STDOUT,
                creationflags=create_no_window_flags(),
                timeout=timeout,
            )

    def run(self, args, timeout=4):
        return self.check_output(args, timeout=timeout)

    def run_result(self, args, timeout=5):
        if not self.exists():
            raise FileNotFoundError("adb.exe no encontrado")

        with self.lock:
            return self.run_process([self.adb_exe] + list(args), timeout=timeout)

    def start_server(self):
        if not self.exists():
            return False

        try:
            with self.lock:
                self.run_process([self.adb_exe, "start-server"], timeout=5)
            self._log("ADB server started")
            return True
        except Exception as exc:
            self._log(f"ADB server start failed: {exc}")
            return False

    def stop_server(self):
        if not self.exists():
            return False

        try:
            with self.lock:
                self.run_process([self.adb_exe, "kill-server"], timeout=5)
            self._log("ADB server stopped")
            return True
        except Exception as exc:
            self._log(f"ADB server stop failed: {exc}")
            return False

    def stop_packaged_processes(self, timeout=3):
        if not self.exists():
            return False

        target_path = os.path.normcase(os.path.abspath(self.adb_exe))
        target_parent = os.path.basename(os.path.dirname(target_path)).lower()
        resources_root = None
        if target_parent in ("platform-tools", "scrcpy"):
            resources_root = os.path.normcase(os.path.dirname(os.path.dirname(target_path)))
        matches = []

        for proc in psutil.process_iter(["name", "exe"]):
            try:
                if (proc.info.get("name") or "").lower() != "adb.exe":
                    continue

                exe_path = proc.info.get("exe")
                if not exe_path:
                    continue

                normalized_exe = os.path.normcase(os.path.abspath(exe_path))
                is_target = normalized_exe == target_path
                is_packaged = resources_root and normalized_exe.startswith(resources_root + os.sep)
                if is_target or is_packaged:
                    matches.append(proc)
            except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                continue

        for proc in matches:
            try:
                proc.terminate()
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                pass

        gone, alive = psutil.wait_procs(matches, timeout=timeout)

        for proc in alive:
            try:
                proc.kill()
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                pass

        if matches:
            self._log(f"Packaged ADB processes closed: {len(matches)}")

        return bool(matches)

    def devices_output(self):
        try:
            return self.run(["devices"], timeout=4)
        except Exception:
            self.start_server()
            time.sleep(0.25)
            return self.run(["devices"], timeout=5)

    def devices(self):
        return parse_adb_devices(self.devices_output())

    def first_device(self, state=None, prefer_usb=True):
        devices = self.devices()

        if state:
            devices = [device for device in devices if device.get("state") == state]

        if not devices:
            return None

        if prefer_usb:
            for device in devices:
                if ":" not in device.get("serial", ""):
                    return device

        return devices[0]

    def adb_version(self):
        result = self.run_result(["version"], timeout=5)
        return (result.stdout or "").strip()

    def shell(self, args, serial=None, timeout=5):
        command = []
        if serial:
            command.extend(["-s", serial])
        command.append("shell")
        command.extend(list(args))
        return self.run(command, timeout=timeout).strip()

    def getprop(self, prop, serial=None, timeout=4):
        try:
            return self.shell(["getprop", prop], serial=serial, timeout=timeout).strip()
        except Exception:
            return ""

    def android_ip(self, serial=None):
        ip_pattern = r"(\d{1,3}(?:\.\d{1,3}){3})"

        def is_usable_ip(value):
            parts = str(value or "").split(".")
            if len(parts) != 4 or any(not part.isdigit() for part in parts):
                return False
            octets = [int(part) for part in parts]
            if any(part < 0 or part > 255 for part in octets):
                return False
            if octets[0] in (0, 127, 255) or value.startswith("169.254."):
                return False
            return True

        checks = [
            (
                ["ip", "route"],
                [
                    rf"^.*\bdev\s+wlan0\b.*\bsrc\s+{ip_pattern}\b",
                    rf"\bwlan0\b.*\bsrc\s+{ip_pattern}\b",
                ],
                re.MULTILINE,
            ),
            (
                ["ip", "addr", "show", "wlan0"],
                [
                    rf"\binet\s+{ip_pattern}(?:/\d+)?\b",
                ],
                0,
            ),
            (
                ["ifconfig", "wlan0"],
                [
                    rf"\binet\s+addr:{ip_pattern}\b",
                    rf"\binet\s+{ip_pattern}\b",
                ],
                0,
            ),
            (
                ["dumpsys", "wifi"],
                [
                    rf"\bIP:\s*/{ip_pattern}\b",
                    rf"\bLinkAddresses:\s*\[[^\]]*?{ip_pattern}/\d+",
                    rf"\bmIpAddress[=:]\s*/?{ip_pattern}\b",
                    rf"\bipAddress[=:]\s*/?{ip_pattern}\b",
                ],
                re.DOTALL,
            ),
        ]

        for command, patterns, extra_flags in checks:
            try:
                output = self.shell(command, serial=serial, timeout=4)
            except Exception:
                continue

            flags = re.IGNORECASE | extra_flags
            for pattern in patterns:
                for match in re.finditer(pattern, output or "", flags=flags):
                    ip = match.group(1)
                    if is_usable_ip(ip):
                        return ip

        return ""

    def battery_level(self, serial=None):
        try:
            output = self.shell(["dumpsys", "battery"], serial=serial, timeout=4)
        except Exception:
            return ""

        match = re.search(r"\blevel:\s*(\d+)", output, flags=re.IGNORECASE)
        return f"{match.group(1)}%" if match else ""

    def screen_resolution(self, serial=None):
        try:
            output = self.shell(["wm", "size"], serial=serial, timeout=4)
        except Exception:
            return ""

        match = re.search(r"Physical size:\s*([0-9]+x[0-9]+)", output, flags=re.IGNORECASE)
        if match:
            return match.group(1)

        match = re.search(r"\b([0-9]{3,5}x[0-9]{3,5})\b", output)
        return match.group(1) if match else ""

    def foreground_package(self, serial=None):
        checks = [
            ["dumpsys", "window"],
            ["dumpsys", "activity", "activities"],
            ["cmd", "package", "resolve-activity", "--brief", "android.intent.action.MAIN"],
        ]
        patterns = [
            r"\bmCurrentFocus[^\n]*\s([a-zA-Z][\w]*(?:\.[\w]+)+)/",
            r"\bmFocusedApp[^\n]*\s([a-zA-Z][\w]*(?:\.[\w]+)+)/",
            r"\bmResumedActivity[^\n]*\s([a-zA-Z][\w]*(?:\.[\w]+)+)/",
            r"\btopResumedActivity[^\n]*\s([a-zA-Z][\w]*(?:\.[\w]+)+)/",
            r"^([a-zA-Z][\w]*(?:\.[\w]+)+)/",
            r"\b([a-zA-Z][\w]*(?:\.[\w]+)+)/[A-Za-z0-9_.$]+",
        ]

        for command in checks:
            try:
                output = self.shell(command, serial=serial, timeout=3)
            except Exception:
                continue

            for pattern in patterns:
                match = re.search(pattern, output or "", flags=re.IGNORECASE | re.MULTILINE)
                if not match:
                    continue
                package_name = (match.group(1) or "").strip()
                if package_name and package_name != "android" and "." in package_name:
                    return package_name

        return ""

    def tcpip(self, port=5555, serial=None):
        command = []
        if serial:
            command.extend(["-s", serial])
        command.extend(["tcpip", str(port)])
        result = self.run_result(command, timeout=8)
        self._log(f"ADB tcpip {port}: {(result.stdout or '').strip()}")
        return result

    def connect(self, target):
        result = self.run_result(["connect", target], timeout=10)
        self._log(f"ADB connect {target}: {(result.stdout or '').strip()}")
        return result

    def disconnect(self, target=None):
        command = ["disconnect"]
        if target:
            command.append(target)
        result = self.run_result(command, timeout=8)
        self._log(f"ADB disconnect {' '.join(command[1:])}: {(result.stdout or '').strip()}")
        return result

    def usb(self, serial=None):
        command = []
        if serial:
            command.extend(["-s", serial])
        command.append("usb")
        result = self.run_result(command, timeout=8)
        self._log(f"ADB usb: {(result.stdout or '').strip()}")
        return result

    def repair(self):
        if not self.exists():
            raise FileNotFoundError("adb.exe no encontrado")

        with self.lock:
            self.run_process([self.adb_exe, "kill-server"], timeout=5)
            time.sleep(0.5)
            self.run_process([self.adb_exe, "start-server"], timeout=5)

        self._log("ADB repaired")
        try:
            return self.devices_output()
        except Exception:
            return ""

    def cleanup(self):
        server_stopped = self.stop_server()
        process_stopped = self.stop_packaged_processes()
        return server_stopped or process_stopped
