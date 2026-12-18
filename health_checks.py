"""Read-only diagnostics and explicitly-confirmed repair/optimization actions."""
from __future__ import annotations
import shutil, subprocess
from pathlib import Path

GAMING_PACKAGES = ["steam", "mangohud", "lib32-mangohud", "gamemode", "lib32-gamemode", "gamescope", "goverlay", "vulkan-tools", "nvidia-utils", "lib32-nvidia-utils", "protontricks", "umu-launcher"]


def run(args: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + ("\n" + p.stderr if p.stderr else "")).strip()
    except FileNotFoundError:
        return 127, f"Command not found: {args[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"Timed out: {' '.join(args)}"
    except OSError as exc:
        return 1, str(exc)


def scan_integrity(full_system: bool = False) -> dict:
    """Verify package-managed file presence. This is not an offline filesystem fsck."""
    if not shutil.which("pacman"):
        return {"ok": False, "summary": "pacman not found", "packages": [], "details": "This scan is designed for Arch/CachyOS."}
    if full_system:
        rc, output = run(["pacman", "-Qk"], 240)
        if rc not in (0, 1):
            return {"ok": False, "summary": "Full package scan could not complete", "packages": [], "details": output}
        import re
        matches = re.findall(r"^([^:\s]+):\s+\d+\s+total files,\s+([1-9]\d*)\s+missing files?", output, re.I | re.M)
        affected = sorted({name for name, _count in matches})
        checked = []
        try:
            _, listed = run(["pacman", "-Qq"], 20); checked = listed.splitlines()
        except Exception: pass
        return {"ok": not affected, "summary": f"Full scan · {len(checked)} installed packages · {len(affected)} with missing-file warnings", "packages": affected, "checked": checked, "details": output or "No missing files reported."}
    code, installed = run(["pacman", "-Qq"], 15)
    if code != 0:
        return {"ok": False, "summary": "Could not read installed package database", "packages": [], "details": installed}
    names = set(installed.splitlines())
    checked, damaged, missing = [], [], []
    for package in GAMING_PACKAGES:
        if package not in names: continue
        checked.append(package)
        rc, output = run(["pacman", "-Qk", package], 15)
        if rc != 0 or "warning:" in output.lower() or __import__("re").search(r"[1-9]\d* missing files?", output.lower()):
            damaged.append(package); missing.append(output or f"Verification returned status {rc}")
    detail = "\n".join(missing) if missing else "No missing files reported for the installed gaming packages checked."
    return {"ok": not damaged, "summary": f"Gaming stack · checked {len(checked)} packages · {len(damaged)} with reported missing files", "packages": damaged, "checked": checked, "details": detail}


def system_snapshot() -> dict:
    results = []
    for label, cmd in [
        ("Kernel", ["uname", "-r"]),
        ("Package database", ["pacman", "-Dk"]),
        ("Recent boot errors", ["journalctl", "-p", "err", "-b", "--no-pager", "-n", "35"]),
        ("Filesystem capacity", ["df", "-h", "/", "/home"]),
        ("Root filesystem type", ["findmnt", "-no", "FSTYPE,SOURCE,OPTIONS", "/"]),
    ]:
        rc, output = run(cmd, 20)
        results.append((label, rc, output or "No output"))
    return {"results": results}


def optimization_candidates() -> list[dict]:
    items = []
    if shutil.which("gamemoded") or shutil.which("gamemoderun"):
        items.append({"id":"gamemode", "title":"Use GameMode for selected games", "description":"Adds gamemoderun to the selected game's launch command. It is per-game and easy to remove.", "available":True, "action":"profile"})
    else:
        items.append({"id":"gamemode-install", "title":"Install GameMode", "description":"Optional per-game performance requests. No overclocking; install it from Gaming Tools first.", "available":False, "action":"tools"})
    if shutil.which("powerprofilesctl"):
        rc, current = run(["powerprofilesctl", "get"], 5)
        items.append({"id":"power-performance", "title":"Performance power profile", "description":f"Current profile: {current or 'unknown'}. Raises power/heat use; restore balanced after gaming.", "available":True, "action":"power", "current":current})
    else:
        items.append({"id":"power-performance", "title":"Performance power profile", "description":"power-profiles-daemon CLI not detected. No change will be made.", "available":False, "action":"none"})
    if shutil.which("systemctl"):
        rc, active = run(["systemctl", "is-enabled", "fstrim.timer"], 5)
        items.append({"id":"fstrim", "title":"Enable periodic SSD TRIM", "description":f"Timer state: {active or 'unknown'}. Helps maintain SSD housekeeping; not an FPS boost.", "available":True, "action":"trim", "current":active})
    return items


def open_action_terminal(command: list[str], title: str) -> tuple[bool, str]:
    import shlex
    script = f"echo 'Gaming Cockpit · {title}'; echo 'Review this command before proceeding.'; {shlex.join(command)}; rc=$?; echo; echo \"Exit status: $rc\"; read -r -p 'Press Enter to close...' _"
    terminals = [("konsole", ["--separate", "-e", "bash", "-lc", script]), ("kitty", ["bash", "-lc", script]), ("alacritty", ["-e", "bash", "-lc", script]), ("xterm", ["-e", "bash", "-lc", script])]
    for name, args in terminals:
        path = shutil.which(name)
        if path:
            try:
                subprocess.Popen([path, *args], start_new_session=True)
                return True, f"Opened {name}; inspect and approve the command there."
            except OSError as exc:
                return False, str(exc)
    return False, "No supported terminal found. Install Konsole or run the command manually."
