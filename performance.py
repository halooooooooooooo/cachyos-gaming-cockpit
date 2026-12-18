"""Local MangoHud session capture, history storage and conservative game analysis."""
from __future__ import annotations

import csv
import math
import os
import re
import shlex
import sqlite3
import statistics
import time
from pathlib import Path
from typing import Any

DEFAULT_LOG_INTERVAL_MS = 100


def data_root(data_dir: Path | str | None = None) -> Path:
    if data_dir is not None:
        return Path(data_dir).expanduser()
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")).expanduser()
    return base / "cachyos-gaming-cockpit"


def game_log_dir(appid: str, data_dir: Path | str | None = None) -> Path:
    return data_root(data_dir) / "mangohud-logs" / str(appid)


def mangohud_config_path(appid: str, data_dir: Path | str | None = None) -> Path:
    return data_root(data_dir) / "mangohud-configs" / f"{appid}.conf"


def write_mangohud_config(appid: str, data_dir: Path | str | None = None) -> Path:
    """Write a per-game config. Logging is opt-in and uploads are explicitly disabled."""
    if not str(appid).isdigit():
        raise ValueError("Steam AppID must contain digits only.")
    output_dir = game_log_dir(appid, data_dir)
    config_path = mangohud_config_path(appid, data_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config = [
        "fps",
        "frametime",
        "frame_timing",
        "gpu_stats",
        "cpu_stats",
        "gpu_temp",
        "cpu_temp",
        "ram",
        "vram",
        "gpu_power",
        f"log_interval={DEFAULT_LOG_INTERVAL_MS}",
        "autostart_log=1",
        f"output_folder={output_dir}",
        "benchmark_percentiles=97,AVG,1,0.1",
        "permit_upload=0",
    ]
    config_path.write_text("\n".join(config) + "\n", encoding="utf-8")
    return config_path


def mangohud_config_assignment(appid: str, data_dir: Path | str | None = None) -> str:
    """Return a shell-safe environment assignment for Steam launch options."""
    path = write_mangohud_config(appid, data_dir)
    return f"MANGOHUD_CONFIGFILE={shlex.quote(str(path))}"


def _normalise_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (value or "").strip().lower()).strip("_")


def _number(row: dict[str, str], aliases: tuple[str, ...]) -> float | None:
    normalised = {_normalise_header(k): v for k, v in row.items() if k is not None}
    for alias in aliases:
        raw = normalised.get(alias)
        if raw is None:
            continue
        raw = str(raw).strip().replace("%", "").replace(",", "")
        if not raw or raw.lower() in {"n/a", "na", "nan", "none", "-"}:
            continue
        try:
            value = float(raw)
        except ValueError:
            continue
        if math.isfinite(value):
            return value
    return None


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(percentile * len(ordered)) - 1))
    return ordered[index]


