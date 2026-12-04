import os
import json

from utils.LPUtil.LauncherProfileUtil import _default_profiles_data


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, "launcher_config.json")
DEFAULT_CONFIG = {
    "mc_dir": "/media/mustakim/Volume/.minecraft",
    "username": "Anikthedev",
    "ram_gb": "4",
    "jvm_args": "-XX:+UseG1GC -XX:+UnlockExperimentalVMOptions",
    "show_snapshots": False,
    "bg_image": "",
}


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


_CFG = load_launcher_config()
MC_DIR = _CFG["mc_dir"]


def load_launcher_profiles(mc_dir=None):
    mc_dir = mc_dir or MC_DIR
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
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


def save_launcher_profiles(data, mc_dir=None):
    mc_dir = mc_dir or MC_DIR
    pfile = os.path.join(mc_dir, "launcher_profiles.json")
    os.makedirs(mc_dir, exist_ok=True)
    tmp = pfile + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, pfile)