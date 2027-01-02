"""
profile_store.py — Local JSON persistence + export/import helpers for saved birth profiles.

NOTE: On Streamlit Community Cloud, local files are ephemeral across reboots/redeploys.
Users can download and re-upload profiles.json from the sidebar backup expander.
"""

import json
import os
from typing import Dict, Any

DEFAULT_PROFILES_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "profiles.json",
)

DEFAULT_SEED_PROFILE: Dict[str, Any] = {
    "name": "Sai",
    "day": 7,
    "month": 10,
    "year": 1997,
    "hour": 5,
    "minute": 21,
    "city": "Fort Wayne, IN, USA",
}


def _normalize_profile(raw: Dict[str, Any], fallback_name: str = "") -> Dict[str, Any]:
    """Validate and coerce a single birth profile dict."""
    name = str(raw.get("name", fallback_name)).strip()
    if not name:
        raise ValueError("Profile name cannot be empty.")

    day = int(raw.get("day", 1))
    month = int(raw.get("month", 1))
    year = int(raw.get("year", 2000))
    hour = int(raw.get("hour", 0))
    minute = int(raw.get("minute", 0))
    city = str(raw.get("city", "")).strip()

    if not (1 <= day <= 31 and 1 <= month <= 12 and 1800 <= year <= 2100):
        raise ValueError(f"Invalid date for profile '{name}'.")
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Invalid time for profile '{name}'.")
    if not city:
        raise ValueError(f"Birth city cannot be empty for profile '{name}'.")

    return {
        "name": name,
        "day": day,
        "month": month,
        "year": year,
        "hour": hour,
        "minute": minute,
        "city": city,
    }


def load_profiles(path: str = DEFAULT_PROFILES_PATH) -> Dict[str, Dict[str, Any]]:
    """Load profiles from JSON file, seeding with the default profile if missing/empty."""
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                cleaned: Dict[str, Dict[str, Any]] = {}
                for key, val in data.items():
                    if isinstance(val, dict):
                        try:
                            prof = _normalize_profile(val, fallback_name=str(key))
                            cleaned[prof["name"]] = prof
                        except Exception:
                            continue
                if cleaned:
                    return cleaned
        except Exception:
            pass
    return {DEFAULT_SEED_PROFILE["name"]: dict(DEFAULT_SEED_PROFILE)}


def save_profiles(profiles: Dict[str, Dict[str, Any]], path: str = DEFAULT_PROFILES_PATH) -> None:
    """Persist profiles cleanly to disk (UTF-8, pretty-printed)."""
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(profiles, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, path)


def upsert_profile(
    profiles: Dict[str, Dict[str, Any]],
    name: str,
    day: int,
    month: int,
    year: int,
    hour: int,
    minute: int,
    city: str,
    path: str = DEFAULT_PROFILES_PATH,
) -> Dict[str, Dict[str, Any]]:
    """Insert or update a profile and persist to disk."""
    prof = _normalize_profile({
        "name": name,
        "day": day,
        "month": month,
        "year": year,
        "hour": hour,
        "minute": minute,
        "city": city,
    })
    updated = dict(profiles)
    updated[prof["name"]] = prof
    try:
        save_profiles(updated, path=path)
    except OSError:
        # Read-only or ephemeral filesystem fallback: keep updated dict in session state
        pass
    return updated


def delete_profile(
    profiles: Dict[str, Dict[str, Any]],
    name: str,
    path: str = DEFAULT_PROFILES_PATH,
) -> Dict[str, Dict[str, Any]]:
    """Delete a profile by name and persist to disk."""
    updated = dict(profiles)
    updated.pop(name, None)
    try:
        save_profiles(updated, path=path)
    except OSError:
        pass
    return updated


def export_profiles_json(profiles: Dict[str, Dict[str, Any]]) -> str:
    """Serialize profiles dict to formatted JSON string for download."""
    return json.dumps(profiles, indent=2, ensure_ascii=False)


def import_profiles_json(raw_bytes: bytes) -> Dict[str, Dict[str, Any]]:
    """Parse and validate uploaded profiles.json bytes."""
    data = json.loads(raw_bytes.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object mapping profile names to birth details.")
    imported: Dict[str, Dict[str, Any]] = {}
    for key, val in data.items():
        if isinstance(val, dict):
            prof = _normalize_profile(val, fallback_name=str(key))
            imported[prof["name"]] = prof
    if not imported:
        raise ValueError("No valid profiles found in the uploaded file.")
    return imported
