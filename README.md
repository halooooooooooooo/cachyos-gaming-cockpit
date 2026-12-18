# CachyOS Gaming Cockpit

**Version 0.6.1** — a local-first gaming control center for CachyOS / Arch Linux and KDE Plasma.

## What's new in v0.6.1

- Rebuilt System & Security around a simple Scan → Findings → Safe repairs workflow. Four visible scan stages show package-file verification, pacman database consistency, current-boot kernel / GPU warnings and root storage.
- Replaced the raw journal “boot error line count” with kernel-event classification. NVIDIA DRM flip-event stack traces are grouped into one readable display-pipeline warning; repeated log lines are no longer counted as separate errors. Btrfs, NVMe I/O, NVIDIA Xid and kernel faults receive separate categories.
- Added a single “Fix all repairable issues” action for exact package names flagged by the latest `pacman -Qkk` result. It opens a visible terminal, requests confirmation and reinstalls only those package files. Kernel / GPU, package database and filesystem findings remain diagnostic-only; the app does not blindly replace drivers or run filesystem repair.
- Collapsed raw command output under “Show technical details” so normal users see the scan stages and concise findings first.
- Added high-contrast clean / warning / critical scan cards, an elevated diagnostic hero, severity-accented finding cards and a distinct safe-repair panel.

## What's new in v0.6.0

- Consolidated the navigation into Overview, Game Library, Performance, Optimization Center, System & Security, Gaming Tools, Saved Profiles and Settings. The standalone Launch Composer, custom Game Logo Studio and duplicate Sessions destination have been removed.
- Rebuilt the overview and game library with a more focused dark-glass layout, clearer spacing, smaller live-status surfaces and one per-game launch editor in the Library.
- Game artwork now resolves locally from a Steam icon cache, matching Linux desktop-entry icon, or embedded Windows executable icon. If no native icon is found, the artwork stays empty. The app no longer generates user-authored logos or fetches generic artwork from the internet.
- Combined session history and analysis into Performance. Opt-in MangoHud logging samples at 100 ms; selecting a game session plots actual captured frametime samples with 60 FPS / 30 FPS reference lines, and exposes average / p95 readings and the full session detail inspector. The graph is explicitly a MangoHud log-sample timeline, not a fabricated per-frame trace.
- Replaced package presence checks with read-only `pacman -Qkk` checks for missing files and detectable size / checksum / metadata mismatches. Gaming-stack and full-system scans run in the background. The repair button reinstalls only package names flagged by the latest package-integrity scan after a confirmation prompt. Kernel / GPU and filesystem findings are diagnostic-only; this is not filesystem repair and never runs fsck.
- Added an optional ClamAV tab under System & Security. If `clamscan` is missing, the user is asked whether to install `clamav`. The user chooses the folder, watches live scan output and receives a clean / detection / error result. It does not remove, move or quarantine files. Missing virus definitions trigger an explicit offer to run `freshclam`.
- Added a focused Optimization Center with one-click, per-game GameMode recommendation and reversible Gaming / Quiet power profiles. Every Steam launch modification requires confirmation, checks Steam is closed and creates a timestamped backup.
- Driver checks remain under System & Security; scheduled fresh checks can be disabled, and updates are never installed in the background.

## Previous v0.5.0 additions

- Added a per-game launch settings editor in the Game Library for GameMode, MangoHud, local capture, sharpening, NGX, DLSS preset and Proton selections.
- Added automatic process-aware Steam game session tracking. The Cockpit starts a session only after a running process matches an installed Steam game AppID or installation / Proton path; the Steam client itself is ignored.
- Added background MangoHud CSV session summaries for average FPS, 1% and 0.1% lows, min/max FPS, average and p99 frametime, GPU / CPU load and temperatures, GPU power, VRAM, RAM and available clock data. A session detail inspector exposes the full saved summary and its raw CSV path. Missing metrics remain blank; original captures stay local.
- Added configurable Gaming and Quiet power profiles through power-profiles-daemon, with previous-state restoration. Automatic gaming power switching is off by default and can be enabled separately.
- Added NVIDIA / AMD PCI detection and a GPU Driver Center, with checks at startup and every six hours by default (user can disable the schedule). Fresh package checks use pacman-contrib checkupdates; AMD checks include installed kernel, firmware and Mesa/Vulkan packages. Green CURRENT status appears only when a fresh check found no pending updates and the expected vendor kernel driver is bound. Updates are never silently installed.
- Added dedicated command-center pages, a scrollable sidebar, live game-session status and a local Cockpit Briefing that summarizes the latest recorded session.
- Expanded the theme collection with Cyberpunk, Emerald Pulse, Crimson Core and Obsidian; elevated hero panels and cards with layered shadows, stronger gradients and blue-violet glow.
- Expanded MangoHud metric persistence with SQLite schema migrations that preserve previously recorded performance history.

