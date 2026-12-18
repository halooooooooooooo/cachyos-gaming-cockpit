#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/cachyos-gaming-cockpit"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"

if ! /usr/bin/python -c 'import PySide6' >/dev/null 2>&1; then
  echo "PySide6 is missing. Install it with:"
  echo "  sudo pacman -S --needed python pyside6"
  exit 1
fi

mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR" "$ICON_DIR"
install -m 0644 \
  "$SCRIPT_DIR/main.py" \
  "$SCRIPT_DIR/steam.py" \
  "$SCRIPT_DIR/profiles.py" \
  "$SCRIPT_DIR/vdf.py" \
  "$SCRIPT_DIR/system_tools.py" \
  "$SCRIPT_DIR/tool_catalog.py" \
  "$SCRIPT_DIR/health_checks.py" \
  "$SCRIPT_DIR/artwork.py" \
  "$SCRIPT_DIR/performance.py" \
  "$SCRIPT_DIR/plugin_api.py" \
  "$SCRIPT_DIR/plugin_manager.py" \
  "$SCRIPT_DIR/game_sessions.py" \
  "$SCRIPT_DIR/hardware_profiles.py" \
  "$SCRIPT_DIR/driver_updates.py" \
  "$SCRIPT_DIR/security_scanner.py" \
  "$SCRIPT_DIR/LICENSE" \
  "$APP_DIR/"

if [[ -f "$SCRIPT_DIR/cockpit.svg" ]]; then
  install -m 0644 "$SCRIPT_DIR/cockpit.svg" "$ICON_DIR/cachyos-gaming-cockpit.svg"
fi

cat > "$BIN_DIR/cachyos-gaming-cockpit" <<EOF
#!/usr/bin/env bash
exec /usr/bin/python "$APP_DIR/main.py" "\$@"
EOF
chmod 0755 "$BIN_DIR/cachyos-gaming-cockpit"

cat > "$DESKTOP_DIR/cachyos-gaming-cockpit.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=CachyOS Gaming Cockpit
Comment=Gaming library, tools, per-game profiles and live hardware telemetry
Exec=$BIN_DIR/cachyos-gaming-cockpit
Icon=cachyos-gaming-cockpit
Terminal=false
Categories=Game;Utility;
StartupNotify=true
EOF
chmod 0644 "$DESKTOP_DIR/cachyos-gaming-cockpit.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
fi

echo
echo "CachyOS Gaming Cockpit v0.6.0 installed."
echo "Launch it from KDE or run: $BIN_DIR/cachyos-gaming-cockpit"
echo "Existing profiles in ~/.config/cachyos-gaming-cockpit/ were not modified."
