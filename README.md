# CreeperLess Launcher

A lightweight, open-source Minecraft: Java Edition launcher for Linux and Windows (MacOs Soon.), written in Python with a CustomTkinter GUI and a CLI.

> **Not an official Minecraft product.** CreeperLess Launcher is not approved by or associated with Mojang Studios or Microsoft. Minecraft is a trademark of Mojang Studios. OptiFine is a separate project and is **not** bundled: the launcher downloads it from optifine.net only when you ask it to.

> **Open source and attribution.** Released under the [MIT License](LICENSE). You are free to use, modify and distribute it. Keep the license and copyright notice with any copy, and **please credit the original project and author when you share forks, builds or derivative work.**

---

## Features

- **Modern GUI**: CustomTkinter widgets, a custom title bar, a resizable window with a stretching dock, and six colour themes (restart to apply a new one).
- **News feed**: translucent "glass" panel over your wallpaper. If you are offline, the News tab disappears and your wallpaper shows.
- **Installations**: browse, select, delete and re-icon profiles from `launcher_profiles.json` (built-in icons or your own image as base64).
- **Vanilla installs**: parallel downloads with retries, checksum verification, resume, and a **CANCEL** button.
- **OptiFine**: one-click download and install for the selected Minecraft version.
- **Smart Java handling**: picks the Java each version needs (for example Java 8 for 1.12 and older), or use your own Java path. Optional custom JVM arguments and RAM setting.
- **Play / Stop**: **PLAY** turns into a red **STOP** while the game runs.
- **Progress bar only when needed**: the progress area (speed, ETA) appears while loading and hides afterwards.
- **Wallpaper and opacity**: set your own background and window opacity.
- **Cross-platform**: Linux and Windows (macOS from source, untested).
- **CLI**: list, install and launch from the terminal.

---

## Install

