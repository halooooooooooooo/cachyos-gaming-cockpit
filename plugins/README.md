# Gaming Cockpit plugins

The Cockpit loads optional Python modules from:

    ~/.local/share/cachyos-gaming-cockpit/plugins/

A plugin is one .py file with a create_plugin(main_window) factory. The public
contract is in the installed plugin_api.py module and currently has
PLUGIN_API_VERSION = 1.

Example:

    from PySide6.QtWidgets import QLabel
    from plugin_api import CockpitPlugin

    class HelloPlugin(CockpitPlugin):
        plugin_id = "hello"
        name = "Hello"
        icon = "🧩"

        def create_page(self, parent):
            return QLabel("Hello from an optional Cockpit module")

    def create_plugin(main_window):
        return HelloPlugin(main_window)

Copy the example file into the plugin directory, then restart the Cockpit.
Plugins appear as additional pages in the sidebar. The core application does not
need to be rebuilt when a plugin is added or removed.

Security: a plugin is executable Python code and runs as your desktop user. It
can read or modify files available to that user. Review source code and only install
plugins from sources you trust. Plugin load errors are isolated from the core app.
