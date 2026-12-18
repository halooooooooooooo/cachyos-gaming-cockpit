"""Steam library discovery and carefully backed-up localconfig.vdf editing."""
from __future__ import annotations
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import vdf

HOME = Path.home()


def steam_roots() -> list[Path]:
    candidates = [
        HOME / ".local/share/Steam",
        HOME / ".steam/steam",
        HOME / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
    ]
    roots: list[Path] = []
    seen: set[str] = set()
    for p in candidates:
        try:
            if p.exists():
                real = p.resolve()
                key = str(real)
                if key not in seen:
                    seen.add(key)
                    roots.append(real)
        except OSError:
            continue
    return roots


def _parse_vdf(path: Path) -> dict[str, Any]:
    return vdf.loads(path.read_text(encoding="utf-8", errors="replace"))


def _iter_library_paths(root: Path) -> list[Path]:
    paths = [root / "steamapps"]
    config = root / "steamapps/libraryfolders.vdf"
    if config.exists():
        try:
            data = _parse_vdf(config)
            library = vdf.get_path(data, "libraryfolders", default={})
            if isinstance(library, dict):
                for key, value in library.items():
                    if key == "contentstatsid":
                        continue
                    if isinstance(value, dict):
                        raw = vdf.get_path(value, "path")
                    else:
                        raw = value
                    if raw:
                        p = Path(str(raw).replace("\\\\", "/").replace("\\", "/")) / "steamapps"
                        paths.append(p)
        except Exception:
            pass
    out: list[Path] = []
    seen: set[str] = set()
    for p in paths:
        try:
            rp = p.resolve()
            if rp.is_dir() and str(rp) not in seen:
                seen.add(str(rp))
                out.append(rp)
        except OSError:
            pass
    return out


@dataclass
class SteamGame:
    appid: str
    name: str
    install_dir: Path
    steamapps: Path
    manifest: Path
    size_on_disk: int = 0

    @property
    def path(self) -> Path:
        return self.steamapps / "common" / self.install_dir


def discover_games() -> tuple[list[SteamGame], list[str]]:
    games: dict[str, SteamGame] = {}
    errors: list[str] = []
    for root in steam_roots():
        for steamapps in _iter_library_paths(root):
            try:
                manifests = list(steamapps.glob("appmanifest_*.acf"))
            except OSError as exc:
                errors.append(str(exc))
                continue
            for manifest in manifests:
                try:
                    data = _parse_vdf(manifest)
                    state = vdf.get_path(data, "AppState", default={})
                    appid = str(vdf.get_path(state, "appid", default=manifest.stem.split("_")[-1]))
                    name = str(vdf.get_path(state, "name", default=f"Steam App {appid}"))
                    installdir = str(vdf.get_path(state, "installdir", default=name))
                    if not appid.isdigit():
                        continue
                    try:
                        size = int(vdf.get_path(state, "SizeOnDisk", default=0))
                    except (TypeError, ValueError):
                        size = 0
                    game = SteamGame(appid, name, Path(installdir), steamapps, manifest, size)
                    existing = games.get(appid)
                    if existing is None or game.path.exists():
                        games[appid] = game
                except Exception as exc:
                    errors.append(f"{manifest.name}: {exc}")
    return sorted(games.values(), key=lambda g: g.name.lower()), errors


def detect_steam_running() -> bool:
    try:
        result = subprocess.run(["pgrep", "-x", "steam"], capture_output=True, text=True, timeout=2)
        if result.returncode == 0:
            return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    # Steam may run under a different process name (steamwebhelper is not enough).
    try:
        for proc in Path("/proc").iterdir():
            if not proc.name.isdigit():
                continue
            try:
                comm = (proc / "comm").read_text().strip().lower()
                if comm in {"steam", "steam-runtime"}:
                    return True
            except OSError:
                continue
    except OSError:
        pass
    return False


def _login_userid(root: Path) -> str | None:
    users_file = root / "config/loginusers.vdf"
    if users_file.exists():
        try:
            data = _parse_vdf(users_file)
            users = vdf.get_path(data, "users", default={})
            if isinstance(users, dict):
                ranked = []
                for steamid, info in users.items():
                    if isinstance(info, dict):
                        recent = str(vdf.get_path(info, "MostRecent", default="0")) == "1"
                        timestamp = int(vdf.get_path(info, "Timestamp", default=0) or 0)
                        ranked.append((recent, timestamp, steamid))
                if ranked:
                    ranked.sort(reverse=True)
                    return str(ranked[0][2])
        except Exception:
            pass
    userdata = root / "userdata"
    if userdata.exists():
        dirs = [p for p in userdata.iterdir() if p.is_dir() and p.name.isdigit() and (p / "config/localconfig.vdf").exists()]
        if dirs:
            dirs.sort(key=lambda p: (p / "config/localconfig.vdf").stat().st_mtime, reverse=True)
            return dirs[0].name
    return None


