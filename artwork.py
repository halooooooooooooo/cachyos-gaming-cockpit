"""Resolve per-game artwork from local Steam / desktop / executable icons only."""
from __future__ import annotations

import os
import shutil
import struct
from pathlib import Path
from typing import Iterable


SUPPORTED_IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".ico", ".svg", ".xpm", ".gif")
MAX_EXE_BYTES = 160 * 1024 * 1024


def cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")).expanduser()
    return base / "cachyos-gaming-cockpit" / "game-icons"


def cached_artwork_path(appid: str) -> Path | None:
    if not str(appid).isdigit():
        return None
    for suffix in SUPPORTED_IMAGES:
        candidate = cache_dir() / f"{appid}{suffix}"
        try:
            if candidate.is_file() and candidate.stat().st_size:
                return candidate
        except OSError:
            continue
    return None


def _normalise(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


def _icon_dirs() -> list[Path]:
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")).expanduser()
    roots = [
        data_home / "icons",
        data_home / "pixmaps",
        Path("/usr/local/share/icons"),
        Path("/usr/local/share/pixmaps"),
        Path("/usr/share/icons"),
        Path("/usr/share/pixmaps"),
    ]
    roots.extend((Path("/usr/share/icons/hicolor") / size / "apps") for size in (
        "scalable", "512x512", "256x256", "128x128", "64x64", "48x48", "32x32", "24x24", "16x16"
    ))
    roots.extend((data_home / "icons/hicolor" / size / "apps") for size in (
        "scalable", "512x512", "256x256", "128x128", "64x64", "48x48", "32x32", "24x24", "16x16"
    ))
    return roots


def _resolve_icon_value(value: str, icon_dirs: Iterable[Path] | None = None) -> Path | None:
    raw = (value or "").strip()
    if not raw:
        return None
    if raw.startswith("file://"):
        local = Path(raw[7:]).expanduser()
        return local if local.is_file() else None
    candidate = Path(raw).expanduser()
    if candidate.is_absolute() and candidate.is_file() and candidate.suffix.lower() in SUPPORTED_IMAGES:
        return candidate
    key = candidate.name
    stems = [key] if Path(key).suffix else [key + suffix for suffix in SUPPORTED_IMAGES]
    for directory in icon_dirs or _icon_dirs():
        for name in stems:
            path = directory / name
            if path.is_file():
                return path
    return None


def desktop_icon(
    appid: str,
    game_name: str = "",
    desktop_dirs: Iterable[Path] | None = None,
    icon_dirs: Iterable[Path] | None = None,
) -> Path | None:
    """Find a .desktop icon associated with a Steam AppID or exact game name."""
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")).expanduser()
    roots = list(desktop_dirs) if desktop_dirs is not None else [
        data_home / "applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
    ]
    expected_name = _normalise(game_name)
    candidates: list[tuple[int, Path]] = []
    for root in roots:
        try:
            entries = list(root.glob("*.desktop"))
        except OSError:
            continue
        for desktop in entries:
            try:
                text = desktop.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            values = {}
            for line in text.splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    key, value = line.split("=", 1)
                    values.setdefault(key.strip(), value.strip())
            name = values.get("Name", "")
            exec_value = values.get("Exec", "")
            icon_value = values.get("Icon", "")
            if not icon_value:
                continue
            app_match = (
                f"steam://rungameid/{appid}" in exec_value
                or f"steam_app_{appid}" in desktop.name.lower()
                or f"steam_icon_{appid}" == icon_value.lower()
            )
            exact_name = bool(expected_name and _normalise(name) == expected_name)
            if not app_match and not exact_name:
                continue
            icon = _resolve_icon_value(icon_value, icon_dirs)
            if icon:
                candidates.append((2 if app_match else 1, icon))
    return max(candidates, key=lambda item: item[0])[1] if candidates else None


def steam_cached_icon(appid: str, steam_roots: Iterable[Path] | None = None) -> Path | None:
    if not str(appid).isdigit():
        return None
    if steam_roots is None:
        try:
            import steam
            steam_roots = steam.steam_roots()
        except Exception:
            steam_roots = ()
    names = (
        f"{appid}_icon.jpg", f"{appid}_icon.png", f"{appid}_icon.webp", f"{appid}_icon.gif",
        f"{appid}_logo.png", f"{appid}_logo.jpg",
    )
    for root in steam_roots:
        base = Path(root) / "appcache/librarycache"
        for name in names:
            candidate = base / name
            try:
                if candidate.is_file() and candidate.stat().st_size:
                    return candidate
            except OSError:
                continue
    return None


def _rva_offset(rva: int, sections: list[tuple[int, int, int, int]]) -> int | None:
    for virtual_address, virtual_size, raw_offset, raw_size in sections:
        span = max(virtual_size, raw_size)
        if virtual_address <= rva < virtual_address + span:
            offset = raw_offset + (rva - virtual_address)
            return offset if offset >= raw_offset else None
    return None


def _resource_entries(data: bytes, base: int, relative: int) -> list[tuple[int | None, bool, int]]:
    directory = base + relative
    if directory < 0 or directory + 16 > len(data):
        return []
    named_count, id_count = struct.unpack_from("<HH", data, directory + 12)
    total = min(named_count + id_count, 4096)
    entries = []
    for index in range(total):
        entry_offset = directory + 16 + index * 8
        if entry_offset + 8 > len(data):
            break
        raw_name, raw_target = struct.unpack_from("<II", data, entry_offset)
        resource_id = (raw_name & 0xFFFF) if not (raw_name & 0x80000000) else None
        is_directory = bool(raw_target & 0x80000000)
        target = raw_target & 0x7FFFFFFF
        entries.append((resource_id, is_directory, target))
    return entries


def _resource_payload(data: bytes, base: int, type_id: int, rva_offset) -> bytes | None:
    type_entry = next((entry for entry in _resource_entries(data, base, 0)
                       if entry[0] == type_id and entry[1]), None)
    if not type_entry:
        return None
    for _name_id, is_directory, name_target in _resource_entries(data, base, type_entry[2]):
        if not is_directory:
            continue
        for _lang_id, lang_is_dir, lang_target in _resource_entries(data, base, name_target):
            if lang_is_dir:
                continue
            entry_offset = base + lang_target
            if entry_offset + 16 > len(data):
                continue
            payload_rva, payload_size, _codepage, _reserved = struct.unpack_from("<IIII", data, entry_offset)
            payload_offset = rva_offset(payload_rva)
            if payload_offset is not None and payload_size and payload_offset + payload_size <= len(data):
                return data[payload_offset:payload_offset + payload_size]
    return None


def extract_exe_icon(executable: Path | str, output: Path) -> Path | None:
    """Extract the first usable RT_GROUP_ICON from a Windows PE executable."""
    source = Path(executable)
    try:
        if source.stat().st_size > MAX_EXE_BYTES:
            return None
        data = source.read_bytes()
    except OSError:
        return None
    if len(data) < 256 or data[:2] != b"MZ":
        return None
    try:
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_offset:pe_offset + 4] != b"PE\0\0":
            return None
        section_count = struct.unpack_from("<H", data, pe_offset + 6)[0]
        optional_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
        optional = pe_offset + 24
        magic = struct.unpack_from("<H", data, optional)[0]
        data_dir = optional + (96 if magic == 0x10B else 112 if magic == 0x20B else 0)
        if not data_dir:
            return None
        resource_rva, resource_size = struct.unpack_from("<II", data, data_dir + 2 * 8)
        if not resource_rva or not resource_size:
            return None
        section_table = optional + optional_size
        sections = []
        for index in range(section_count):
            offset = section_table + index * 40
            if offset + 40 > len(data):
                return None
            virtual_size, virtual_address, raw_size, raw_offset = struct.unpack_from("<IIII", data, offset + 8)
            sections.append((virtual_address, virtual_size, raw_offset, raw_size))
        root = _rva_offset(resource_rva, sections)
        if root is None:
            return None

        def resource_offset(rva: int):
            return _rva_offset(rva, sections)

        group = _resource_payload(data, root, 14, resource_offset)
        if not group or len(group) < 6:
            return None
        reserved, icon_type, count = struct.unpack_from("<HHH", group, 0)
        if reserved != 0 or icon_type != 1 or count < 1 or count > 256:
            return None
        images = []
        entries = []
        for index in range(count):
            offset = 6 + index * 14
            if offset + 14 > len(group):
                break
            width, height, colors, zero, planes, bit_count, size, resource_id = struct.unpack_from("<BBBBHHIH", group, offset)
            icon_payload = _resource_payload(data, root, 3, resource_offset)
            # Resolve the matching RT_ICON resource by id.
            type_entry = next((entry for entry in _resource_entries(data, root, 0)
                               if entry[0] == 3 and entry[1]), None)
            icon_bytes = None
            if type_entry:
                for icon_id, is_dir, name_target in _resource_entries(data, root, type_entry[2]):
                    if icon_id != resource_id or not is_dir:
                        continue
                    for _lang, lang_is_dir, lang_target in _resource_entries(data, root, name_target):
                        if lang_is_dir:
                            continue
                        entry_offset = root + lang_target
                        if entry_offset + 16 > len(data):
                            continue
                        payload_rva, payload_size, _codepage, _reserved = struct.unpack_from("<IIII", data, entry_offset)
                        payload_offset = resource_offset(payload_rva)
                        if payload_offset is not None and payload_size and payload_offset + payload_size <= len(data):
                            icon_bytes = data[payload_offset:payload_offset + payload_size]
                            break
                    if icon_bytes:
                        break
            if not icon_bytes:
                continue
            entries.append((width, height, colors, zero, planes, bit_count, len(icon_bytes)))
            images.append(icon_bytes)
        if not images:
            return None
        directory = bytearray(struct.pack("<HHH", 0, 1, len(images)))
        image_offset = 6 + 16 * len(images)
        for entry, payload in zip(entries, images):
            width, height, colors, zero, planes, bit_count, size = entry
            directory.extend(struct.pack("<BBBBHHII", width, height, colors, zero, planes, bit_count, size, image_offset))
            image_offset += size
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix(output.suffix + ".tmp")
        temporary.write_bytes(bytes(directory) + b"".join(images))
        temporary.replace(output)
        return output
    except (IndexError, OSError, struct.error, ValueError):
        return None


