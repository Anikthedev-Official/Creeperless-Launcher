import os
import sys
import tkinter as tk
from helpers.platform_helper import IS_WINDOWS

APP_ID = "Anikthedev.CreeperLess.Launcher"


def _root_dir():
    # PyInstaller bundle -> its temp/_internal dir; otherwise the project folder
    return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def asset(name):
    """Full path of a bundled file (icon.png, icon.ico...), or '' if it's missing."""
    p = os.path.join(_root_dir(), name)
    return p if os.path.isfile(p) else ""


def set_app_id():
    """Windows: lets the taskbar use our icon instead of python.exe's. Call before creating the window."""
    if IS_WINDOWS:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass


def _load_png(path, size=256):
    try:
        from PIL import Image
        from helpers.icons import _pil_to_tk
        with Image.open(path) as im:
            im = im.convert("RGBA")
            im.thumbnail((size, size))
            return _pil_to_tk(im)
    except Exception:
        return tk.PhotoImage(file=path)


def apply_window_icon(root):
    """Window/taskbar icon: icon.ico on Windows, icon.png on Linux."""
    png, ico = asset("icon.png"), asset("icon.ico")

    def _apply():
        try:
            if IS_WINDOWS and ico:
                root.iconbitmap(ico)
            elif png:
                img = _load_png(png)
                root.iconphoto(True, img)
                root._creeperless_icon = img     # keep a reference so it isn't garbage collected
        except Exception:
            pass

    _apply()
    root.after(350, _apply)   # CustomTkinter sets its own icon about 200 ms after startup on Windows