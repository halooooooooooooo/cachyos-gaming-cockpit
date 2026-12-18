"""Steam artwork cache used by the local game-library tiles."""
from __future__ import annotations

import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MAX_ARTWORK_BYTES = 16 * 1024 * 1024


def cache_dir() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")).expanduser()
    return base / "cachyos-gaming-cockpit" / "artwork"


def cached_artwork_path(appid: str) -> Path | None:
    if not str(appid).isdigit():
        return None
    path = cache_dir() / f"{appid}.jpg"
    try:
        return path if path.is_file() and path.stat().st_size > 0 else None
    except OSError:
        return None


def fetch_artwork(appid: str, timeout: float = 4.5) -> str | None:
    """Fetch a Steam library cover once and cache it. No store APIs or account data are used."""
    appid = str(appid)
    if not appid.isdigit():
        return None
    directory = cache_dir()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{appid}.jpg"
    if target.is_file() and target.stat().st_size > 0:
        return str(target)
    urls = (
        f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/library_600x900.jpg",
        f"https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_600x900.jpg",
        f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/header.jpg",
        f"https://cdn.akamai.steamstatic.com/steam/apps/{appid}/header.jpg",
    )
    for url in urls:
        request = Request(url, headers={"User-Agent": "CachyOS-Gaming-Cockpit/0.4"})
        try:
            with urlopen(request, timeout=timeout) as response:
                content_type = response.headers.get("Content-Type", "")
                if not content_type.lower().startswith("image/"):
                    continue
                payload = response.read(MAX_ARTWORK_BYTES + 1)
            if len(payload) > MAX_ARTWORK_BYTES:
                continue
            is_jpeg = payload.startswith(b"\xff\xd8\xff")
            is_png = payload.startswith(b"\x89PNG\r\n\x1a\n")
            is_webp = payload.startswith(b"RIFF") and payload[8:12] == b"WEBP"
            if not (is_jpeg or is_png or is_webp):
                continue
            temporary = target.with_suffix(".jpg.tmp")
            temporary.write_bytes(payload)
            temporary.replace(target)
            return str(target)
        except (HTTPError, URLError, TimeoutError, OSError):
            continue
    return None
