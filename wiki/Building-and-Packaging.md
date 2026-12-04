# Building and Packaging

## Linux (`.deb` package) — `build_deb.sh`
Builds `dist/mclauncher_1.0.0_all.deb` using `dpkg-deb`:
1. Stages files into `build/mclauncher_1.0.0_all/`:
   - `/opt/mclauncher/` — Application source, `helpers/`, `utils/`, `images/`, `background.png`, `banner.png`.
   - `/usr/local/bin/mclauncher` — Wrapper script (launches GUI with no args, or delegates to `mc.sh` with args).
   - `/usr/share/applications/mclauncher.desktop` — Desktop menu entry.
   - `/usr/share/pixmaps/mclauncher.png` — Application icon.
   - `DEBIAN/control` — Package metadata and dependencies (`python3`, `python3-tk`).
2. Runs `dpkg-deb --build --root-owner-group` to produce the `.deb`.

## Windows (Portable `.exe`) — `build_windows.bat`
Runs PyInstaller on Windows to bundle `mc_gui.py` and all assets (`background.png`, `banner.png`, `images/`, `utils/configutils/launcher_config.json`) into a single portable `dist\MCLauncher.exe`.
