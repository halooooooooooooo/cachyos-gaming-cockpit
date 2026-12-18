"""Safe, reversible power-profiles-daemon integration for hardware presets."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

PROFILE_NAMES = ("performance", "balanced", "power-saver")


def state_path() -> Path:
    return Path.home() / ".config/cachyos-gaming-cockpit/hardware-profile-state.json"


def _run(args: list[str], timeout: int = 8) -> tuple[int, str]:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return result.returncode, (result.stdout or result.stderr).strip()
    except FileNotFoundError:
        return 127, f"Command not found: {args[0]}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def available_profiles() -> list[str]:
    if not shutil.which("powerprofilesctl"):
        return []
    code, output = _run(["powerprofilesctl", "list"])
    if code != 0:
        return []
    found = []
    for line in output.splitlines():
        stripped = line.strip().lstrip("*").strip()
        name = stripped.split(":", 1)[0].strip()
        if name in PROFILE_NAMES and name not in found:
            found.append(name)
    return found


def current_profile() -> str | None:
    if not shutil.which("powerprofilesctl"):
        return None
    code, output = _run(["powerprofilesctl", "get"])
    return output.strip() if code == 0 and output.strip() in PROFILE_NAMES else None


def inspect() -> dict[str, Any]:
    available = available_profiles()
    current = current_profile()
    return {
        "available": available,
        "current": current,
        "supported": bool(available and current),
        "message": "Power Profiles Daemon detected." if available and current else
                   "powerprofilesctl / power-profiles-daemon is not available.",
    }


def _read_state(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def apply_profile(profile: str, path: Path | None = None, automatic: bool = False) -> tuple[bool, str]:
    if profile not in PROFILE_NAMES:
        return False, f"Unsupported power profile: {profile}"
    available = available_profiles()
    if profile not in available:
        return False, f"The {profile} profile is not exposed by this hardware / power daemon."
    current = current_profile()
    if current == profile:
        return True, f"{profile} is already active."
    if current is None:
        return False, "Couldn't read the current power profile."
    target = path or state_path()
    state = _read_state(target)
    # Keep the first previous state until it is restored. Re-applying a profile
    # must not replace the original state with the already modified value.
    if automatic:
        # Session automation restores the profile that was active immediately
        # before the game started, even when a manual preset was active before it.
        state = {"previous": current}
    elif not state.get("previous"):
        state = {"previous": current}
    code, message = _run(["powerprofilesctl", "set", profile])
    if code != 0:
        return False, message or "powerprofilesctl could not change the profile."
    actual = current_profile()
    if actual != profile:
        return False, f"Requested {profile}, but the active profile is {actual or 'unknown'}."
    state["applied"] = profile
    state["automatic"] = bool(automatic)
    state["last_result"] = actual
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temp.replace(target)
    return True, f"Power profile set to {profile}. Previous profile {state['previous']} is saved for restore."


def restore_previous(path: Path | None = None, automatic_only: bool = False) -> tuple[bool, str]:
    target = path or state_path()
    state = _read_state(target)
    previous = state.get("previous")
    applied = state.get("applied")
    if automatic_only and not state.get("automatic"):
        return False, "No automatic gaming power-profile change is waiting to be restored."
    if previous not in PROFILE_NAMES or applied not in PROFILE_NAMES:
        return False, "No saved Cockpit power-profile change is available to restore."
    current = current_profile()
    if current != applied:
        return False, f"Current profile is {current or 'unknown'}, not the Cockpit-applied {applied}. Nothing was changed."
    available = available_profiles()
    if previous not in available:
        return False, f"Previous profile {previous} is not currently available."
    code, message = _run(["powerprofilesctl", "set", previous])
    if code != 0:
        return False, message or "Could not restore the previous power profile."
    actual = current_profile()
    if actual != previous:
        return False, f"Restore requested {previous}, but the active profile is {actual or 'unknown'}."
    try:
        target.unlink(missing_ok=True)
    except OSError:
        pass
    return True, f"Restored the previous profile: {previous}."


def recommended_targets(available: list[str]) -> dict[str, str]:
    gaming = "performance" if "performance" in available else ("balanced" if "balanced" in available else (available[0] if available else ""))
    quiet = "power-saver" if "power-saver" in available else ("balanced" if "balanced" in available else gaming)
    return {"gaming": gaming, "quiet": quiet}
