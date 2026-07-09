import threading
import time


OFFICIAL_DISCORD_CLIENT_ID = "1521787124754546750"
DISCORD_LARGE_TEXT = "DaniVex"
DISCORD_LARGE_IMAGE = "danivex_logo"


class DiscordRpcService:
    """Optional Discord Rich Presence wrapper.

    The app must keep working when Discord is closed or pypresence is missing,
    so every public method is intentionally best-effort.
    """

    def __init__(self, edition="App", logger=None):
        self.edition = edition or "App"
        self.logger = logger
        self.enabled = False
        self.client_id = OFFICIAL_DISCORD_CLIENT_ID
        self.rpc = None
        self.rpc_clients = []
        self.connected = False
        self.connected_pipes = []
        self.started_at = None
        self.last_update = 0
        self.last_error = ""
        self._missing_dependency_logged = False
        self._lock = threading.RLock()

    def _log(self, message):
        if not self.logger:
            return
        try:
            self.logger.write_event(message)
        except Exception:
            pass

    def configure(self, config=None):
        config = config if isinstance(config, dict) else {}
        enabled = bool(config.get("enabled", False))
        client_id = OFFICIAL_DISCORD_CLIENT_ID

        with self._lock:
            changed = enabled != self.enabled or client_id != self.client_id
            self.enabled = enabled
            self.client_id = client_id

            if changed and self.connected:
                self._disconnect_locked(clear=True)

        return self.status()

    def status(self):
        if not self.enabled:
            return "Desactivado"
        if self.connected:
            if len(self.connected_pipes) > 1:
                return f"Conectado a Discord ({len(self.connected_pipes)})"
            return "Conectado a Discord"
        if self.last_error:
            return "Esperando Discord"
        return "Listo"

    def _presence_class(self):
        try:
            from pypresence import Presence
            return Presence
        except Exception as exc:
            self.last_error = str(exc)
            if not self._missing_dependency_logged:
                self._log(f"Discord RPC dependency unavailable: {exc}")
                self._missing_dependency_logged = True
            return None

    def _connect_locked(self):
        if not self.enabled or not self.client_id:
            return False
        if self.connected and self.rpc_clients:
            return True

        presence_class = self._presence_class()
        if presence_class is None:
            return False

        self._disconnect_locked(clear=False)
        errors = []

        for pipe in range(10):
            try:
                client = presence_class(self.client_id, pipe=pipe)
                client.connect()
                self.rpc_clients.append((client, pipe))
                self.connected_pipes.append(pipe)
                self._log(f"Discord RPC connected on pipe {pipe}")
            except Exception as exc:
                errors.append(f"pipe {pipe}: {exc}")

        if self.rpc_clients:
            self.rpc = self.rpc_clients[0][0]
            self.connected = True
            self.last_error = ""
            return True

        self.last_error = errors[0] if errors else "Discord no disponible"
        self.connected = False
        self.rpc = None
        self._log(f"Discord RPC unavailable: {self.last_error}")
        if len(errors) > 1:
            self._log("Discord RPC pipe scan: " + " | ".join(errors[:4]))
        return False

    def _disconnect_locked(self, clear=False):
        clients = list(self.rpc_clients)
        if self.rpc is not None and all(client is not self.rpc for client, _pipe in clients):
            clients.append((self.rpc, None))

        for client, _pipe in clients:
            try:
                if client is not None and clear:
                    client.clear()
            except Exception:
                pass

            try:
                if client is not None:
                    client.close()
            except Exception:
                pass

        self.rpc = None
        self.rpc_clients = []
        self.connected_pipes = []
        self.connected = False
        self.last_update = 0

    def start_session(self, profile, connection, android_app="", activity="", fps="", bitrate=""):
        with self._lock:
            if not self.started_at:
                self.started_at = int(time.time())
        self.update_session(
            profile,
            connection,
            android_app=android_app,
            force=True,
            activity=activity,
            fps=fps,
            bitrate=bitrate,
        )

    def update_session(self, profile, connection, android_app="", force=False, activity="", fps="", bitrate=""):
        now = time.time()

        with self._lock:
            if not self.enabled or not self.client_id:
                return False
            if not force and now - self.last_update < 15:
                return True
            if not self._connect_locked():
                return False

            profile_text = str(profile or "Perfil DaniVex").strip()
            connection_text = str(connection or "USB/WiFi").strip()
            activity_text = str(activity or android_app or connection_text or "Esperando dispositivo").strip()
            metric_parts = []
            if fps:
                metric_parts.append(str(fps).strip())
            if bitrate:
                metric_parts.append(str(bitrate).strip())

            details = f"Perfil: {profile_text}"
            if metric_parts:
                details += " | " + " | ".join(metric_parts)

            payload = {
                "details": details[:128],
                "state": activity_text[:128],
                "start": int(self.started_at or now),
                "large_image": DISCORD_LARGE_IMAGE,
                "large_text": DISCORD_LARGE_TEXT,
            }

            if self._update_connected_clients_locked(payload, now):
                return True

            self._disconnect_locked(clear=False)
            if self._connect_locked() and self._update_connected_clients_locked(payload, now):
                self._log("Discord RPC reconnected")
                return True

            return False

    def _update_connected_clients_locked(self, payload, now):
        active_clients = []
        failures = []

        for client, pipe in list(self.rpc_clients):
            try:
                client.update(**payload)
                active_clients.append((client, pipe))
            except Exception as exc:
                failures.append(f"pipe {pipe}: {exc}")
                try:
                    client.close()
                except Exception:
                    pass

        self.rpc_clients = active_clients
        self.connected_pipes = [pipe for _client, pipe in active_clients]
        self.rpc = active_clients[0][0] if active_clients else None
        self.connected = bool(active_clients)

        if failures:
            self.last_error = failures[0]
            self._log("Discord RPC update failed: " + " | ".join(failures[:4]))

        if active_clients:
            self.last_update = now
            self.last_error = ""
            return True

        return False

    def stop_session(self):
        with self._lock:
            self.started_at = None
            self._disconnect_locked(clear=True)
