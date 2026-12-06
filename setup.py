import os
import shutil
import subprocess
import sys
from pathlib import Path
from setuptools import Command, find_packages, setup

ROOT = Path(__file__).resolve().parent
VERSION = "0.0.2rc4"
DEB_VERSION = "0.0.2~rc4"          # "~" makes betas sort before the final release
PKG_NAME = "creeperless-launcher"
PKG_NAME_FROZEN = "creeperless-launcher-standalone"
BIN_NAME = "creeperless"
AUTHOR = "Mustakim Rahman"
AUTHOR_EMAIL = "230299097+Anikthedev-Official@users.noreply.github.com"
SUMMARY = 'A simple Minecraft Launcher made to replace the "virus-filled" unofficial launcher (TLauncher).'

VENDOR_PKGS = ["customtkinter", "darkdetect", "packaging"]      # pure Python, bundled into the .deb
APT_DEPENDS = "python3 (>= 3.10), python3-tk, python3-pil, python3-pil.imagetk"

APP_FILES = [
    "mc_gui.py", "mc_core.py", "helpers", "utils", "images",
    "background.png", "banner.png", "icon.png", "icon.ico", "bg.png",
]
ASSET_SPECS = [                                                  # for PyInstaller
    ("background.png", "."), ("banner.png", "."), ("icon.png", "."), ("icon.ico", "."), ("images", "images"),
]

readme_path = ROOT / "README.md"
long_desc = (
    readme_path.read_text(encoding="utf-8")
    if readme_path.exists()
    else "Standalone Minecraft launcher GUI and CLI."
)


# ------------------------------------------------------------------ helpers
ICON_SIZES = (16, 32, 48, 64, 128, 256)

POSTINST_ICONS = (
    "gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor >/dev/null 2>&1 || true\n"
    "update-desktop-database -q >/dev/null 2>&1 || true\n"
)


def _desktop(exec_cmd):
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=CreeperLess Launcher\n"
        "Comment=Minecraft: Java Edition launcher\n"
        f"Exec={exec_cmd}\n"
        f"Icon={BIN_NAME}\n"
        "Terminal=false\n"
        "Categories=Game;\n"
        "StartupWMClass=Creeperless\n"
    )