def parse_mangohud_csv(path: Path | str) -> dict[str, Any] | None:
    """Read MangoHud CSV without depending on a particular version's extra columns."""
    source = Path(path)
    fps: list[float] = []
    frametimes: list[float] = []
    gpu_load: list[float] = []
    cpu_load: list[float] = []
    gpu_temp: list[float] = []
    vram: list[float] = []
    ram: list[float] = []
    gpu_power: list[float] = []
    cpu_temp: list[float] = []
    cpu_clock: list[float] = []
    gpu_clock: list[float] = []
    gpu_mem_clock: list[float] = []
    try:
        with source.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                return None
            for row in reader:
                if not row:
                    continue
                value = _number(row, ("fps", "framerate", "frame_rate"))
                if value is not None and 0 < value < 2000:
                    fps.append(value)
                value = _number(row, ("frametime", "frame_time", "frametime_ms"))
                if value is not None and 0 < value < 10000:
                    frametimes.append(value)
                for aliases, bucket in (
                    (("gpu_load", "gpu_util", "gpu_utilization"), gpu_load),
                    (("cpu_load", "cpu_util", "cpu_utilization"), cpu_load),
                    (("gpu_temp", "gpu_temperature", "temperature_gpu"), gpu_temp),
                    (("vram", "gpu_mem_used", "gpu_memory_used"), vram),
                    (("ram", "system_ram", "ram_used"), ram),
                    (("gpu_power", "gpu_power_w", "power_gpu"), gpu_power),
                    (("cpu_temp", "cpu_temperature", "temperature_cpu"), cpu_temp),
                    (("cpu_mhz", "cpu_clock", "cpu_frequency", "cpu_clock_mhz"), cpu_clock),
                    (("gpu_core_clock", "gpu_clock", "gpu_mhz", "gpu_frequency"), gpu_clock),
                    (("gpu_mem_clock", "gpu_memory_clock", "gpu_mem_mhz"), gpu_mem_clock),
                ):
                    value = _number(row, aliases)
                    if value is not None and value >= 0:
                        bucket.append(value)
    except (OSError, csv.Error, UnicodeError):
        return None
    sample_count = max(len(fps), len(frametimes), len(gpu_load), len(cpu_load), len(gpu_temp), len(cpu_temp), len(gpu_power))
    if sample_count == 0:
        return None
    lowest_count = max(1, math.ceil(len(fps) * 0.01)) if fps else 0
    lowest_fps = sorted(fps)[:lowest_count] if fps else []
    lowest_01_count = max(1, math.ceil(len(fps) * 0.001)) if fps else 0
    lowest_01_fps = sorted(fps)[:lowest_01_count] if fps else []
    try:
        recorded_at = source.stat().st_mtime
    except OSError:
        recorded_at = time.time()
    return {
        "log_path": str(source),
        "recorded_at": recorded_at,
        "samples": sample_count,
        "duration_seconds": sample_count * DEFAULT_LOG_INTERVAL_MS / 1000.0,
        "avg_fps": _mean(fps),
        "min_fps": min(fps) if fps else None,
        "max_fps": max(fps) if fps else None,
        "one_percent_low": _mean(lowest_fps),
        "zero_point_one_percent_low": _mean(lowest_01_fps),
        "avg_frametime_ms": _mean(frametimes),
        "min_frametime_ms": min(frametimes) if frametimes else None,
        "max_frametime_ms": max(frametimes) if frametimes else None,
        "p99_frametime_ms": _percentile(frametimes, 0.99),
        "avg_gpu_load": _mean(gpu_load),
        "avg_cpu_load": _mean(cpu_load),
        "avg_gpu_temp": _mean(gpu_temp),
        "max_gpu_temp": max(gpu_temp) if gpu_temp else None,
        "avg_cpu_temp": _mean(cpu_temp),
        "max_cpu_temp": max(cpu_temp) if cpu_temp else None,
        "avg_gpu_power_w": _mean(gpu_power),
        "max_gpu_power_w": max(gpu_power) if gpu_power else None,
        "avg_cpu_clock_mhz": _mean(cpu_clock),
        "max_cpu_clock_mhz": max(cpu_clock) if cpu_clock else None,
        "avg_gpu_clock_mhz": _mean(gpu_clock),
        "max_gpu_clock_mhz": max(gpu_clock) if gpu_clock else None,
        "avg_gpu_mem_clock_mhz": _mean(gpu_mem_clock),
        "max_gpu_mem_clock_mhz": max(gpu_mem_clock) if gpu_mem_clock else None,
        "peak_vram_mb": max(vram) if vram else None,
        "avg_ram_mb": _mean(ram),
    }



def frametime_series(
    capture_file: Path | str | None,
    max_points: int = 600,
) -> list[float]:
    """Return actual frame-time samples from a MangoHud CSV, evenly downsampled."""
    if not capture_file:
        return []
    source = Path(capture_file).expanduser()
    values: list[float] = []
    try:
        with source.open("r", newline="", encoding="utf-8-sig", errors="replace") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                return []
            for row in reader:
                value = _number(row, ("frametime", "frame_time", "frametime_ms"))
                if value is not None and 0 < value < 10000:
                    values.append(value)
    except (OSError, csv.Error, UnicodeError):
        return []
    limit = max(2, int(max_points))
    if len(values) <= limit:
        return values
    # Keep the first and last sample while distributing remaining points evenly.
    stride = (len(values) - 1) / (limit - 1)
    return [values[round(index * stride)] for index in range(limit)]


