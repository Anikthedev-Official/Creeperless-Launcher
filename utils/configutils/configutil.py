import json
import os
import sys
from pathlib import Path

from utils.LPUtil.LauncherProfileUtil import _default_profiles_data


def config_dir() -> str:
    """Per-user settings folder, shared by everything (config, Microsoft account, ...).
    Linux: ~/.config/CreeperLess-Launcher   Windows: %APPDATA%\\CreeperLess-Launcher"""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home())
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    d = base / "CreeperLess-Launcher"
    d.mkdir(parents=True, exist_ok=True)
    return str(d)


def default_mc_dir() -> str:
    if sys.platform.startswith("win"):
        return os.path.join(os.environ.get("APPDATA") or str(Path.home()), ".minecraft")
    if sys.platform == "darwin":
        return str(Path.home() / "Library" / "Application Support" / "minecraft")
    return str(Path.home() / ".minecraft")


def _get_config_file() -> str:
    return os.path.join(config_dir(), "launcher_config.json")


CONFIG_FILE = _get_config_file()
DEFAULT_CONFIG = {
    "mc_dir": default_mc_dir(),
    "username": "Player",
    "ram_gb": "4",
    "jvm_args": "",
    "java_path": "",
    "show_snapshots": False,
    "bg_image": "",
    "theme": "Default",
    "opacity": 0.95,
    "custom_titlebar": True,
    "dev_mode": False,
}
# "use_custom_jvm" is left out on purpose: java_helper.jvm_enabled() treats old configs
# that already have jvm_args as enabled.


def load_launcher_config():
    cfg = DEFAULT_CONFIG.copy()
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            cfg.update(saved)
        except Exception:
            pass
    return cfg


def get_mc_dir() -> str:
    return load_launcher_config().get("mc_dir", DEFAULT_CONFIG["mc_dir"])


_CFG = load_launcher_config()
MC_DIR = _CFG["mc_dir"]


def load_launcher_profiles(mc_dir=None):
    mc_dir = mc_dir or get_mc_dir()
    pfile = os.path.join(mc_dir, "launcher_profiles.json")
    if not os.path.exists(pfile):
        data = _default_profiles_data()
        save_launcher_profiles(data, mc_dir)
        return data
    try:
        with open(pfile, "r", encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("profiles", {})
        data.setdefault("version", 3)
        return data
    except Exception:
        return _default_profiles_data()


def save_launcher_config(cfg):
    global MC_DIR
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, CONFIG_FILE)
    if "mc_dir" in cfg:
        MC_DIR = cfg["mc_dir"]


def save_launcher_profiles(data, mc_dir=None):
    mc_dir = mc_dir or get_mc_dir()
    pfile = os.path.join(mc_dir, "launcher_profiles.json")
    os.makedirs(mc_dir, exist_ok=True)
    tmp = pfile + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, pfile)