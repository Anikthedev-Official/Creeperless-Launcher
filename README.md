# CreeperLess Launcher

An open-source, lightweight, cross-platform Minecraft launcher written in Python with a custom Tkinter GUI and CLI.

> **Open Source & Attribution**  
> CreeperLess Launcher is open source. You are free to use, modify, and distribute it, **and it is appreciated and expected that you credit the original project and author** when sharing forks, builds, or derivative works.

---

## Features

- **Cross-Platform**: Works on Linux, macOS, and Windows.
- **Custom Tkinter GUI**: Modern dark-themed interface with background art, dock navigation, profiles, news, console output, and settings.
- **Version & Mod Support**: Install and launch vanilla Minecraft versions and OptiFine.
- **Java Management**: Auto-detects Java installations (`JAVA_HOME`, `PATH`, system/vendor directories) or lets you configure a custom Java binary.
- **CLI Mode**: Launch, list, and install versions directly from the terminal.

---

## Quick Start

### Linux (`.deb` package)
```bash
sudo apt install ./dist/mclauncher_1.0.0_all.deb
mclauncher
```
Or build the `.deb` yourself:
```bash
./build_deb.sh
```

### Linux / macOS (from source)
```bash
python3 mc_gui.py
```
Or use the CLI wrapper:
```bash
./mc.sh list
./mc.sh install 1.20.4
./mc.sh play 1.20.4 YourUsername 4
```

### Windows (from source / portable `.exe`)
Run directly with Python:
```cmd
python mc_gui.py
```
Or build a standalone portable `.exe` on Windows using `build_windows.bat`.

---

## Wiki

### 1. Project Structure
| Path | Purpose |
| :--- | :--- |
| `mc_gui.py` | GUI entry point (`MCLauncherGUI`) |
| `mc_core.py` | Core launcher backend (version listing, installing, launching) |
| `mc.sh` | Bash CLI/GUI wrapper |
| `helpers/` | GUI components (`app.py`, `dock.py`, `theme.py`, `window_chrome.py`, `background.py`, `icons.py`) and system helpers (`platform_helper.py`, `java_helper.py`, `process_helper.py`, `download_helper.py`) |
| `helpers/tabs/` | UI tabs (`profiles_tab.py`, `news_tab.py`, `console_tab.py`, `settings_tab.py`) |
| `utils/configutils/` | Launcher configuration (`launcher_config.json`, `configutil.py`, `urlutil.py`) |
| `utils/versionutils/` | Version manifest fetching and installation (`get_version.py`, `install_version_util.py`) |
| `utils/LPUtil/` | Minecraft `launcher_profiles.json` management |

### 2. CLI Commands (`mc.sh` / `mc_core.py`)
- `gui` — Open the Tkinter GUI (default).
- `list` — List installed Minecraft versions.
- `install <version>` — Download and install a vanilla version (e.g., `1.20.4`).
- `play <version> [username] [ram_gb]` — Launch an installed version.
- `optifine <path_to_jar>` — Install OptiFine from a local `.jar`.
- `cli` — Interactive terminal prompt.

### 3. Default Minecraft Directories
- **Linux**: `~/.minecraft`
- **macOS**: `~/Library/Application Support/minecraft`
- **Windows**: `%APPDATA%\.minecraft`

You can override the directory in the **Settings** tab or in `utils/configutils/launcher_config.json`.

### 4. Troubleshooting
- **Java not found**: Set your Java path in **Settings**, or ensure `java` is on your `PATH` / `JAVA_HOME`.
- **Missing Pillow (`PIL`)**: Install `python3-pil` and `python3-pil.imagetk` (Linux) or `pip install pillow` (Windows/macOS).
- **Tkinter missing on Linux**: `sudo apt install python3-tk`.
