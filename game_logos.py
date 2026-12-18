"""Offline, editable SVG game wordmarks and per-game logo storage."""
from __future__ import annotations

import html
import os
from pathlib import Path

PALETTES = {
    "Electric blue": ("#59d7ff", "#536dff", "#e9f7ff"),
    "Violet": ("#d4a5ff", "#744cff", "#ffffff"),
    "Emerald": ("#70f0bd", "#138d79", "#eafff8"),
    "Ember": ("#ffba73", "#e65061", "#fff2dc"),
    "Gold": ("#ffe59a", "#b77b25", "#fff9df"),
    "Ice": ("#d6f2ff", "#76b7ee", "#ffffff"),
}
STYLES = ("Neon", "Chrome", "Fantasy", "Minimal", "Retro", "Esports", "Gothic", "Holographic")
EMBLEMS = ("Diamond", "Shield", "Star", "Crown", "Crosshair", "None")


def logo_directory(data_dir: Path | str | None = None) -> Path:
    if data_dir is not None:
        root = Path(data_dir).expanduser()
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")).expanduser() / "cachyos-gaming-cockpit"
    return root / "game-logos"


def logo_path(appid: str, data_dir: Path | str | None = None) -> Path | None:
    if not str(appid).isdigit():
        return None
    path = logo_directory(data_dir) / f"{appid}.svg"
    return path if path.is_file() and path.stat().st_size else None


def _emblem_svg(emblem: str, color: str) -> str:
    if emblem == "None":
        return ""
    if emblem == "Shield":
        return f'<path d="M92 30 L126 42 L122 78 Q108 98 92 106 Q76 98 62 78 L58 42 Z" fill="none" stroke="{color}" stroke-width="7"/>'
    if emblem == "Star":
        return f'<path d="M92 24 L105 60 L144 61 L113 84 L124 122 L92 99 L60 122 L71 84 L40 61 L79 60 Z" fill="none" stroke="{color}" stroke-width="7" stroke-linejoin="round"/>'
    if emblem == "Crown":
        return f'<path d="M44 88 L34 44 L67 67 L92 30 L117 67 L150 44 L140 88 Z M48 101 L136 101" fill="none" stroke="{color}" stroke-width="7" stroke-linejoin="round"/>'
    if emblem == "Crosshair":
        return f'<circle cx="92" cy="68" r="38" fill="none" stroke="{color}" stroke-width="6"/><path d="M92 12 V46 M92 90 V124 M36 68 H70 M114 68 H148" stroke="{color}" stroke-width="6"/>'
    return f'<path d="M92 22 L138 68 L92 114 L46 68 Z" fill="none" stroke="{color}" stroke-width="7"/>'

def generate_svg(game_name: str, style: str = "Neon", palette: str = "Electric blue",
                 emblem: str = "Diamond", subtitle: str = "") -> str:
    title = html.escape((game_name or "UNTITLED GAME").strip().upper()[:34])
    sub = html.escape((subtitle or "GAME SERIES").strip().upper()[:32])
    c1, c2, glow = PALETTES.get(palette, PALETTES["Electric blue"])
    style = style if style in STYLES else "Neon"
    emblem = emblem if emblem in EMBLEMS else "Diamond"
    size = max(30, min(66, int(1120 / max(12, len(title) * 0.72))))
    letter_spacing = {"Minimal": 8, "Retro": 5, "Gothic": 2, "Fantasy": 2}.get(style, 3)
    if style == "Chrome":
        fill = "url(#chrome)"
        filter_xml = ""
        stroke = f'stroke="{c2}" stroke-width="1.2"'
    elif style == "Minimal":
        fill = glow
        filter_xml = ""
        stroke = ""
    elif style == "Gothic":
        fill = "url(#metal)"
        filter_xml = 'filter="url(#glow)"'
        stroke = f'stroke="{c2}" stroke-width="1.5"'
    elif style == "Fantasy":
        fill = "url(#metal)"
        filter_xml = 'filter="url(#glow)"'
        stroke = f'stroke="{c2}" stroke-width="1.2"'
    elif style == "Retro":
        fill = "url(#chrome)"
        filter_xml = ""
        stroke = f'stroke="{c2}" stroke-width="2"'
    elif style == "Esports":
        fill = glow
        filter_xml = ""
        stroke = f'stroke="{c2}" stroke-width="2"'
    elif style == "Holographic":
        fill = "url(#holo)"
        filter_xml = 'filter="url(#glow)"'
        stroke = ""
    else:
        fill = "url(#neon)"
        filter_xml = 'filter="url(#glow)"'
        stroke = f'stroke="{c2}" stroke-width="1"'
    emblem_color = c1
    emblem_markup = _emblem_svg(emblem, emblem_color)
    if emblem_markup:
        emblem_markup = f'<g transform="translate(18 132) scale(.55)">{emblem_markup}</g>'
    subtitle_markup = f'<text x="600" y="302" text-anchor="middle" font-size="22" letter-spacing="9" fill="{c1}" opacity=".88">{sub}</text>' if subtitle else ""
    if style in {"Esports", "Retro"}:
        accent_shape = f'<path d="M90 330 L1110 330" stroke="{c1}" stroke-width="5"/><path d="M130 70 L160 45 L1040 45 L1070 70" stroke="{c2}" stroke-width="3" fill="none"/>'
    elif style == "Minimal":
        accent_shape = f'<path d="M240 326 L960 326" stroke="{c1}" stroke-width="2" opacity=".65"/>'
    else:
        accent_shape = f'<path d="M140 332 L1060 332" stroke="{c1}" stroke-width="2" opacity=".45"/>'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="400" viewBox="0 0 1200 400">
<defs>
 <linearGradient id="neon" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>
 <linearGradient id="chrome" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="{c1}"/><stop offset=".6" stop-color="#53647b"/><stop offset="1" stop-color="#fff"/></linearGradient>
 <linearGradient id="metal" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff7d9"/><stop offset=".48" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>
 <linearGradient id="holo" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{c1}"/><stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="{c2}"/></linearGradient>
 <filter id="glow" x="-40%" y="-60%" width="180%" height="220%"><feGaussianBlur stdDeviation="9" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>
<rect width="1200" height="400" rx="30" fill="#0b1220" fill-opacity=".18"/>
{accent_shape}
<g>{emblem_markup}</g>
<text x="600" y="238" text-anchor="middle" font-family="Inter, DejaVu Sans, sans-serif" font-size="{size}" font-weight="900" letter-spacing="{letter_spacing}" fill="{fill}" {stroke} {filter_xml}>{title}</text>
{subtitle_markup}
</svg>"""


def save_logo(appid: str, svg: str, data_dir: Path | str | None = None) -> Path:
    if not str(appid).isdigit():
        raise ValueError("Steam AppID must contain digits only.")
    if "<svg" not in svg or "</svg>" not in svg:
        raise ValueError("Logo content must be a complete SVG document.")
    directory = logo_directory(data_dir)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{appid}.svg"
    temporary = target.with_suffix(".svg.tmp")
    temporary.write_text(svg, encoding="utf-8")
    temporary.replace(target)
    return target


def remove_logo(appid: str, data_dir: Path | str | None = None) -> bool:
    path = logo_path(appid, data_dir)
    if not path:
        return False
    path.unlink(missing_ok=True)
    return True
