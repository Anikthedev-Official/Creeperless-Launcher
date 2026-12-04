#!/usr/bin/env python3
import os
import tkinter as tk
from helpers.app import MCLauncherGUI

if __name__ == "__main__":
    root = tk.Tk(className="CreeperLess Launcher")
    root.title("CreeperLess Launcher")
    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")
    if os.path.isfile(icon_path):
        try:
            root._icon_img = tk.PhotoImage(file=icon_path)
            root.iconphoto(True, root._icon_img)
        except Exception:
            pass
    MCLauncherGUI(root)
    root.mainloop()
