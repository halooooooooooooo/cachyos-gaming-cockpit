"""Read-only diagnostics and explicitly-confirmed repair/optimization actions."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

GAMING_PACKAGES = [
    "steam", "mangohud", "lib32-mangohud", "gamemode", "lib32-gamemode",
    "gamescope", "goverlay", "vulkan-tools", "nvidia-utils",
    "lib32-nvidia-utils", "protontricks", "umu-launcher",
]
PACKAGE_NAME_RE = re.compile(r"^[A-Za-z0-9@._+:-]+$")


def run(args: list[str], timeout: int = 30) -> tuple[int, str]:
    try:
        process = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return process.returncode, (
            process.stdout + ("\n" + process.stderr if process.stderr else "")
        ).strip()
    except FileNotFoundError:
        return 127, f"Command not found: {args[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"Timed out: {' '.join(args)}"
    except OSError as exc:
        return 1, str(exc)


def _integrity_warnings(output: str) -> dict[str, list[str]]:
    """Collect pacman -Qkk warnings keyed by owning package."""
    found: dict[str, list[str]] = {}
    for line in (output or "").splitlines():
        stripped = line.strip()
        match = re.match(r"^warning:\s+([^:\s]+):\s+(.+)$", stripped, re.I)
        if match:
            found.setdefault(match.group(1), []).append(match.group(2).strip())
            continue
        summary = re.match(
            r"^([^:\s]+):\s+\d+\s+total files,\s+(\d+)\s+(missing|altered) files?$",
            stripped,
            re.I,
        )
        if summary and int(summary.group(2)) > 0:
            count = int(summary.group(2))
            category = summary.group(3).lower()
            found.setdefault(summary.group(1), []).append(f"{count} {category} file(s)")
    return found


def scan_integrity(full_system: bool = False) -> dict:
    """Verify package-managed files with pacman -Qkk; this is not a filesystem fsck."""
    if not shutil.which("pacman"):
        return {
            "ok": False,
            "summary": "pacman not found",
            "packages": [],
            "details": "This scan is designed for Arch/CachyOS.",
            "checked": [],
            "complete": False,
        }

    if full_system:
        rc, output = run(["pacman", "-Qkk"], 300)
        if rc not in (0, 1):
            return {
                "ok": False,
                "summary": "Full package integrity scan could not complete",
                "packages": [],
                "details": output,
                "checked": [],
                "complete": False,
            }
        warnings = _integrity_warnings(output)
        list_rc, listed = run(["pacman", "-Qq"], 30)
        checked = listed.splitlines() if list_rc == 0 else []
        affected = sorted(set(warnings).intersection(checked))
        details = "\n".join(
            f"{package}:\n" + "\n".join(f"  • {warning}" for warning in warnings[package])
            for package in affected
        ) or "No package-managed file warnings were reported."
        return {
            "ok": not affected and list_rc == 0,
            "summary": f"Full integrity scan · {len(checked)} installed packages · {len(affected)} with file warnings",
            "packages": affected,
            "checked": checked,
            "warnings": warnings,
            "details": details,
            "complete": list_rc == 0,
        }

    code, installed = run(["pacman", "-Qq"], 30)
    if code != 0:
        return {
            "ok": False,
            "summary": "Could not read installed package database",
            "packages": [],
            "details": installed,
            "checked": [],
            "complete": False,
        }
    names = set(installed.splitlines())
    checked, warnings, failures = [], {}, []
    for package in GAMING_PACKAGES:
        if package not in names:
            continue
        checked.append(package)
        rc, output = run(["pacman", "-Qkk", package], 40)
        package_warnings = _integrity_warnings(output)
        if package_warnings:
            warnings.update(package_warnings)
        elif rc not in (0, 1):
            failures.append(f"{package}: verification command failed (exit {rc})\n{output}")
    damaged = sorted(set(warnings).intersection(checked))
    details = "\n".join(
        f"{package}:\n" + "\n".join(f"  • {warning}" for warning in warnings[package])
        for package in damaged
    )
    if failures:
        details = (details + "\n\n" if details else "") + "\n".join(failures)
    if not details:
        details = "No package-managed file warnings were reported for the installed gaming packages checked."
    return {
        "ok": not damaged and not failures,
        "summary": f"Gaming stack · checked {len(checked)} packages · {len(damaged)} with file warnings",
        "packages": damaged,
        "checked": checked,
        "warnings": warnings,
        "details": details,
        "complete": not failures,
    }


def _event_timestamp(line: str) -> str | None:
    iso = re.search(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}", line)
    if iso:
        return iso.group(0)
    classic = re.search(r"\b[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}", line)
    return classic.group(0) if classic else None


def classify_kernel_events(output: str) -> list[dict]:
    """Collapse multi-line kernel traces into concise, deduplicated findings."""
    lines = [line.strip() for line in (output or "").splitlines() if line.strip()]
    text = "\n".join(lines)
    if not text:
        return []

    patterns = [
        {
            "id": "storage-btrfs",
            "patterns": (r"\bBTRFS\b.*\b(error|critical|corrupt|checksum)\b", r"parent transid verify failed", r"corrupt leaf"),
            "severity": "critical",
            "category": "Storage",
            "title": "Btrfs reports a filesystem error",
            "summary": "The kernel logged a Btrfs integrity or metadata error. Back up important data and investigate the filesystem before attempting repairs.",
            "next_step": "Do not run filesystem repair on the mounted root volume. Back up important data and use the filesystem's offline recovery guidance.",
        },
        {
            "id": "storage-io",
            "patterns": (r"\bI/O error\b", r"nvme.*\b(timeout|reset|abort|failed)\b", r"blk_update_request"),
            "severity": "critical",
            "category": "Storage",
            "title": "Storage I/O warning",
            "summary": "The kernel logged a storage I/O or NVMe controller warning. This can be caused by a device, controller, connection or driver problem.",
            "next_step": "Back up important data, inspect SMART/NVMe health and check whether the warning repeats. This cannot be repaired safely by reinstalling packages.",
        },
        {
            "id": "nvidia-xid",
            "patterns": (r"\bNVRM:\s*Xid\b", r"GPU has fallen off the bus"),
            "severity": "error",
            "category": "GPU driver",
            "title": "NVIDIA GPU fault reported",
            "summary": "The NVIDIA driver reported a GPU Xid or device-loss event. This is a driver/device diagnostic, not package-file corruption.",
            "next_step": "Check the NVIDIA driver version, GPU Xid details and whether the event repeats. Do not automatically downgrade or reinstall the driver.",
        },
        {
            "id": "nvidia-drm-flip",
            "patterns": (
                r"__nv_drm_handle_flip_event",
                r"nv_drm_event_callback",
                r"nvKmsKapiHandleEventQueueChange",
            ),
            "severity": "warning",
            "category": "GPU driver",
            "title": "NVIDIA display pipeline warning",
            "summary": "A kernel warning occurred in NVIDIA DRM display flip/event handling. A single event does not establish driver corruption or hardware damage.",
            "next_step": "If you notice flicker, black screens, wake-from-sleep failures or freezes, compare the installed NVIDIA driver and kernel versions and check whether this event repeats. Otherwise monitor it.",
        },
        {
            "id": "kernel-crash",
            "patterns": (r"\bkernel panic\b", r"\bBUG:\s+kernel", r"\bOops:", r"general protection fault"),
            "severity": "critical",
            "category": "Kernel",
            "title": "Kernel fault detected",
            "summary": "The kernel logged a panic, BUG, Oops or protection fault. The surrounding journal is needed to identify the responsible component.",
            "next_step": "Preserve the journal and crash context. Do not attempt automatic driver or kernel replacement from this finding alone.",
        },
        {
            "id": "kernel-warning",
            "patterns": (r"\bWARNING:\s+CPU:", r"\bWARNING:.*at\s+", r"\bTainted:.*\bW\b"),
            "severity": "warning",
            "category": "Kernel",
            "title": "Kernel warning detected",
            "summary": "The kernel recorded a warning. It is grouped into one event instead of displaying every stack-trace line.",
            "next_step": "Review the component and check whether the warning is recurring or accompanied by symptoms.",
        },
    ]

    findings = []
    covered_timestamps: set[str] = set()
    for item in patterns:
        matched_lines = [
            line for line in lines
            if any(re.search(pattern, line, re.I) for pattern in item["patterns"])
        ]
        if not matched_lines:
            continue

        # The "Tainted: W" marker is part of many stack traces. Once a more
        # specific driver/storage/kernel fault has claimed that timestamp,
        # do not create a second generic warning for the same incident.
        if item["id"] == "kernel-warning":
            filtered = []
            for line in matched_lines:
                timestamp = _event_timestamp(line)
                if timestamp and timestamp in covered_timestamps:
                    continue
                if not timestamp and findings:
                    continue
                filtered.append(line)
            matched_lines = filtered
            if not matched_lines:
                continue

        timestamps = {_event_timestamp(line) for line in matched_lines}
        timestamps.discard(None)
        occurrences = len(timestamps) if timestamps else 1
        covered_timestamps.update(timestamps)
        findings.append({
            "id": item["id"],
            "severity": item["severity"],
            "category": item["category"],
            "title": item["title"],
            "summary": item["summary"],
            "next_step": item["next_step"],
            "occurrences": max(1, occurrences),
            "examples": matched_lines[:3],
            "repairable": False,
        })
    return findings


def _result_map(snapshot: dict) -> dict[str, tuple[int, str]]:
    return {
        label: (int(code), str(output))
        for label, code, output in snapshot.get("results", [])
    }


def _root_disk_percent(output: str) -> int | None:
    lines = (output or "").splitlines()
    for line in lines[1:]:
        fields = line.split()
        if len(fields) >= 6 and fields[-1] == "/":
            match = re.search(r"(\d+)%", fields[-2])
            return int(match.group(1)) if match else None
    return None


def build_scan_report(integrity: dict, snapshot: dict) -> dict:
    """Build a user-facing status summary and separate repairable from diagnostic-only issues."""
    results = _result_map(snapshot)
    findings: list[dict] = []

    package_ok = bool(integrity.get("complete", False))
    package_warnings = list(integrity.get("packages", []))
    if package_warnings:
        findings.append({
            "id": "package-files",
            "severity": "warning",
            "category": "Package files",
            "title": f"{len(package_warnings)} package(s) have file warnings",
            "summary": "Pacman found missing or changed files in packages it manages.",
            "details": integrity.get("details", ""),
            "packages": package_warnings,
            "repairable": True,
        })
    elif not package_ok:
        findings.append({
            "id": "package-scan",
            "severity": "error",
            "category": "Package files",
            "title": "Package integrity check incomplete",
            "summary": integrity.get("summary", "The package file check could not complete."),
            "details": integrity.get("details", ""),
            "packages": [],
            "repairable": False,
        })

    db_rc, db_output = results.get("Package database", (127, "Package database check unavailable"))
    db_clean = db_rc == 0 and (
        "no database errors have been found" in db_output.lower()
        or not re.search(r"\b(error|warning|missing|invalid)\b", db_output, re.I)
    )
    if not db_clean:
        findings.append({
            "id": "package-database",
            "severity": "error",
            "category": "Package database",
            "title": "Package database needs review",
            "summary": "Pacman reported a database issue or the check could not complete.",
            "details": db_output,
            "repairable": False,
        })

    kernel_rc, _kernel_output = results.get("Recent kernel warnings", (127, ""))
    kernel_events = snapshot.get("kernel_findings", [])
    findings.extend(kernel_events)

    disk_rc, disk_output = results.get("Filesystem capacity", (127, "Filesystem check unavailable"))
    disk_percent = _root_disk_percent(disk_output)
    if disk_percent is None or disk_rc != 0:
        storage_status = "unknown"
        findings.append({
            "id": "storage-check",
            "severity": "warning",
            "category": "Storage",
            "title": "Storage capacity could not be checked",
            "summary": "The disk-space command did not return a reliable root filesystem usage result.",
            "repairable": False,
        })
    elif disk_percent >= 95:
        storage_status = "critical"
        findings.append({
            "id": "root-storage",
            "severity": "error",
            "category": "Storage",
            "title": "Root filesystem is almost full",
            "summary": f"The root filesystem is {disk_percent}% full. Free space before large installs or updates.",
            "repairable": False,
        })
    elif disk_percent >= 85:
        storage_status = "warning"
        findings.append({
            "id": "root-storage",
            "severity": "warning",
            "category": "Storage",
            "title": "Root filesystem is getting full",
            "summary": f"The root filesystem is {disk_percent}% full. Consider clearing files you no longer need.",
            "repairable": False,
        })
    else:
        storage_status = "clean"

    package_status = "warning" if package_warnings else ("clean" if package_ok else "unknown")
    database_status = "clean" if db_clean else "error"
    kernel_status = "warning" if kernel_events else ("clean" if kernel_rc == 0 else "unknown")
    if kernel_rc != 0:
        findings.append({
            "id": "kernel-journal-check",
            "severity": "warning",
            "category": "Kernel",
            "title": "Kernel journal could not be checked",
            "summary": "The current-boot kernel journal did not return a reliable result. No clean bill of health is assumed.",
            "repairable": False,
        })
    repairable_packages = sorted({
        str(package) for package in package_warnings
        if package in set(integrity.get("checked", []))
        and PACKAGE_NAME_RE.fullmatch(str(package))
    })
    repairable_ids = {"package-files"} if repairable_packages else set()
    repairable_findings = [item for item in findings if item["id"] in repairable_ids]
    diagnostic_findings = [item for item in findings if not item.get("repairable")]

    if findings:
        headline = f"{len(findings)} item needs attention" if len(findings) == 1 else f"{len(findings)} items need attention"
    else:
        headline = "System checks look good"
    return {
        "headline": headline,
        "findings": findings,
        "repairable_packages": repairable_packages,
        "repairable_count": len(repairable_packages),
        "diagnostic_count": len(diagnostic_findings),
        "checks": {
            "package_files": {"status": package_status, "detail": integrity.get("summary", "Not checked")},
            "package_database": {"status": database_status, "detail": "Pacman database metadata"},
            "kernel": {
                "status": kernel_status,
                "detail": f"{len(kernel_events)} grouped warning type(s)" if kernel_events else ("No kernel warnings in the current boot journal" if kernel_rc == 0 else "Kernel journal could not be read"),
            },
            "storage": {
                "status": storage_status,
                "detail": (
                    f"{results.get('Root filesystem type', (0, 'Unknown filesystem'))[1].split()[0].upper()} · {disk_percent}% used"
                    if disk_percent is not None
                    else "Usage unavailable"
                ),
                "percent": disk_percent,
            },
        },
        "raw_report": "\n\n".join(
            f"=== {label} (exit {code}) ===\n{output}"
            for label, code, output in snapshot.get("results", [])
        ),
    }


def system_snapshot() -> dict:
    results = []
    commands = [
        ("Kernel", ["uname", "-r"], 10),
        ("Package database", ["pacman", "-Dk"], 30),
        (
            "Recent kernel warnings",
            ["journalctl", "-k", "-b", "-p", "warning..alert", "--no-pager", "-o", "short-iso", "-n", "300"],
            30,
        ),
        ("Filesystem capacity", ["df", "-P", "-h", "/"], 15),
        ("Root filesystem type", ["findmnt", "-no", "FSTYPE,SOURCE,OPTIONS", "/"], 10),
    ]
    for label, command, timeout in commands:
        code, output = run(command, timeout)
        results.append((label, code, output or "No output"))
    kernel_output = next((output for label, _code, output in results if label == "Recent kernel warnings"), "")
    return {
        "results": results,
        "kernel_findings": classify_kernel_events(kernel_output),
    }


def repair_packages_command(packages: list[str]) -> list[str]:
    """Build a bounded pacman reinstall command from validated installed package names."""
    safe = sorted({str(package) for package in packages})
    if not safe:
        raise ValueError("There are no repairable packages in the scan result.")
    invalid = [package for package in safe if not PACKAGE_NAME_RE.fullmatch(package)]
    if invalid:
        raise ValueError("The scan returned an invalid package name; no repair command was built.")
    return ["sudo", "pacman", "-S", *safe]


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