def _connect(data_dir: Path | str | None = None) -> sqlite3.Connection:
    root = data_root(data_dir)
    root.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(root / "performance.sqlite3")
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY,
            appid TEXT NOT NULL,
            game_name TEXT NOT NULL,
            log_path TEXT NOT NULL UNIQUE,
            recorded_at REAL NOT NULL,
            samples INTEGER NOT NULL,
            duration_seconds REAL,
            avg_fps REAL,
            one_percent_low REAL,
            avg_frametime_ms REAL,
            p99_frametime_ms REAL,
            avg_gpu_load REAL,
            avg_cpu_load REAL,
            avg_gpu_temp REAL,
            max_gpu_temp REAL,
            peak_vram_mb REAL,
            avg_ram_mb REAL,
            min_fps REAL,
            max_fps REAL,
            zero_point_one_percent_low REAL,
            min_frametime_ms REAL,
            max_frametime_ms REAL,
            avg_cpu_temp REAL,
            max_cpu_temp REAL,
            avg_gpu_power_w REAL,
            max_gpu_power_w REAL,
            avg_cpu_clock_mhz REAL,
            max_cpu_clock_mhz REAL,
            avg_gpu_clock_mhz REAL,
            max_gpu_clock_mhz REAL,
            avg_gpu_mem_clock_mhz REAL,
            max_gpu_mem_clock_mhz REAL
        )
        """
    )
    # Extend databases created by earlier Cockpit versions without discarding history.
    known = {row[1] for row in connection.execute("PRAGMA table_info(sessions)").fetchall()}
    for column in (
        "min_fps", "max_fps", "zero_point_one_percent_low", "min_frametime_ms",
        "max_frametime_ms", "avg_cpu_temp", "max_cpu_temp", "avg_gpu_power_w",
        "max_gpu_power_w", "avg_cpu_clock_mhz", "max_cpu_clock_mhz",
        "avg_gpu_clock_mhz", "max_gpu_clock_mhz", "avg_gpu_mem_clock_mhz",
        "max_gpu_mem_clock_mhz",
    ):
        if column not in known:
            connection.execute(f"ALTER TABLE sessions ADD COLUMN {column} REAL")
    return connection


def ingest_logs(appid: str, game_name: str, data_dir: Path | str | None = None) -> int:
    """Import MangoHud CSVs into the local SQLite history."""
    directory = game_log_dir(appid, data_dir)
    if not directory.is_dir():
        return 0
    imported = 0
    try:
        logs = sorted(directory.glob("*.csv"), key=lambda p: p.stat().st_mtime)
    except OSError:
        return 0
    with _connect(data_dir) as connection:
        for log_file in logs:
            summary = parse_mangohud_csv(log_file)
            if not summary:
                continue
            values = (
                str(appid), game_name, summary["log_path"], summary["recorded_at"],
                summary["samples"], summary["duration_seconds"], summary["avg_fps"],
                summary["one_percent_low"], summary["avg_frametime_ms"],
                summary["p99_frametime_ms"], summary["avg_gpu_load"], summary["avg_cpu_load"],
                summary["avg_gpu_temp"], summary["max_gpu_temp"], summary["peak_vram_mb"],
                summary["avg_ram_mb"], summary.get("min_fps"), summary.get("max_fps"),
                summary.get("zero_point_one_percent_low"), summary.get("min_frametime_ms"),
                summary.get("max_frametime_ms"), summary.get("avg_cpu_temp"),
                summary.get("max_cpu_temp"), summary.get("avg_gpu_power_w"),
                summary.get("max_gpu_power_w"), summary.get("avg_cpu_clock_mhz"),
                summary.get("max_cpu_clock_mhz"), summary.get("avg_gpu_clock_mhz"),
                summary.get("max_gpu_clock_mhz"), summary.get("avg_gpu_mem_clock_mhz"),
                summary.get("max_gpu_mem_clock_mhz"),
            )
            before = connection.total_changes
            connection.execute(
                """
                INSERT OR REPLACE INTO sessions (
                    appid, game_name, log_path, recorded_at, samples, duration_seconds,
                    avg_fps, one_percent_low, avg_frametime_ms, p99_frametime_ms,
                    avg_gpu_load, avg_cpu_load, avg_gpu_temp, max_gpu_temp,
                    peak_vram_mb, avg_ram_mb, min_fps, max_fps, zero_point_one_percent_low,
                    min_frametime_ms, max_frametime_ms, avg_cpu_temp, max_cpu_temp,
                    avg_gpu_power_w, max_gpu_power_w, avg_cpu_clock_mhz, max_cpu_clock_mhz,
                    avg_gpu_clock_mhz, max_gpu_clock_mhz, avg_gpu_mem_clock_mhz,
                    max_gpu_mem_clock_mhz
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
            imported += int(connection.total_changes > before)
    return imported


def list_sessions(appid: str, limit: int = 20, data_dir: Path | str | None = None) -> list[dict[str, Any]]:
    try:
        with _connect(data_dir) as connection:
            rows = connection.execute(
                "SELECT * FROM sessions WHERE appid=? ORDER BY recorded_at DESC LIMIT ?",
                (str(appid), max(1, min(200, int(limit)))),
            ).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error:
        return []


def latest_summary(appid: str, data_dir: Path | str | None = None) -> dict[str, Any] | None:
    sessions = list_sessions(appid, 1, data_dir)
    return sessions[0] if sessions else None


def latest_summaries(data_dir: Path | str | None = None) -> list[dict[str, Any]]:
    try:
        with _connect(data_dir) as connection:
            rows = connection.execute(
                """
                SELECT s.* FROM sessions s
                JOIN (SELECT appid, MAX(recorded_at) AS newest FROM sessions GROUP BY appid) latest
                ON latest.appid=s.appid AND latest.newest=s.recorded_at
                ORDER BY lower(s.game_name)
                """
            ).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error:
        return []


def assess_bottleneck(
    summary: dict[str, Any] | None,
    total_vram_mb: float | None = None,
    ram_used_pct: float | None = None,
) -> dict[str, str]:
    """Offer cautious indicators from MangoHud measurements; never claim a diagnosis."""
    if not summary:
        return {
            "kind": "unmeasured",
            "title": "No benchmark recorded",
            "detail": "Enable per-game MangoHud logging and play a representative session to build a baseline.",
        }
    if int(summary.get("samples") or 0) < 5:
        return {
            "kind": "inconclusive",
            "title": "More samples needed",
            "detail": "This capture is too short for a useful bottleneck estimate. Record a longer representative session.",
        }
    gpu = summary.get("avg_gpu_load")
    cpu = summary.get("avg_cpu_load")
    peak_vram = summary.get("peak_vram_mb")
    if total_vram_mb and peak_vram is not None and peak_vram / total_vram_mb >= 0.90:
        return {
            "kind": "vram",
            "title": "Possible VRAM pressure",
            "detail": "The capture approached the GPU memory limit. Try reducing texture quality or ray tracing first, then compare another run.",
        }
    if ram_used_pct is not None and ram_used_pct >= 92:
        return {
            "kind": "memory",
            "title": "Possible system-memory pressure",
            "detail": "Recorded system memory use was very high. Close large background apps and compare stutter and frametimes.",
        }
    if gpu is not None and gpu >= 90 and (cpu is None or cpu < 85):
        return {
            "kind": "gpu",
            "title": "GPU-limited pattern",
            "detail": "GPU utilization stayed high while reported CPU load was lower. Test lower resolution, ray tracing or GPU-heavy effects one at a time.",
        }
    if cpu is not None and cpu >= 90 and (gpu is None or gpu < 85):
        return {
            "kind": "cpu",
            "title": "CPU-limited pattern",
            "detail": "Reported CPU utilization was high while GPU utilization was lower. Test crowd density, simulation detail and background workloads.",
        }
    return {
        "kind": "balanced",
        "title": "No clear single bottleneck",
        "detail": "This capture does not show a strong CPU, GPU or memory-limit signal. Compare frame pacing and repeat the same scene before changing settings.",
    }