def _main_executables(game_path: Path, game_name: str) -> list[Path]:
    excluded = {
        "redist", "redistributables", "support", "crashreporter", "crashreport",
        "uninstall", "unins", "setup", "installer", "vcredist", "directx",
        "easyanticheat", "battleye", "eac", "cef",
    }
    candidates: list[tuple[int, int, Path]] = []
    name = _normalise(game_name)
    try:
        for root, dirs, files in os.walk(game_path):
            relative = Path(root).relative_to(game_path)
            if len(relative.parts) >= 3:
                dirs[:] = []
            else:
                dirs[:] = [part for part in dirs if part.lower() not in excluded]
            for filename in files:
                if not filename.lower().endswith(".exe"):
                    continue
                path = Path(root) / filename
                stem = _normalise(path.stem)
                if any(word in stem for word in ("uninstall", "setup", "crash", "redist", "vcredist")):
                    continue
                try:
                    size = path.stat().st_size
                except OSError:
                    continue
                if size < 64 * 1024 or size > MAX_EXE_BYTES:
                    continue
                exact = int(bool(name) and (stem == name or name in stem or stem in name))
                depth = len(relative.parts)
                candidates.append((exact, size, path))
                if len(candidates) >= 24:
                    break
            if len(candidates) >= 24:
                break
    except OSError:
        return []
    return [item[2] for item in sorted(candidates, key=lambda item: (item[0], item[1]), reverse=True)]


def resolve_game_icon(appid: str, game_name: str = "", game_path: Path | str | None = None) -> Path | None:
    """Try desktop entries, Steam's installed icon cache, then embedded EXE icons."""
    cached = cached_artwork_path(appid)
    if cached:
        return cached
    desktop = desktop_icon(appid, game_name)
    steam_icon = steam_cached_icon(appid)
    source = desktop or steam_icon
    if source:
        try:
            cache_dir().mkdir(parents=True, exist_ok=True)
            target = cache_dir() / f"{appid}{source.suffix.lower()}"
            if source.resolve() != target.resolve():
                shutil.copy2(source, target)
            return target
        except OSError:
            return source
    if game_path:
        for executable in _main_executables(Path(game_path), game_name)[:8]:
            target = cache_dir() / f"{appid}.ico"
            extracted = extract_exe_icon(executable, target)
            if extracted:
                return extracted
    return None


def fetch_artwork(appid: str, game=None, timeout: float = 4.5) -> str | None:
    """Resolve a local desktop, Steam-cache or embedded executable icon. Never fetch artwork online."""
    path = resolve_game_icon(
        str(appid),
        getattr(game, "name", ""),
        getattr(game, "path", None),
    )
    return str(path) if path else None
