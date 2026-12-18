"""Detection and explicit terminal-based installation for gaming tools."""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

import tool_catalog


def command_exists(name: str) -> bool:
    return bool(name and shutil.which(name))


def installed_package_set() -> set[str]:
    if not shutil.which("pacman"):
        return set()
    try:
        result = subprocess.run(["pacman", "-Q"], capture_output=True, text=True, timeout=5)
        if result.returncode != 0:
            return set()
        return {line.split()[0] for line in result.stdout.splitlines() if line.split()}
    except (OSError, subprocess.TimeoutExpired):
        return set()


def package_installed(package: str, installed: set[str] | None = None) -> bool:
    if installed is not None:
        return package in installed
    return package in installed_package_set()


def flatpak_installed(app_id: str) -> bool:
    if not app_id or not shutil.which("flatpak"):
        return False
    try:
        result = subprocess.run(["flatpak", "info", app_id], capture_output=True, text=True, timeout=4)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def detect_tool(tool: dict, installed_packages: set[str] | None = None) -> dict:
    package_states = [package_installed(p, installed_packages) for p in tool.get("packages", [])]
    command_states = [command_exists(c) for c in tool.get("commands", [])]
    flatpak_ok = flatpak_installed(tool.get("flatpak_id", ""))
    is_installed = any(package_states) or any(command_states) or flatpak_ok
    if tool["id"] == "steam":
        is_installed = is_installed or Path.home().joinpath(".local/share/Steam").exists() or flatpak_installed("com.valvesoftware.Steam")
    if tool["id"] == "a2qlinux":
        is_installed = Path.home().joinpath(".local/bin/a2qlinux-steam").exists()
    if tool["id"] == "kwin-sharpen":
        is_installed = Path.home().joinpath(".local/lib/qt6/plugins/kwin/effects/plugins/kwin_effect_live_sharpen.so").exists()
    if is_installed:
        detail = "Installed"
        if flatpak_ok:
            detail = "Installed · Flatpak"
        elif any(package_states):
            detail = "Installed · " + ", ".join(p for p, ok in zip(tool.get("packages", []), package_states) if ok)
    else:
        missing = [p for p, ok in zip(tool.get("packages", []), package_states) if not ok]
        detail = "Not installed" if missing else "Not detected"
    optional_states = [package_installed(p, installed_packages) for p in tool.get("optional_packages", [])]
    return {"installed": is_installed, "detail": detail, "package_states": package_states,
            "optional_states": optional_states,
            "optional_missing": [p for p, ok in zip(tool.get("optional_packages", []), optional_states) if not ok],
            "flatpak_installed": flatpak_ok}


def terminal_script(command: list[str], label: str) -> str:
    safe = shlex.join(command)
    return (
        f"echo 'CachyOS Gaming Cockpit · {label}'; "
        f"echo 'Review the package plan and confirm it in this terminal.'; echo; "
        f"{safe}; rc=$?; echo; "
        f"if [ $rc -eq 0 ]; then echo 'Operation finished successfully.'; "
        f"else echo \"Operation exited with status $rc.\"; fi; "
        "echo; read -r -p 'Press Enter to close this window...' _"
    )


def open_terminal_command(command: list[str], label: str) -> tuple[bool, str]:
    """Open a visible terminal; never run pacman/AUR builds invisibly."""
    script = terminal_script(command, label)
    terminals = [
        ("konsole", ["--separate", "-e", "bash", "-lc", script]),
        ("kitty", ["bash", "-lc", script]),
        ("alacritty", ["-e", "bash", "-lc", script]),
        ("foot", ["bash", "-lc", script]),
        ("xterm", ["-e", "bash", "-lc", script]),
    ]
    for binary, args in terminals:
        path = shutil.which(binary)
        if path:
            try:
                subprocess.Popen([path, *args], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True, f"Opened {binary} for {label}. Review and approve the package operation there."
            except OSError as exc:
                last_error = str(exc)
    return False, "No supported terminal emulator found. Install/open Konsole, then retry."


def install_tool(tool: dict) -> tuple[bool, str]:
    kind = tool.get("kind", "repo")
    packages = tool.get("packages", [])
    if not packages:
        return False, "No package is configured for this tool."
    if kind == "repo":
        if not shutil.which("pacman"):
            return False, "pacman was not found."
        command = ["sudo", "pacman", "-S", "--needed", *packages]
        return open_terminal_command(command, f"Install {tool['name']}")
    if kind == "aur":
        if not shutil.which("shelly"):
            return False, "Shelly is required for AUR installs. Install it with: sudo pacman -S --needed shelly"
        command = ["shelly", "install", "aur", *packages]
        return open_terminal_command(command, f"AUR install · {tool['name']}")
    if kind == "flatpak":
        app_id = tool.get("flatpak_id")
        if not shutil.which("flatpak"):
            return False, "Flatpak is not installed."
        command = ["flatpak", "install", "flathub", app_id]
        return open_terminal_command(command, f"Flatpak install · {tool['name']}")
    return False, "This item is detected locally and is not installed through the Cockpit."


def install_optional_packages(tool: dict, packages: list[str]) -> tuple[bool, str]:
    if not packages:
        return False, "No optional packages are pending."
    return open_terminal_command(["sudo", "pacman", "-S", "--needed", *packages], f"Optional support · {tool['name']}")


def curated_tools() -> list[dict]:
    return tool_catalog.TOOLS
