import os
import sys
import subprocess

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"


def default_mc_dir():
    if IS_WINDOWS:
        return os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), ".minecraft")
    if IS_MAC:
        return os.path.expanduser("~/Library/Application Support/minecraft")
    return os.path.expanduser("~/.minecraft")


def open_folder(path):
    if IS_WINDOWS:
        os.startfile(path)
    elif IS_MAC:
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])