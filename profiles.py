from __future__ import annotations
import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".config/cachyos-gaming-cockpit"
PROFILE_FILE = CONFIG_DIR / "profiles.json"


def load_profiles() -> dict:
    try:
        return json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"games": {}, "templates": {}}


def save_profiles(data: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = PROFILE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(PROFILE_FILE)
