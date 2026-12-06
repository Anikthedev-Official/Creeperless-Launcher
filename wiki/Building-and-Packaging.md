# Building and Packaging

Everything is driven by `setup.py`. Finished packages go to `dist/`, staging files to `build/`.

| Command | Output | Target PC needs |
|---|---|---|
| `python3 setup.py build_deb_frozen` | `dist/creeperless-launcher_0.0.1~b1_<arch>.deb` | nothing (fully standalone, offline) |
| `python3 setup.py build_deb` | `dist/creeperless-launcher_0.0.1~b1_all.deb` | apt installs `python3` (>= 3.10), `python3-tk`, `python3-pil`, `python3-pil.imagetk` |
| `python3 setup.py build_windows_exe` | `dist\pyi\CreeperLess-Launcher.exe` | nothing (run the build on Windows) |

User settings are written to `~/.config/CreeperLess-Launcher/launcher_config.json`, never into the package directories.

## Build host setup
```bash
sudo apt install dpkg-dev                                          # both .deb builds
python3 -m pip install -U pyinstaller --break-system-packages      # frozen .deb and Windows .exe
```

## Linux Standalone Offline (`.deb` via PyInstaller + `dpkg-deb`), `setup.py build_deb_frozen`
Bundles `mc_gui.py`, the Python runtime, Tkinter, `customtkinter` and the UI assets (`background.png`, `banner.png`, `icon.png`, `images/`) into one self-contained `.deb`. Nothing needs to be installed on the target machine apart from `libc6`.
1. Runs PyInstaller (`--onedir --windowed --collect-all customtkinter`, plus hidden imports for `PIL._tkinter_finder` and `PIL.ImageTk`).
2. Stages `/opt/creeperless/` (the frozen app), `/usr/bin/creeperless` (symlink), `/usr/share/applications/creeperless.desktop`, `/usr/share/pixmaps/creeperless.png` and `DEBIAN/control`.
3. Builds `dist/creeperless-launcher_0.0.1~b1_<arch>.deb` with `dpkg-deb --build --root-owner-group`. The architecture is read from `dpkg --print-architecture`.
4. The package is tied to the build machine's CPU type and glibc, so build on the oldest Ubuntu release you want to support.

## Linux Small Package (`.deb` via `dpkg-deb`), `setup.py build_deb`
A small architecture-independent `.deb` that uses the system Python. `customtkinter`, `darkdetect` and `packaging` are bundled inside the package, because `customtkinter` isn't in the Ubuntu repositories. Tk and Pillow come from apt.
1. Copies `mc_gui.py`, `mc_core.py`, `helpers/`, `utils/`, `images/` and the PNG assets to `/opt/creeperless/app/`.
2. Downloads the pure-Python dependencies into `/opt/creeperless/vendor/` with `pip --target`. The build needs internet, or put wheels in `wheels/` next to `setup.py` for an offline build.
3. Installs the `/usr/bin/creeperless` launcher script, which sets `PYTHONPATH` and runs `python3 mc_gui.py`. It also adds the `.desktop` entry and icon.
4. `postinst` compiles bytecode and `postrm` removes `/opt/creeperless` on remove or purge.
5. `Depends: python3 (>= 3.10), python3-tk, python3-pil, python3-pil.imagetk`, and `Recommends: default-jre`.

## Installing, running and removing (Linux)
```bash
cp dist/creeperless-launcher_0.0.1~b1_*.deb /tmp/      # avoids the _apt home-directory permission warning
sudo apt install /tmp/creeperless-launcher_0.0.1~b1_*.deb
creeperless                                            # or open "CreeperLess Launcher" from the app menu
sudo apt remove creeperless-launcher                   # keeps settings; use purge to remove everything it installed
```
To release a new version, change `VERSION` and `DEB_VERSION` at the top of `setup.py`. The `~` in `0.0.1~b1` makes beta builds sort before the final `0.0.1`.

## Windows (Portable `.exe`), `setup.py build_windows_exe`
Run this on Windows. PyInstaller can't cross-compile. It runs `--onefile --windowed --collect-all customtkinter` on `mc_gui.py` and bundles the UI assets (`background.png`, `banner.png`, `icon.png`, `images/`), plus `icon.ico` as the exe icon if present. The result is `dist\pyi\CreeperLess-Launcher.exe`.

## Removed / not supported
- **`build_py2deb` (py2deb):** removed. It depends on `pip-accel` and a 2016 `pip` that import the `symbol` module, which was removed from Python in 3.10, so it fails on Python 3.13.
- **`bdist_deb` (stdeb):** not supported. stdeb maps every dependency to an apt `python3-*` package, and `customtkinter` has none, so the resulting `.deb` can't install.

## Legacy scripts (DEPRECATED / OUTDATED)
- **`build_deb.sh`:** old `dpkg-deb` script that stages `/opt/mclauncher/` and `mclauncher_1.0.0_all.deb`. Superseded by `build_deb` and `build_deb_frozen`.
- **`build_windows.bat`:** old PyInstaller batch script targeting `MCLauncher.exe` and `utils/configutils/launcher_config.json`. Superseded by `build_windows_exe`, with user config stored outside the bundle.