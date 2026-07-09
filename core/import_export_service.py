import json
import os
import time

from .profile_schema import PROFILE_SCHEMA_VERSION, migrate_profiles_to_v2, validate_profile_v2


DVX_FORMAT_VERSION = 1


def make_profile_bundle(profiles, app="DaniVex Mobilador", edition="App"):
    migrated, _ = migrate_profiles_to_v2(profiles)
    return {
        "format": "danivex-profiles",
        "format_version": DVX_FORMAT_VERSION,
        "profile_schema_version": PROFILE_SCHEMA_VERSION,
        "app": app,
        "edition": edition,
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "profiles": migrated,
    }


def extract_profiles(payload):
    if isinstance(payload, dict) and isinstance(payload.get("profiles"), dict):
        return payload["profiles"]
    if isinstance(payload, dict):
        return payload
    return {}


def validate_profile_bundle(payload):
    raw_profiles = extract_profiles(payload)
    if not raw_profiles:
        return {}, ["No se encontraron perfiles."], []

    migrated, _ = migrate_profiles_to_v2(raw_profiles)
    errors = []
    warnings = []

    for name, profile in migrated.items():
        profile_errors, profile_warnings, normalized = validate_profile_v2(profile)
        if profile_errors:
            errors.extend(f"{name}: {error}" for error in profile_errors)
        if profile_warnings:
            warnings.extend(f"{name}: {warning}" for warning in profile_warnings)
        migrated[name] = normalized

    return migrated, errors, warnings


def load_json_file(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_json_file(path, payload):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
    return path
