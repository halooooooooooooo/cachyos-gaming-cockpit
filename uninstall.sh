#!/usr/bin/env bash
set -euo pipefail
rm -f "$HOME/.local/bin/cachyos-gaming-cockpit"
rm -f "$HOME/.local/share/applications/cachyos-gaming-cockpit.desktop"
rm -f "$HOME/.local/share/icons/hicolor/scalable/apps/cachyos-gaming-cockpit.svg"
rm -rf "$HOME/.local/share/cachyos-gaming-cockpit"
echo "CachyOS Gaming Cockpit application files removed."
echo "Your profiles in ~/.config/cachyos-gaming-cockpit/ were preserved."