def _desktop_and_icon(pkg_dir, exec_cmd):
    apps = pkg_dir / "usr" / "share" / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    (apps / f"{BIN_NAME}.desktop").write_text(_desktop(exec_cmd), encoding="utf-8")

    icon = ROOT / "icon.png"
    if not icon.exists():
        print("WARNING: icon.png not found next to setup.py, the package will have no icon")
        return
    pix = pkg_dir / "usr" / "share" / "pixmaps"
    pix.mkdir(parents=True, exist_ok=True)
    shutil.copy(icon, pix / f"{BIN_NAME}.png")

    try:
        from PIL import Image
    except ImportError:
        print("WARNING: Pillow missing, only the pixmaps icon was added. Run: python3 -m pip install pillow")
        return
    with Image.open(icon) as im:
        im = im.convert("RGBA")
        for s in ICON_SIZES:
            canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
            t = im.copy()
            t.thumbnail((s, s), Image.Resampling.LANCZOS)
            canvas.paste(t, ((s - t.width) // 2, (s - t.height) // 2), t)
            d = pkg_dir / "usr" / "share" / "icons" / "hicolor" / f"{s}x{s}" / "apps"
            d.mkdir(parents=True, exist_ok=True)
            canvas.save(d / f"{BIN_NAME}.png")

def _need(tool, hint):
    if not shutil.which(tool):
        raise SystemExit(f"{tool} not found. Run: {hint}")


def _reset(path):
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)


def _write_script(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, 0o755)




def _fix_perms(pkg_dir):
    """dpkg wants dirs 755 and files 644 (755 if already executable)."""
    for root, _dirs, files in os.walk(pkg_dir):
        rel = Path(root).relative_to(pkg_dir)
        if rel.parts and rel.parts[0] == "DEBIAN":
            continue
        os.chmod(root, 0o755)
        for f in files:
            p = os.path.join(root, f)
            if os.path.islink(p):
                continue
            os.chmod(p, 0o755 if os.stat(p).st_mode & 0o111 else 0o644)


def _finish_deb(pkg_dir, arch, depends, recommends="default-jre", name=PKG_NAME, other=PKG_NAME_FROZEN):
    _fix_perms(pkg_dir)
    size_kb = sum(f.stat().st_size for f in pkg_dir.rglob("*") if f.is_file() and not f.is_symlink()) // 1024
    debian = pkg_dir / "DEBIAN"
    debian.mkdir(exist_ok=True)
    (debian / "control").write_text(
        f"Package: {name}\n"
        f"Version: {DEB_VERSION}\n"
        "Section: games\n"
        "Priority: optional\n"
        f"Architecture: {arch}\n"
        f"Maintainer: {AUTHOR} <{AUTHOR_EMAIL}>\n"
        f"Installed-Size: {size_kb}\n"
        f"Depends: {depends}\n"
        f"Recommends: {recommends}\n"
        f"Conflicts: {other}\n"
        f"Replaces: {other}\n"
        "Homepage: https://github.com/Anikthedev-Official/CreeperLess-Launcher\n"
        "Description: Simple Minecraft Java launcher\n"
        " A small launcher with OptiFine install, themes and a custom title bar.\n",
        encoding="utf-8",
    )
    out = ROOT / "dist" / f"{name}_{DEB_VERSION}_{arch}.deb"
    out.parent.mkdir(exist_ok=True)
    subprocess.run(["dpkg-deb", "--build", "--root-owner-group", str(pkg_dir), str(out)], check=True)
    print(f"\nDone: {out}\nInstall with: sudo apt install '{out}'")

def _vendor_deps(target):
    """Put the pure-Python dependencies inside the package (offline if ./wheels exists)."""
    target.mkdir(parents=True, exist_ok=True)
    base = [sys.executable, "-m", "pip", "install", "--no-deps", "--upgrade", "--target", str(target)]
    wheels = ROOT / "wheels"
    if wheels.exists():
        base += ["--no-index", "--find-links", str(wheels)]
    try:
        subprocess.run(base + VENDOR_PKGS, check=True)
    except subprocess.CalledProcessError:
        subprocess.run(base + ["--break-system-packages"] + VENDOR_PKGS, check=True)
    for cache in target.rglob("__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)


def _freeze(name, onefile, sep):
    """PyInstaller bundle of mc_gui.py -> dist/pyi/"""
    _need("pyinstaller", "python3 -m pip install -U pyinstaller --break-system-packages") \
        if not shutil.which("pyinstaller") and subprocess.run(
            [sys.executable, "-m", "PyInstaller", "--version"], capture_output=True).returncode != 0 else None
    pyi = shutil.which("pyinstaller")
    base = [pyi] if pyi else [sys.executable, "-m", "PyInstaller"]
    cmd = base + [
        "--noconfirm", "--clean",
        "--onefile" if onefile else "--onedir",
        "--windowed",
        "--name", name,
        "--distpath", str(ROOT / "dist" / "pyi"),
        "--workpath", str(ROOT / "build" / "pyi"),
        "--specpath", str(ROOT / "build"),
        "--hidden-import", "PIL._tkinter_finder",
        "--hidden-import", "PIL.ImageTk",
        "--collect-all", "customtkinter",
    ]
    for item, dest in ASSET_SPECS:
        if (ROOT / item).exists():
            cmd.extend(["--add-data", f"{ROOT / item}{sep}{dest}"])
    ico = ROOT / "icon.ico"
    if ico.exists() and sep == ";":
        cmd.extend(["--icon", str(ico)])
    cmd.append(str(ROOT / "mc_gui.py"))
    subprocess.run(cmd, check=True)


# ------------------------------------------------------------------ commands
class _Cmd(Command):
    user_options = []

    def initialize_options(self):
        pass

    def finalize_options(self):
        pass


class BuildDeb(_Cmd):
    description = "Build a small .deb (app + bundled customtkinter; Tk/Pillow from apt)"

    def run(self):
        _need("dpkg-deb", "sudo apt install dpkg-dev")
        pkg = ROOT / "build" / "deb" / f"{PKG_NAME}_{DEB_VERSION}_all"
        _reset(pkg)
        opt = pkg / "opt" / BIN_NAME
        app = opt / "app"
        app.mkdir(parents=True)

        ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
        for item in APP_FILES:
            src = ROOT / item
            if src.is_dir():
                shutil.copytree(src, app / item, ignore=ignore)
            elif src.exists():
                shutil.copy(src, app / item)

        _vendor_deps(opt / "vendor")

        _write_script(
            pkg / "usr" / "bin" / BIN_NAME,
            "#!/bin/sh\n"
            f'APP=/opt/{BIN_NAME}\n'
            'export PYTHONPATH="$APP/vendor:$APP/app${PYTHONPATH:+:$PYTHONPATH}"\n'
            'exec python3 "$APP/app/mc_gui.py" "$@"\n',
        )
        _desktop_and_icon(pkg, BIN_NAME)

        _write_script(
            pkg / "DEBIAN" / "postinst",
            "#!/bin/sh\nset -e\n"
            f"python3 -m compileall -q /opt/{BIN_NAME} >/dev/null 2>&1 || true\n"
            + POSTINST_ICONS +
            "exit 0\n",
        )
        _write_script(
            pkg / "DEBIAN" / "postrm",
            "#!/bin/sh\nset -e\n"
            f'case "$1" in remove|purge) rm -rf /opt/{BIN_NAME} ;; esac\n'
            "exit 0\n",
        )
        _finish_deb(pkg, "all", APT_DEPENDS)


class BuildDebFrozen(_Cmd):
    description = "Build a fully standalone .deb (Python bundled via PyInstaller)"

    def run(self):
        _need("dpkg-deb", "sudo apt install dpkg-dev")
        arch = subprocess.run(["dpkg", "--print-architecture"], capture_output=True,
                              text=True, check=True).stdout.strip()
        _freeze(BIN_NAME, onefile=False, sep=":")

        pkg = ROOT / "build" / "deb" / f"{PKG_NAME_FROZEN}_{DEB_VERSION}_{arch}"
        _reset(pkg)
        shutil.copytree(ROOT / "dist" / "pyi" / BIN_NAME, pkg / "opt" / BIN_NAME)
        bin_dir = pkg / "usr" / "bin"
        bin_dir.mkdir(parents=True)
        os.symlink(f"/opt/{BIN_NAME}/{BIN_NAME}", bin_dir / BIN_NAME)
        _desktop_and_icon(pkg, f"/opt/{BIN_NAME}/{BIN_NAME}")
        _write_script(pkg / "DEBIAN" / "postinst", "#!/bin/sh\nset -e\n" + POSTINST_ICONS + "exit 0\n")
        _finish_deb(pkg, arch, "libc6", name=PKG_NAME_FROZEN, other=PKG_NAME)


class BuildWindowsExe(_Cmd):
    description = "Freeze a portable Windows .exe (run this on Windows)"

    def run(self):
        sep = ";" if os.name == "nt" or sys.platform.startswith("win") else ":"
        _freeze("CreeperLess-Launcher", onefile=True, sep=sep)
        print(f"\nDone: {ROOT / 'dist' / 'pyi'}")


# ------------------------------------------------------------------ setup
DESKTOP_FILE = ROOT / "creeperless.desktop"
if not DESKTOP_FILE.exists():
    try:
        DESKTOP_FILE.write_text(_desktop(BIN_NAME), encoding="utf-8")
    except OSError:
        pass

setup(
    name="CreeperLess-Launcher",
    version=VERSION,
    author=AUTHOR,
    author_email=AUTHOR_EMAIL,
    description=SUMMARY,
    long_description=long_desc,
    long_description_content_type="text/markdown",
    license="MIT",
    url="https://github.com/Anikthedev-Official/CreeperLess-Launcher",
    packages=find_packages(include=["helpers", "helpers.*", "utils", "utils.*"]),
    py_modules=["mc_core", "mc_gui"],
    include_package_data=True,
    install_requires=["customtkinter", "pillow"],
    entry_points={
        "console_scripts": ["creeperless-cli = mc_core:main"],
        "gui_scripts": ["CreeperLess-Launcher = mc_gui:main"],
    },
    data_files=[("share/applications", [DESKTOP_FILE.name])] if DESKTOP_FILE.exists() else [],
    cmdclass={
        "build_deb": BuildDeb,
        "build_deb_frozen": BuildDebFrozen,
        "build_windows_exe": BuildWindowsExe,
    },
    classifiers=["License :: OSI Approved :: MIT License"],
    python_requires=">=3.10",
)