## Existing capabilities retained

- Steam library grid with local native icons from Steam cache, desktop entries or embedded Windows executables; if none exists, the artwork remains blank. Search, favorites, launch shortcuts and per-game profile selection remain available.
- Opt-in, per-game MangoHud CSV capture for FPS, 1% lows, frametimes, GPU load, VRAM and temperatures. Summaries are stored in a local SQLite database; online uploads are disabled.
- Conservative per-game bottleneck indicators and suggestions derived from real MangoHud samples. They are heuristics, not hardware diagnoses or automatic graphics-setting changes.
- Versioned plugin API (v1) for additional Python pages from ~/.local/share/cachyos-gaming-cockpit/plugins; plugins can be added or removed without rebuilding the core application.
- Five persistent themes from v0.4.1: Midnight Glass, Aurora, Violet Haze, Ember and Arctic.
- Frosted-acrylic inspired translucent panels, rounded borders, soft shadows, refined hover states and clear active navigation. Qt Widgets does not provide true backdrop blur for ordinary widgets; this is a translucent acrylic-style treatment, not compositor blur.
- Expanded Steam library with collection metrics, search, A–Z/recently-installed sorting, favorites, and filters for saved profiles, custom Proton and AION 2.
- System & Security combines package integrity and database checks, grouped kernel / driver warnings, filesystem capacity, GPU driver status and optional on-demand ClamAV scans. Findings are presented in plain language; raw command output is collapsed under technical details.
- Optional full installed-package manifest scan; it may take several minutes and runs in the background.
- Selective reinstall for packages reported with missing package-managed files. The app opens a visible terminal for `sudo pacman -S`; the user reviews and confirms the transaction.
- `pacman -Qkk` detects missing or altered package-managed files; it is not a complete filesystem corruption detector and cannot verify unowned files. The Cockpit never runs `fsck` on mounted filesystems. Actual filesystem repair must be performed offline from recovery/live media with the correct filesystem-specific tool.

## Gaming tools catalogue

The built-in catalogue currently covers Steam, MangoHud, GameMode, Gamescope, GOverlay, nvtop, Vulkan Tools, Protontricks, UMU, Lutris, OBS Studio, ProtonUp-Qt, Heroic, optional 32-bit libraries, and advanced vkBasalt. Package sources are explicitly identified as Arch/CachyOS repository or AUR. Repository package names are based on current Arch package references; availability still depends on enabled repositories (for example, `lib32-*` packages require multilib).

AUR installs require Shelly. The app uses the user's interactive Shelly workflow and does not bypass PKGBUILD review or build prompts. Shelly's documented CLI supports AUR search and package installation workflows. See the links below.

## Appearance tokens

Theme palettes and shared UI tokens are in `main.py` (`UI_TOKENS`, `apply_theme()` and `STYLE`). Edit `background`, `panel`, `accent`, `blue`, and `purple` for colors; `glass_alpha` for panel opacity; `main_radius` / `inner_radius` for corner radius; and `shadow_blur` / `shadow_alpha` for elevation. Qt Widgets does not expose native backdrop blur for ordinary child widgets, so the frosted effect uses translucent panels, layered gradients and shadows rather than compositor blur.

## Requirements

- CachyOS / Arch Linux
- Python 3 and PySide6
- `pacman` for package detection and repo installation
- Konsole recommended for visible install windows
- `nvidia-smi` for NVIDIA telemetry (optional; CPU/RAM still work without it)
- Shelly for AUR install buttons (optional)

Install runtime dependencies:

```fish
sudo pacman -S --needed python pyside6
```

