"""Stable public contract for third-party Gaming Cockpit modules."""
from __future__ import annotations

from typing import Any

PLUGIN_API_VERSION = 1


class CockpitPlugin:
    """Base class for local plugins.

    Plugins are ordinary Python code and run with the current user's permissions.
    Only install plugins from sources you trust.
    """

    api_version = PLUGIN_API_VERSION
    plugin_id = "example"
    name = "Example module"
    icon = "🧩"

    def __init__(self, main_window: Any):
        self.main_window = main_window

    def create_page(self, parent: Any):
        """Return a PySide6 QWidget to be added as a Cockpit page."""
        raise NotImplementedError
