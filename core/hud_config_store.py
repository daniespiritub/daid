import json
import os

from .logging_service import ensure_dir, get_danivex_root
from .personalization_store import DEFAULT_PERSONALIZATION, deep_merge


class HudConfigStore:
    def __init__(self, edition, file_path=None):
        safe_edition = (edition or "App").strip() or "App"
        self.edition = safe_edition
        self.root_path = ensure_dir(os.path.join(get_danivex_root(), "hud", safe_edition))
        self.file_path = file_path or os.path.join(self.root_path, "hud.json")

    def defaults(self):
        return dict(DEFAULT_PERSONALIZATION["hud"])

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

        data = deep_merge(self.defaults(), raw)
        self.save(data)
        return data

    def save(self, config):
        data = deep_merge(self.defaults(), config)
        data["opacity"] = max(0.35, min(1.0, float(data.get("opacity", 0.94))))
        if data.get("mode") not in ("compact", "expanded"):
            data["mode"] = "compact"
        if data.get("size") not in ("small", "normal", "large"):
            data["size"] = "normal"
        position = str(data.get("position", "top_left")).replace("-", "_").strip().lower()
        if position not in ("top_left", "top_right", "bottom_left", "bottom_right"):
            position = "top_left"
        data["position"] = position

        metrics = data.get("metrics")
        if not isinstance(metrics, list):
            metrics = []
        metric_aliases = {"elapsed": "session"}
        allowed_metrics = {"fps", "bitrate", "connection", "profile", "battery", "temperature", "model", "android", "session"}
        normalized_metrics = []
        for metric in metrics:
            key = metric_aliases.get(str(metric).strip().lower(), str(metric).strip().lower())
            if key in allowed_metrics and key not in normalized_metrics:
                normalized_metrics.append(key)
        data["metrics"] = normalized_metrics or ["fps", "bitrate", "connection", "profile"]

        ensure_dir(self.root_path)
        with open(self.file_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
        return data
