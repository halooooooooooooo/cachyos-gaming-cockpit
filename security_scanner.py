"""Safe, explicit ClamAV scanning for user-selected folders."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Callable


EXCLUDED_ROOTS = {Path("/"), Path("/proc"), Path("/sys"), Path("/dev"), Path("/run")}


def clamav_binary() -> str | None:
    return shutil.which("clamscan")


def freshclam_binary() -> str | None:
    return shutil.which("freshclam")


def definitions_available(
    system_dir: Path | str = "/var/lib/clamav",
    user_dir: Path | str | None = None,
) -> bool:
    roots = [Path(system_dir)]
    if user_dir is not None:
        roots.append(Path(user_dir))
    else:
        roots.append(Path.home() / ".local/share/clamav")
    for root in roots:
        try:
            if any(root.glob("*.cvd")) or any(root.glob("*.cld")):
                return True
        except OSError:
            continue
    return False


def scan_command(target: Path | str, binary: str | None = None) -> list[str]:
    """Build a non-destructive scan command; never remove or quarantine files."""
    executable = binary or clamav_binary()
    if not executable:
        raise FileNotFoundError("ClamAV is not installed. Install the clamav package first.")
    path = Path(target).expanduser().resolve(strict=True)
    if not path.is_dir():
        raise ValueError("Choose an existing folder to scan.")
    protected_roots = {Path("/proc"), Path("/sys"), Path("/dev"), Path("/run")}
    if path == Path("/") or any(path == root or root in path.parents for root in protected_roots):
        raise ValueError("Scanning /, /proc, /sys, /dev, /run or their subfolders is blocked. Choose a user folder.")
    return [
        executable,
        "--recursive",
        "--verbose",
        "--stdout",
        "--no-summary",
        str(path),
    ]


def run_scan(
    target: Path | str,
    on_output: Callable[[str], None] | None = None,
    binary: str | None = None,
) -> dict:
    command = scan_command(target, binary)
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    scanned = 0
    infected = 0
    errors = 0
    tail: list[str] = []
    assert process.stdout is not None
    for raw_line in process.stdout:
        line = raw_line.rstrip()
        if not line:
            continue
        tail.append(line)
        if len(tail) > 500:
            tail.pop(0)
        upper = line.upper()
        if upper.endswith(": OK") or upper.endswith(": FOUND") or "ERROR" in upper or "ACCESS DENIED" in upper:
            scanned += 1
        if upper.endswith(": FOUND"):
            infected += 1
        if "ERROR" in upper or "ACCESS DENIED" in upper:
            errors += 1
        if on_output:
            on_output(line)
    return_code = process.wait()
    if return_code == 0 and infected == 0 and errors == 0:
        status = "clean"
    elif return_code == 1 or infected:
        status = "infected"
    else:
        status = "error"
    return {
        "status": status,
        "returncode": return_code,
        "scanned": scanned,
        "infected": infected,
        "errors": errors,
        "output": tail,
        "command": command,
    }