def localconfig_path_for_game(game: SteamGame) -> Path | None:
    roots = []
    for root in steam_roots():
        try:
            if (root / "steamapps").resolve() == game.steamapps.resolve() or game.steamapps.resolve().is_relative_to(root.resolve()):
                roots.append(root)
        except (OSError, ValueError):
            continue
    for root in roots:
        userid = _login_userid(root)
        if userid:
            path = root / f"userdata/{userid}/config/localconfig.vdf"
            if path.exists():
                return path
    # If game is in an extra library, its localconfig is still in the primary Steam root.
    for root in steam_roots():
        userid = _login_userid(root)
        if userid:
            path = root / f"userdata/{userid}/config/localconfig.vdf"
            if path.exists():
                return path
    return None


def steam_root_for_localconfig(localconfig: Path) -> Path:
    # .../userdata/<steamid>/config/localconfig.vdf -> Steam root
    try:
        return localconfig.parents[3]
    except IndexError as exc:
        raise RuntimeError("Unexpected Steam localconfig path") from exc


def read_game_settings(game: SteamGame) -> tuple[str, str | None]:
    path = localconfig_path_for_game(game)
    if not path:
        return "", None
    launch = ""
    proton = None
    try:
        data = _parse_vdf(path)
        app = vdf.get_path(data, "UserLocalConfigStore", "Software", "Valve", "Steam", "apps", game.appid, default={})
        launch = str(vdf.get_path(app, "LaunchOptions", default=""))
    except Exception:
        pass
    try:
        config_path = steam_root_for_localconfig(path) / "config/config.vdf"
        if config_path.exists():
            config = _parse_vdf(config_path)
            mapping = vdf.get_path(config, "InstallConfigStore", "Software", "Valve", "Steam", "CompatToolMapping", game.appid, default={})
            proton = str(vdf.get_path(mapping, "name", default="")) if isinstance(mapping, dict) else ""
    except Exception:
        pass
    return launch, (proton or None)


def installed_compat_tools() -> list[str]:
    names: set[str] = set()
    for root in steam_roots():
        common = root / "steamapps/common"
        compat = root / "compatibilitytools.d"
        for base in (common, compat):
            if base.exists():
                try:
                    for p in base.iterdir():
                        if p.is_dir() and (p.name.lower().startswith("proton") or "proton" in p.name.lower()):
                            names.add(p.name)
                except OSError:
                    pass
    return sorted(names, key=str.lower)


def write_game_settings(game: SteamGame, launch_options: str, proton_tool: str | None = None) -> list[Path]:
    if detect_steam_running():
        raise RuntimeError("Steam is running. Fully exit Steam before applying changes so it cannot overwrite its config.")
    local_path = localconfig_path_for_game(game)
    if not local_path:
        raise RuntimeError("Couldn't locate your active Steam user's localconfig.vdf. Open Steam once, then try again.")
    local_data = _parse_vdf(local_path)
    apps = vdf.ensure_path(local_data, "UserLocalConfigStore", "Software", "Valve", "Steam", "apps")
    app = apps.setdefault(game.appid, {})
    if not isinstance(app, dict):
        app = {}
        apps[game.appid] = app
    app["LaunchOptions"] = launch_options

    backup_paths: list[Path] = []
    config_path = steam_root_for_localconfig(local_path) / "config/config.vdf"
    config_data = None
    if proton_tool is not None:
        if not config_path.exists():
            raise RuntimeError(f"Steam compatibility config not found: {config_path}. Open Steam once and try again.")
        config_data = _parse_vdf(config_path)
        mapping_root = vdf.ensure_path(config_data, "InstallConfigStore", "Software", "Valve", "Steam", "CompatToolMapping")
        if proton_tool == "Steam default":
            mapping_root.pop(game.appid, None)
        else:
            mapping_root[game.appid] = {"name": proton_tool, "config": "", "priority": "250"}

    # Prepare all temporary files before replacing either Steam file.
    timestamp = time.strftime('%Y%m%d-%H%M%S')
    local_backup = local_path.with_name(f"localconfig.vdf.cgc-backup-{timestamp}")
    shutil.copy2(local_path, local_backup)
    backup_paths.append(local_backup)
    local_tmp = local_path.with_suffix(".vdf.cgc-tmp")
    local_tmp.write_text(vdf.dumps(local_data) + "\n", encoding="utf-8")
    os.chmod(local_tmp, local_path.stat().st_mode)

    config_tmp = None
    if config_data is not None:
        config_backup = config_path.with_name(f"config.vdf.cgc-backup-{timestamp}")
        shutil.copy2(config_path, config_backup)
        backup_paths.append(config_backup)
        config_tmp = config_path.with_suffix(".vdf.cgc-tmp")
        config_tmp.write_text(vdf.dumps(config_data) + "\n", encoding="utf-8")
        os.chmod(config_tmp, config_path.stat().st_mode)

    try:
        os.replace(local_tmp, local_path)
        if config_tmp is not None:
            os.replace(config_tmp, config_path)
    except Exception:
        # Keep backups for recovery; don't silently delete partial output.
        raise
    finally:
        for tmp in (local_tmp, config_tmp):
            if tmp is not None and tmp.exists():
                tmp.unlink()
    return backup_paths