### Linux (`.deb`)
Download a `.deb` from the Releases page, then:
```bash
cp creeperless-launcher_*.deb /tmp/
sudo apt install /tmp/creeperless-launcher_*.deb
creeperless
```
Two kinds of package exist (see [Building](#building)): a small one that uses your system Python, and a fully standalone one that needs nothing installed.

### Linux / macOS (from source)
```bash
git clone https://github.com/Anikthedev-Official/CreeperLess-Launcher
cd CreeperLess-Launcher
python3 -m pip install -r requirements.txt --break-system-packages   # or use a venv
python3 mc_gui.py
```
Requirements: Python 3.10+, Tkinter (`sudo apt install python3-tk`), and a Java runtime (`sudo apt install default-jre`; `openjdk-8-jre` as well for 1.12 and older).

### Windows
Download `CreeperLess-Launcher.exe` from the Releases page, or run from source:
```cmd
python -m pip install -r requirements.txt
python mc_gui.py
```

---

## Using the launcher

| Control | What it does |
| :--- | :--- |
| **News / Installations / Console / Settings** | Switch panels. Click the active tab again, press **Esc**, or use the **✕ / ☰** button to hide or show the panel. |
| **PLAY / STOP** | Launch the selected profile. While the game runs the button turns into **STOP**. |
| **VANILLA** + **INSTALL / CANCEL** | Pick a Minecraft version and install it. **CANCEL** stops the install; click INSTALL again to resume. |
| **+ OPTIFINE** | Download and install OptiFine for the version in the Vanilla box. |
| **Installations → Use / X** | Select a profile or delete it. |

### Themes
Default, TLauncher (light, TLauncher-inspired colours), Dirt, Ocean, Amethyst and Midnight. Change it in **Settings → Theme**, press Save, and restart when asked.

### Java
By default the launcher reads the Java version each Minecraft version asks for (from its version JSON) and picks a matching install on your PC. A Java path set in **Settings** always wins. Use **Test** in Settings to check a Java binary.

### Custom title bar (Linux)
The launcher hides the system title bar and draws its own. This works best with `xprop`:
```bash
sudo apt install x11-utils
```
If the system bar can't be hidden, the launcher keeps it and logs the reason in the Console tab. Environment variables:
- `CREEPERLESS_NATIVE=1`: always use the normal system title bar.
- `CREEPERLESS_OVERRIDE=1`: last-resort mode (no minimise button; typing may not work on some Wayland setups).

---

## CLI (`mc.sh` / `mc_core.py`)
```bash
./mc.sh list                              # list installed versions
./mc.sh install 1.20.4                    # install a vanilla version
./mc.sh play 1.20.4 YourUsername 4        # launch (username, RAM in GB)
./mc.sh optifine path/to/OptiFine.jar     # install OptiFine from a local jar
./mc.sh cli                               # interactive prompt
./mc.sh gui                               # open the GUI (default)
```

---

## Settings and folders

Default Minecraft directories (change in **Settings**):
- **Linux**: `~/.minecraft`
- **Windows**: `%APPDATA%\.minecraft`
- **macOS**: `~/Library/Application Support/minecraft`

Launcher settings (directory, RAM, Java path, JVM arguments, theme, opacity, wallpaper) are stored in `launcher_config.json`. For installed packages this is `~/.config/CreeperLess-Launcher/`, never inside the package folders.

---

## Building

Everything is driven by `setup.py`. Finished packages go to `dist/`.

| Command | Output | Target machine needs |
| :--- | :--- | :--- |
| `python3 setup.py build_deb_frozen` | `creeperless-launcher_<version>_<arch>.deb` | nothing (standalone, offline) |
| `python3 setup.py build_deb` | `creeperless-launcher_<version>_all.deb` | `python3` (>= 3.10), `python3-tk`, `python3-pil`, `python3-pil.imagetk` |
| `python3 setup.py build_windows_exe` | `dist\pyi\CreeperLess-Launcher.exe` | nothing (build it on Windows) |

Build host setup:
```bash
sudo apt install dpkg-dev
python3 -m pip install -r requirements-build.txt --break-system-packages
```
- **`build_deb_frozen`** bundles Python, Tkinter, CustomTkinter and the assets with PyInstaller. It is tied to the build machine's CPU and glibc, so build on the oldest Ubuntu you want to support.
- **`build_deb`** copies the app to `/opt/creeperless/` and bundles `customtkinter`, `darkdetect` and `packaging` (downloaded at build time, or put wheels in `wheels/` for an offline build). Tk and Pillow come from apt.
- Change `VERSION` and `DEB_VERSION` at the top of `setup.py` to release a new version.
- `py2deb` and `stdeb` are not used: `py2deb` does not run on Python 3.13, and `customtkinter` has no apt package, so a `stdeb` package can't install.

Remove an installed package:
```bash
sudo apt remove creeperless-launcher      # keeps settings
sudo apt purge creeperless-launcher       # removes everything it installed
```

---

## Project structure

| Path | Purpose |
| :--- | :--- |
| `mc_gui.py` | GUI entry point |
| `mc_core.py` | Core backend (launching, CLI) |
| `mc.sh` | Bash wrapper for the GUI and CLI |
| `setup.py` | Packaging (`build_deb`, `build_deb_frozen`, `build_windows_exe`) |
| `helpers/app.py` | Main window and application logic |
| `helpers/dock.py` | Bottom bar: profile picker, PLAY/STOP, INSTALL/CANCEL, progress |
| `helpers/dropdown.py` | In-window dropdown that works in borderless windows |
| `helpers/theme.py` | Colour themes and sizes |
| `helpers/window_chrome.py` | Custom title bar and resize edges |
| `helpers/background.py`, `icons.py`, `app_icon.py` | Wallpaper, icons and the window icon |
| `helpers/java_helper.py`, `platform_helper.py`, `process_helper.py`, `download_helper.py` | Java detection, OS helpers, stopping the game, downloads |
| `helpers/tabs/` | `news_tab.py`, `profiles_tab.py`, `console_tab.py`, `settings_tab.py` |
| `utils/configutils/` | Launcher configuration and URLs |
| `utils/versionutils/` | Version manifest and installers (vanilla, OptiFine) |
| `utils/LPUtil/` | `launcher_profiles.json` management |
| `images/`, `icon.png`, `icon.ico`, `background.png`, `banner.png` | Assets |

---

## Troubleshooting

- **`ClassCastException ... URLClassLoader` on old versions (1.12 and older)**: those need Java 8. Install it with `sudo apt install openjdk-8-jre`; the launcher then picks it automatically.
- **Java not found**: set the path in **Settings**, or make sure `java` is on your `PATH` / `JAVA_HOME`.
- **Two title bars, or a normal system bar**: install `x11-utils` (see above), or run with `CREEPERLESS_NATIVE=1`.
- **Dropdowns or images don't work (Linux)**: `sudo apt install python3-tk python3-pil python3-pil.imagetk`.
- **Install stalls at 99%**: check the Console tab for the file that keeps retrying, then press INSTALL again. Finished files are skipped.
- **News tab missing**: you are offline or the news feed could not be reached.
- **A Windows drive won't mount on Linux** (read-only, "unsafe state"): turn off Windows Fast Startup (`powercfg /h off`) and restart Windows fully.

---

## Contributing

Issues and pull requests are welcome. Keep changes focused, and test on Linux or Windows before sending.

## License

[MIT](LICENSE) © 2026 Mustakim Rahman (Anikthedev-Official)

CreeperLess Launcher bundles or depends on third-party packages (CustomTkinter, Pillow, darkdetect, packaging, PyInstaller's runtime). They keep their own licenses.

## Credits

Created by **Mustakim Rahman** ([@Anikthedev-Official](https://github.com/Anikthedev-Official)). If you fork it or ship a build, please link back to this repository.