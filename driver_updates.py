"""GPU detection and explicit, package-manager-based driver update checks."""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

NVIDIA_PACKAGES = {
    "nvidia", "nvidia-open", "nvidia-dkms", "nvidia-lts", "nvidia-utils",
    "lib32-nvidia-utils", "nvidia-settings", "nvidia-prime",
}
AMD_PACKAGES = {
    "mesa", "lib32-mesa", "vulkan-radeon", "lib32-vulkan-radeon",
    "amdvlk", "lib32-amdvlk", "linux-firmware", "linux-firmware-amdgpu", "rocm-opencl-runtime",
    "lib32-vulkan-mesa-layers",
}


def _run(args: list[str], timeout: int = 12) -> tuple[int, str]:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return result.returncode, (result.stdout or result.stderr).strip()
    except FileNotFoundError:
        return 127, f"Command not found: {args[0]}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def detect_gpus(sysfs_root: Path | str = "/sys/bus/pci/devices") -> list[dict[str, str]]:
    root = Path(sysfs_root)
    gpus = []
    try:
        devices = sorted(root.iterdir())
    except OSError:
        return []
    for device in devices:
        try:
            vendor_id = (device / "vendor").read_text().strip().lower()
            class_id = (device / "class").read_text().strip().lower()
        except OSError:
            continue
        if not class_id.startswith("0x03"):
            continue
        if vendor_id == "0x10de":
            vendor = "NVIDIA"
        elif vendor_id == "0x1002":
            vendor = "AMD"
        else:
            continue
        try:
            driver = (device / "driver").resolve().name
        except OSError:
            driver = "not bound"
        bdf = device.name
        name = f"{vendor} GPU ({bdf})"
        if shutil.which("lspci"):
            code, output = _run(["lspci", "-s", bdf], 3)
            if code == 0 and output:
                name = output.split(": ", 1)[-1]
        gpus.append({
            "vendor": vendor, "name": name, "pci_id": bdf,
            "kernel_driver": driver,
        })
    return gpus


def installed_packages() -> dict[str, str]:
    if not shutil.which("pacman"):
        return {}
    code, output = _run(["pacman", "-Q"], 15)
    if code != 0:
        return {}
    packages = {}
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            packages[parts[0]] = parts[1]
    return packages


def _amd_kernel_package(name: str) -> bool:
    lower = name.lower()
    known = {"linux", "linux-lts", "linux-zen", "linux-hardened", "linux-cachyos", "linux-cachyos-rc"}
    if lower in known:
        return True
    return (
        lower.startswith("linux-cachyos-")
        and "nvidia" not in lower
        and not lower.endswith(("-headers", "-debug"))
    )


def _driver_package(name: str, vendor: str) -> bool:
    lower = name.lower()
    if vendor == "NVIDIA":
        return (
            lower in NVIDIA_PACKAGES
            or lower.startswith("nvidia-")
            or lower.startswith("linux-cachyos-nvidia")
            or lower.startswith("lib32-nvidia")
        )
    return lower in AMD_PACKAGES or _amd_kernel_package(lower)


def pending_updates() -> dict[str, Any]:
    """Prefer checkupdates, which uses a separate temporary sync database."""
    if shutil.which("checkupdates"):
        code, output = _run(["checkupdates", "--nocolor"], 180)
        if code in (0, 2):
            return {"updates": _parse_updates(output), "source": "checkupdates", "fresh": True, "error": ""}
        return {"updates": [], "source": "checkupdates", "fresh": False, "error": output or "checkupdates failed"}
    if shutil.which("pacman"):
        code, output = _run(["pacman", "-Qu"], 20)
        if code == 0:
            return {"updates": _parse_updates(output), "source": "pacman sync database", "fresh": False,
                    "error": "pacman-contrib is not installed; results may use an older sync database."}
    return {"updates": [], "source": "unavailable", "fresh": False,
            "error": "Install pacman-contrib to enable fresh, isolated update checks."}


def _parse_updates(output: str) -> dict[str, str]:
    parsed = {}
    for line in output.splitlines():
        parts = line.split()
        # checkupdates normally prints: package old-version -> new-version.
        if len(parts) >= 4 and parts[2] == "->":
            parsed[parts[0]] = f"{parts[1]} → {parts[3]}"
        elif len(parts) >= 2:
            parsed[parts[0]] = "update available"
    return parsed


def check_driver_updates() -> dict[str, Any]:
    gpus = detect_gpus()
    installed = installed_packages()
    pending = pending_updates()
    updates = pending["updates"]
    devices = []
    for gpu in gpus:
        vendor = gpu["vendor"]
        candidates = {name: version for name, version in installed.items() if _driver_package(name, vendor)}
        relevant_updates = {name: value for name, value in updates.items() if _driver_package(name, vendor)}
        bound_driver = gpu.get("kernel_driver", "not bound").lower()
        accepted_drivers = {"nvidia", "amdgpu", "radeon"} if vendor == "AMD" else {"nvidia"}
        if bound_driver in {"", "not bound"}:
            status = "unknown"
            detail = "No kernel driver is currently bound to this GPU."
        elif bound_driver not in accepted_drivers:
            status = "unknown"
            detail = f"Kernel driver {bound_driver} is bound, but it does not match the expected {vendor} driver family."
        elif relevant_updates:
            status = "update"
            detail = f"{len(relevant_updates)} graphics package update(s) available."
        elif vendor == "AMD" and not any(_amd_kernel_package(name) for name in candidates):
            status = "unknown"
            detail = "AMD userspace packages were found, but no supported installed kernel package was identified for the in-kernel amdgpu driver."
        elif pending["fresh"] and candidates:
            status = "current"
            detail = "No updates for the detected graphics stack packages in the fresh package check."
        elif candidates:
            status = "unknown"
            detail = "Installed graphics packages found, but the package check was not fresh."
        else:
            status = "unknown"
            detail = "No matching vendor driver packages were identified; the kernel driver may be built in or managed differently."
        devices.append({
            **gpu,
            "installed_packages": candidates,
            "updates": relevant_updates,
            "status": status,
            "detail": detail,
        })
    return {
        "devices": devices,
        "checked_at": time.time(),
        "source": pending["source"],
        "fresh": pending["fresh"],
        "error": pending["error"],
    }
