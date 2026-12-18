"""Local Steam game-process discovery and persistent play-session history."""
from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable


def _data_root(data_dir: Path | str | None = None) -> Path:
    if data_dir is not None:
        return Path(data_dir).expanduser()
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")).expanduser()
    return base / "cachyos-gaming-cockpit"


def database_path(data_dir: Path | str | None = None) -> Path:
    return _data_root(data_dir) / "game-sessions.sqlite3"


def _connect(data_dir: Path | str | None = None) -> sqlite3.Connection:
    path = database_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS play_sessions (
            id INTEGER PRIMARY KEY,
            appid TEXT NOT NULL,
            game_name TEXT NOT NULL,
            started_at REAL NOT NULL,
            last_seen REAL NOT NULL,
            ended_at REAL,
            duration_seconds REAL NOT NULL DEFAULT 0,
            process_ids TEXT NOT NULL DEFAULT '[]',
            capture_status TEXT NOT NULL DEFAULT 'Waiting for session end',
            capture_file TEXT,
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
            samples INTEGER,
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
    known = {row[1] for row in db.execute("PRAGMA table_info(play_sessions)").fetchall()}
    for column in (
        "samples", "min_fps", "max_fps", "zero_point_one_percent_low", "min_frametime_ms",
        "max_frametime_ms", "avg_cpu_temp", "max_cpu_temp", "avg_gpu_power_w",
        "max_gpu_power_w", "avg_cpu_clock_mhz", "max_cpu_clock_mhz",
        "avg_gpu_clock_mhz", "max_gpu_clock_mhz", "avg_gpu_mem_clock_mhz",
        "max_gpu_mem_clock_mhz",
    ):
        if column not in known:
            db.execute(f"ALTER TABLE play_sessions ADD COLUMN {column} REAL")
    db.execute("CREATE INDEX IF NOT EXISTS idx_play_sessions_started ON play_sessions(started_at DESC)")
    return db


def _read_process(proc: Path) -> tuple[str, str, str]:
    """Return comm, environ and commandline for a procfs entry, tolerating races."""
    try:
        comm = (proc / "comm").read_text(encoding="utf-8", errors="replace").strip().lower()
    except OSError:
        comm = ""
    try:
        environ = (proc / "environ").read_bytes().replace(b"\0", b"\n").decode("utf-8", "replace")
    except OSError:
        environ = ""
    try:
        cmdline = (proc / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        cmdline = ""
    return comm, environ, cmdline


def detect_running_game(games: Iterable[Any], proc_root: Path | str = "/proc") -> dict[str, Any] | None:
    """Match a running process to an installed Steam game, without matching Steam itself.

    Preferred match is Steam's game-specific environment AppID. A secondary match
    checks the installed game's folder and Proton compatdata path.
    """
    by_appid = {str(game.appid): game for game in games if str(game.appid).isdigit()}
    if not by_appid:
        return None
    root = Path(proc_root)
    try:
        processes = list(root.iterdir())
    except OSError:
        return None

    ignored = {
        "steam", "steamwebhelper", "steam-runtime", "steamservice",
        "pressure-vessel", "pressure-vessel-wrap", "wineserver", "wineserver64",
        "wineboot", "steamcompmgr",
    }
    hits: dict[str, dict[str, Any]] = {}
    for proc in processes:
        if not proc.name.isdigit():
            continue
        comm, environ, cmdline = _read_process(proc)
        env = {}
        for item in environ.splitlines():
            if "=" in item:
                key, value = item.split("=", 1)
                env[key] = value
        appid = next(
            (env.get(key, "") for key in ("SteamAppId", "SteamGameId", "STEAM_COMPAT_APP_ID")
             if env.get(key, "").isdigit() and env.get(key) != "0"),
            "",
        )
        game = by_appid.get(appid) if appid else None
        detected_by = "Steam AppID environment" if game else ""

        if comm in ignored and not game:
            continue

        if game is None:
            try:
                exe = os.readlink(proc / "exe")
            except OSError:
                exe = ""
            try:
                cwd = os.readlink(proc / "cwd")
            except OSError:
                cwd = ""
            searchable = " ".join((cmdline, exe, cwd)).replace("\\", "/").casefold()
            for candidate in by_appid.values():
                install_path = str(candidate.path).replace("\\", "/").casefold().rstrip("/")
                compat_path = f"/steamapps/compatdata/{candidate.appid}".casefold()
                if (install_path and install_path in searchable) or compat_path in searchable:
                    game = candidate
                    detected_by = "installed game / Proton process path"
                    break

        if game is not None:
            item = hits.setdefault(game.appid, {
                "game": game, "pids": [], "detected_by": detected_by,
            })
            item["pids"].append(int(proc.name))
            if detected_by == "Steam AppID environment":
                item["detected_by"] = detected_by

    if not hits:
        return None
    # Prefer the strongest AppID signal, then the most active process evidence.
    return sorted(
        hits.values(),
        key=lambda item: (item["detected_by"] == "Steam AppID environment", len(item["pids"])),
        reverse=True,
    )[0]


def start_session(game: Any, process_ids: Iterable[int], data_dir: Path | str | None = None,
                  now: float | None = None) -> tuple[int, set[str]]:
    started = time.time() if now is None else float(now)
    try:
        from performance import game_log_dir
        log_dir = game_log_dir(str(game.appid), data_dir)
        baseline = {str(p.resolve()) for p in log_dir.glob("*.csv")} if log_dir.is_dir() else set()
    except OSError:
        baseline = set()
    with _connect(data_dir) as db:
        cursor = db.execute(
            """
            INSERT INTO play_sessions
            (appid, game_name, started_at, last_seen, duration_seconds, process_ids)
            VALUES (?, ?, ?, ?, 0, ?)
            """,
            (str(game.appid), str(game.name), started, started, json.dumps(sorted(set(process_ids)))),
        )
        return int(cursor.lastrowid), baseline


def update_session(session_id: int, process_ids: Iterable[int], data_dir: Path | str | None = None,
                   now: float | None = None) -> float:
    current = time.time() if now is None else float(now)
    with _connect(data_dir) as db:
        row = db.execute(
            "SELECT started_at FROM play_sessions WHERE id=? AND ended_at IS NULL",
            (int(session_id),),
        ).fetchone()
        if not row:
            return 0.0
        duration = max(0.0, current - float(row["started_at"]))
        db.execute(
            "UPDATE play_sessions SET last_seen=?, duration_seconds=?, process_ids=? WHERE id=?",
            (current, duration, json.dumps(sorted(set(process_ids))), int(session_id)),
        )
        return duration


def finish_session(session_id: int, baseline_logs: set[str], data_dir: Path | str | None = None,
                   now: float | None = None) -> dict[str, Any] | None:
    ended = time.time() if now is None else float(now)
    with _connect(data_dir) as db:
        row = db.execute(
            "SELECT * FROM play_sessions WHERE id=? AND ended_at IS NULL",
            (int(session_id),),
        ).fetchone()
    if not row:
        return None

    summary = None
    capture_file = None
    capture_status = "Session saved · MangoHud capture not found"
    try:
        from performance import game_log_dir, parse_mangohud_csv, ingest_logs
        directory = game_log_dir(str(row["appid"]), data_dir)
        candidates = []
        if directory.is_dir():
            for path in directory.glob("*.csv"):
                try:
                    resolved = str(path.resolve())
                    modified = path.stat().st_mtime
                    if modified >= float(row["started_at"]) - 8 and (
                        resolved not in baseline_logs or modified >= float(row["started_at"])
                    ):
                        candidates.append((modified, path))
                except OSError:
                    continue
        for _modified, path in sorted(candidates, reverse=True):
            parsed = parse_mangohud_csv(path)
            if parsed and parsed.get("avg_fps") is not None:
                summary = parsed
                capture_file = str(path)
                capture_status = "MangoHud metrics captured"
                break
        ingest_logs(str(row["appid"]), str(row["game_name"]), data_dir)
    except (OSError, ValueError, ImportError):
        capture_status = "Session saved · MangoHud import unavailable"

    duration = max(0.0, ended - float(row["started_at"]))
    metrics = summary or {}
    with _connect(data_dir) as db:
        db.execute(
            """
            UPDATE play_sessions SET ended_at=?, last_seen=?, duration_seconds=?,
                capture_status=?, capture_file=?, avg_fps=?, one_percent_low=?,
                avg_frametime_ms=?, p99_frametime_ms=?, avg_gpu_load=?, avg_cpu_load=?, samples=?,
                avg_gpu_temp=?, max_gpu_temp=?, peak_vram_mb=?, avg_ram_mb=?,
                min_fps=?, max_fps=?, zero_point_one_percent_low=?,
                min_frametime_ms=?, max_frametime_ms=?, avg_cpu_temp=?, max_cpu_temp=?,
                avg_gpu_power_w=?, max_gpu_power_w=?, avg_cpu_clock_mhz=?, max_cpu_clock_mhz=?,
                avg_gpu_clock_mhz=?, max_gpu_clock_mhz=?, avg_gpu_mem_clock_mhz=?,
                max_gpu_mem_clock_mhz=?
            WHERE id=?
            """,
            (
                ended, ended, duration, capture_status, capture_file,
                metrics.get("avg_fps"), metrics.get("one_percent_low"),
                metrics.get("avg_frametime_ms"), metrics.get("p99_frametime_ms"),
                metrics.get("avg_gpu_load"), metrics.get("avg_cpu_load"), metrics.get("samples"),
                metrics.get("avg_gpu_temp"), metrics.get("max_gpu_temp"),
                metrics.get("peak_vram_mb"), metrics.get("avg_ram_mb"),
                metrics.get("min_fps"), metrics.get("max_fps"),
                metrics.get("zero_point_one_percent_low"), metrics.get("min_frametime_ms"),
                metrics.get("max_frametime_ms"), metrics.get("avg_cpu_temp"),
                metrics.get("max_cpu_temp"), metrics.get("avg_gpu_power_w"),
                metrics.get("max_gpu_power_w"), metrics.get("avg_cpu_clock_mhz"),
                metrics.get("max_cpu_clock_mhz"), metrics.get("avg_gpu_clock_mhz"),
                metrics.get("max_gpu_clock_mhz"), metrics.get("avg_gpu_mem_clock_mhz"),
                metrics.get("max_gpu_mem_clock_mhz"), int(session_id),
            ),
        )
    with _connect(data_dir) as db:
        saved = db.execute("SELECT * FROM play_sessions WHERE id=?", (int(session_id),)).fetchone()
    return dict(saved) if saved else None


def recover_orphaned_sessions(data_dir: Path | str | None = None) -> int:
    """Close sessions left active by an app exit, using the last five-second heartbeat."""
    with _connect(data_dir) as db:
        rows = db.execute("SELECT id, last_seen, started_at FROM play_sessions WHERE ended_at IS NULL").fetchall()
        for row in rows:
            end = float(row["last_seen"])
            duration = max(0.0, end - float(row["started_at"]))
            db.execute(
                """
                UPDATE play_sessions SET ended_at=?, duration_seconds=?,
                    capture_status='Interrupted · duration ends at last app heartbeat'
                WHERE id=?
                """,
                (end, duration, int(row["id"])),
            )
    return len(rows)


def list_sessions(limit: int = 100, data_dir: Path | str | None = None) -> list[dict[str, Any]]:
    try:
        with _connect(data_dir) as db:
            rows = db.execute(
                "SELECT * FROM play_sessions ORDER BY started_at DESC LIMIT ?",
                (max(1, min(500, int(limit))),),
            ).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error:
        return []


def latest_session(data_dir: Path | str | None = None) -> dict[str, Any] | None:
    rows = list_sessions(1, data_dir)
    return rows[0] if rows else None
