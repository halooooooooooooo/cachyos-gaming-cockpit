"""Discovery and loading for opt-in user-installed Cockpit plugins."""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
from pathlib import Path
from types import ModuleType
from typing import Any

from plugin_api import PLUGIN_API_VERSION


def plugin_directory() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")).expanduser()
    return base / "cachyos-gaming-cockpit" / "plugins"


def _load_module(path: Path) -> ModuleType:
    digest = hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:12]
    name = f"cgc_user_plugin_{digest}"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load plugin module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_plugins(main_window: Any) -> tuple[list[Any], list[str]]:
    """Load *.py plugins from the user's data directory; failures stay isolated."""
    directory = plugin_directory()
    plugins: list[Any] = []
    errors: list[str] = []
    seen: set[str] = set()
    if not directory.is_dir():
        return plugins, errors
    try:
        paths = sorted(p for p in directory.glob("*.py") if p.is_file() and not p.name.startswith("_"))
    except OSError as exc:
        return plugins, [str(exc)]
    for path in paths:
        try:
            module = _load_module(path)
            factory = getattr(module, "create_plugin", None)
            if not callable(factory):
                raise TypeError("Plugin must define create_plugin(main_window).")
            plugin = factory(main_window)
            version = getattr(plugin, "api_version", getattr(module, "PLUGIN_API_VERSION", None))
            if version != PLUGIN_API_VERSION:
                raise ValueError(f"Plugin API {version!r} is not supported; expected {PLUGIN_API_VERSION}.")
            plugin_id = str(getattr(plugin, "plugin_id", "")).strip().lower()
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", plugin_id):
                raise ValueError("Plugin plugin_id must use 1-40 lowercase letters, digits, underscores or hyphens.")
            if plugin_id in seen:
                raise ValueError(f"Duplicate plugin id: {plugin_id}")
            if not str(getattr(plugin, "name", "")).strip():
                raise ValueError("Plugin name is required.")
            if not callable(getattr(plugin, "create_page", None)):
                raise TypeError("Plugin must implement create_page(parent).")
            plugin.icon = str(getattr(plugin, "icon", "🧩"))[:8]
            plugin.plugin_id = plugin_id
            seen.add(plugin_id)
            plugins.append(plugin)
        except Exception as exc:
            errors.append(f"{path.name}: {exc}")
    return plugins, errors
