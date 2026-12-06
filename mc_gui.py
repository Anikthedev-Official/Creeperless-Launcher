#!/usr/bin/env python3
import customtkinter as ctk
from helpers.app import MCLauncherGUI
from helpers.app_icon import set_app_id, apply_window_icon


def main():
    set_app_id()
    ctk.set_appearance_mode("dark")
    ctk.set_widget_scaling(1.0)    # keep pixel sizes predictable
    ctk.set_window_scaling(1.0)
    try:
        # WM_CLASS = "Creeperless", matches StartupWMClass in the .desktop file (dock icon on Linux)
        root = ctk.CTk(className="Creeperless")
    except TypeError:
        root = ctk.CTk()
    apply_window_icon(root)
    MCLauncherGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()