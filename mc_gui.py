#!/usr/bin/env python3
import customtkinter as ctk
from helpers.app import MCLauncherGUI

if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_widget_scaling(1.0)    # keep pixel sizes predictable
    ctk.set_window_scaling(1.0)
    root = ctk.CTk()
    MCLauncherGUI(root)
    root.mainloop()