Optional: install `pacman-contrib` for fresh, isolated graphics package checks. Install ClamAV only when you choose to scan: the System & Security page offers `clamav` installation on demand. MangoHud is required for game FPS / frametime captures.

For fresh isolated NVIDIA / AMD graphics package checks, also install `pacman-contrib`:

```fish
sudo pacman -S --needed pacman-contrib
```

Without `checkupdates`, the Driver Center may show status as unknown rather than claim that a possibly stale package database is current.

## Install / update

Extract the ZIP and run:

```fish
chmod +x install.sh
./install.sh
```

The installer copies the app to `~/.local/share/cachyos-gaming-cockpit`, creates `~/.local/bin/cachyos-gaming-cockpit`, installs a KDE desktop entry and a custom SVG icon. Re-running it updates the app. It does not overwrite user profiles in `~/.config/cachyos-gaming-cockpit/`.

Launch:

```fish
~/.local/bin/cachyos-gaming-cockpit
```

## Install actions and safety

- Each missing tool has its own Install button. The Cockpit opens Konsole (or a detected terminal fallback) and shows the actual package command.
- You approve `sudo` authentication, package transactions, and AUR prompts yourself.
- No `--noconfirm` flags are used.
- AUR tools are identified as AUR, and the app recommends reviewing build files/prompts.
- Tools are not auto-enabled in games after installation. For example, installing vkBasalt does not inject it into Steam launch options.
- vkBasalt has a caution label because the user previously observed it crash AION 2 during startup when enabled. Do not enable it for AION 2.
- Steam library scanning is read-only. Applying per-game settings requires Steam to be fully closed and creates timestamped backups of `localconfig.vdf` and, when needed, `config.vdf`.
- The app does not modify game files, Proton DLLs, anti-cheat files, kernel modules, system driver settings, or system-wide environment files.

## Telemetry notes

CPU and RAM are read from Linux `/proc`. NVIDIA metrics are read with `nvidia-smi`. The app samples live CPU and memory every two seconds. Playtime starts only after an installed Steam game process is positively matched. FPS / frametime and hardware session metrics come from MangoHud CSV captures written while the game is running; they are available only when MangoHud was injected into that game's launch command. No missing values are estimated. Sparkline graphs show recent live hardware samples collected since the Cockpit was opened.

## Uninstall

```fish
chmod +x uninstall.sh
./uninstall.sh
```

The uninstaller removes the app, executable, desktop entry and app icon but preserves the user's profiles in `~/.config/cachyos-gaming-cockpit/`.

## Development checks

```fish
python -m py_compile main.py steam.py profiles.py vdf.py system_tools.py tool_catalog.py health_checks.py artwork.py performance.py plugin_api.py plugin_manager.py
python -m unittest discover -s tests
```

## Package references

- [MangoHud on Arch Linux](https://wiki.archlinux.org/title/MangoHud)
- [Gamescope on Arch Linux](https://wiki.archlinux.org/title/Gamescope)
- [GameMode on Arch Linux](https://wiki.archlinux.org/title/GameMode)
- [GOverlay manual](https://man.archlinux.org/man/goverlay.1.en)
- [Protontricks package](https://archlinux.org/packages/extra/any/protontricks/)
- [UMU launcher package](https://archlinux.org/packages/multilib/x86_64/umu-launcher/)
- [Shelly CLI / CachyOS package management](https://wiki.cachyos.org/configuration/post_install_setup/)
- [ProtonUp-Qt project and AUR options](https://github.com/DavidoTek/ProtonUp-Qt)


## Plugins

Create a Python file in ~/.local/share/cachyos-gaming-cockpit/plugins/ with a create_plugin(main_window) factory. See plugins/README.md for the API v1 example. Plugins execute as your desktop user; only install code you trust.

## Performance history

To record a game's benchmark, select it in Game Library, enable the MangoHud recording checkbox, generate launch options, then save or apply the options. Steam must be fully closed before applying. The next launch automatically starts local MangoHud logging. Reopen the Cockpit and rescan to import completed CSV sessions. The app does not upload files. The local parser computes average FPS, a bottom-one-percent FPS average, average and 99th-percentile frametime, and available GPU sensor summaries.

The bottleneck hints use CPU/GPU utilization and available memory measurements. They are deliberately conservative; they do not claim to identify a single cause from one run and do not automatically edit in-game graphics options.
