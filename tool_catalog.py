"""Curated Arch/CachyOS gaming-tool catalogue with safe, reviewable installers."""
from __future__ import annotations

TOOLS = [
    {
        "id": "mangohud", "name": "MangoHud", "category": "Performance", "kind": "repo",
        "packages": ["mangohud"], "commands": ["mangohud"], "launch": "",
        "tag": "Overlay", "accent": "#56d6c2",
        "summary": "In-game FPS, frametime, GPU, CPU, temperature and VRAM overlay.",
        "detail": "Recommended for performance testing. Steam launch option: mangohud %command%. 32-bit games may also need lib32-mangohud.",
        "optional_packages": ["lib32-mangohud"],
    },
    {
        "id": "gamemode", "name": "GameMode", "category": "Performance", "kind": "repo",
        "packages": ["gamemode"], "commands": ["gamemoderun"], "launch": "",
        "tag": "Performance", "accent": "#8ee07b",
        "summary": "Lets games request temporary performance-focused system tuning.",
        "detail": "Use gamemoderun %command% in Steam. It does not automatically overclock your GPU.",
        "optional_packages": ["lib32-gamemode"],
    },
    {
        "id": "gamescope", "name": "Gamescope", "category": "Performance", "kind": "repo",
        "packages": ["gamescope"], "commands": ["gamescope"], "launch": "",
        "tag": "Compositor", "accent": "#83a8ff",
        "summary": "Valve's nested gaming compositor with scaling, frame limiting and display controls.",
        "detail": "Optional and hardware-sensitive. On NVIDIA, check DRM KMS and driver compatibility before using it as a wrapper.",
    },
    {
        "id": "goverlay", "name": "GOverlay", "category": "Performance", "kind": "repo",
        "packages": ["goverlay"], "commands": ["goverlay"], "launch": "goverlay",
        "tag": "Configurator", "accent": "#b99aff",
        "summary": "GUI for configuring MangoHud and other Vulkan/OpenGL overlay settings.",
        "detail": "A convenient front end for MangoHud configuration. Does not itself add an overlay to every game.",
    },
    {
        "id": "nvtop", "name": "nvtop", "category": "Monitoring", "kind": "repo",
        "packages": ["nvtop"], "commands": ["nvtop"], "launch": "nvtop", "launch_terminal": True,
        "tag": "GPU monitor", "accent": "#57c8f5",
        "summary": "Interactive GPU process and utilization monitor for NVIDIA, AMD and Intel.",
        "detail": "Useful alongside MangoHud when you want to see which processes are using the GPU.",
    },
    {
        "id": "vulkan-tools", "name": "Vulkan Tools", "category": "Monitoring", "kind": "repo",
        "packages": ["vulkan-tools"], "commands": ["vulkaninfo", "vkcube"], "launch": "vkcube",
        "tag": "Diagnostics", "accent": "#f4c56b",
        "summary": "Vulkan diagnostics and a simple test application.",
        "detail": "Provides vulkaninfo and vkcube for troubleshooting the Vulkan driver stack.",
    },
    {
        "id": "protontricks", "name": "Protontricks", "category": "Compatibility", "kind": "repo",
        "packages": ["protontricks"], "commands": ["protontricks"], "launch": "protontricks", "launch_terminal": True,
        "tag": "Proton utility", "accent": "#ffb66f",
        "summary": "Manage Winetricks components inside Steam Proton prefixes.",
        "detail": "Powerful but easy to misuse. Only change a prefix when you know which game and dependency you are targeting.",
    },
    {
        "id": "umu-launcher", "name": "umu-launcher", "category": "Compatibility", "kind": "repo",
        "packages": ["umu-launcher"], "commands": ["umu-run"], "launch": "",
        "tag": "Proton runtime", "accent": "#7cddc4",
        "summary": "Runs Proton outside Steam with the umu runtime fixes.",
        "detail": "Primarily a backend for launchers such as Lutris and Heroic rather than a game library UI.",
    },
    {
        "id": "lutris", "name": "Lutris", "category": "Launchers", "kind": "repo",
        "packages": ["lutris"], "commands": ["lutris"], "launch": "lutris",
        "tag": "Game library", "accent": "#e7a6ff",
        "summary": "Manage games from multiple stores and Windows game installers.",
        "detail": "Supports multiple runners and integrates with umu-launcher for compatible Proton workflows.",
    },
    {
        "id": "obs-studio", "name": "OBS Studio", "category": "Capture", "kind": "repo",
        "packages": ["obs-studio"], "commands": ["obs"], "launch": "obs",
        "tag": "Recording", "accent": "#9db8ff",
        "summary": "Record gameplay and stream with scenes, sources and audio mixing.",
        "detail": "For Wayland screen capture, make sure the KDE xdg-desktop-portal backend is installed and working.",
    },
    {
        "id": "protonup-qt", "name": "ProtonUp-Qt", "category": "Compatibility", "kind": "aur",
        "packages": ["protonup-qt"], "commands": ["protonup-qt"], "launch": "protonup-qt",
        "tag": "Proton manager", "accent": "#f1b078",
        "summary": "Install and manage Proton-GE and other compatibility tools for Steam and Lutris.",
        "detail": "Installed from the AUR using Shelly. Review the PKGBUILD/build prompts in the terminal before approving.",
    },
    {
        "id": "heroic", "name": "Heroic Games Launcher", "category": "Launchers", "kind": "aur",
        "packages": ["heroic-games-launcher"], "commands": ["heroic"], "launch": "heroic",
        "tag": "Game library", "accent": "#b7a1ff",
        "summary": "Library and launcher for Epic, GOG and Amazon games.",
        "detail": "AUR package. Review the build files and dependency prompts before installation.",
        "flatpak_id": "com.heroicgameslauncher.hgl",
    },
    {
        "id": "vkbasalt", "name": "vkBasalt", "category": "Advanced", "kind": "aur",
        "packages": ["vkbasalt"], "commands": [], "launch": "",
        "tag": "Post-processing", "accent": "#f28c8c",
        "summary": "Vulkan post-processing layer with CAS sharpening and other effects.",
        "detail": "Caution: you previously confirmed enabling vkBasalt crashed AION 2 during its intro. Installing alone does not activate it; do not enable it for AION 2.",
        "warning": True,
    },
    {
        "id": "shelly", "name": "Shelly package manager", "category": "System", "kind": "repo",
        "packages": ["shelly"], "commands": ["shelly"], "launch": "shelly", "launch_terminal": True,
        "tag": "Package manager", "accent": "#7db8ff",
        "summary": "CachyOS-friendly package management with AUR search and install support.",
        "detail": "Cockpit uses Shelly to open a reviewable terminal workflow for AUR packages.",
    },
]

CATEGORIES = ["All tools", "Performance", "Monitoring", "Compatibility", "Launchers", "Capture", "Advanced", "System"]
# Local integrations are discovered on disk and are intentionally not modified here.
TOOLS.extend([
    {
        "id": "steam", "name": "Steam Client", "category": "Launchers", "kind": "repo",
        "packages": ["steam"], "commands": ["steam"], "launch": "steam",
        "tag": "Game library", "accent": "#83a8ff",
        "summary": "Valve's PC game library and Proton runtime host.",
        "detail": "Install from the configured Arch/CachyOS repositories. Some systems use the Flatpak build instead.",
        "flatpak_id": "com.valvesoftware.Steam",
    },
    {
        "id": "a2qlinux", "name": "A2Q Linux Steam launcher", "category": "System", "kind": "local",
        "packages": [], "commands": [], "launch": "",
        "tag": "Local integration", "accent": "#78d9c2",
        "summary": "Your custom AION 2 launcher wrapper.",
        "detail": "Detected at ~/.local/bin/a2qlinux-steam. The Cockpit will not modify this script.",
    },
    {
        "id": "kwin-sharpen", "name": "KWin Live Sharpening effect", "category": "System", "kind": "local",
        "packages": [], "commands": [], "launch": "",
        "tag": "Local integration", "accent": "#ba9dff",
        "summary": "Your locally compiled Plasma compositor sharpening prototype.",
        "detail": "Detected by its installed plugin file. The Cockpit will not modify or enable the effect automatically.",
    },
    {
        "id": "nvidia-driver", "name": "NVIDIA driver telemetry", "category": "System", "kind": "local",
        "packages": [], "commands": ["nvidia-smi"], "launch": "nvidia-smi", "launch_terminal": True,
        "tag": "Hardware driver", "accent": "#86d48e",
        "summary": "NVIDIA driver and sensor interface used by the Cockpit.",
        "detail": "Detected through nvidia-smi. Driver installation is intentionally left to CachyOS system tooling.",
    },
])
