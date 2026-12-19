import os
import sys
import tkinter as tk
from tkinter import messagebox, filedialog

import customtkinter as ctk
import webbrowser
import mc_core
import utils.configutils.configutil as config_util
from helpers import java_helper
from helpers.dropdown import DropDown
from helpers.platform_helper import IS_WINDOWS, open_folder
from helpers.theme import (
    BG_PANEL, BG_INPUT, FG_TEXT, FG_MUTED, HEADER_FG, BORDER,
    ACCENT, PLAY_GREEN, PLAY_GREEN_HOVER, PLAY_FG, THEMES, THEME_NAME
)


class SettingsTab(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=BG_PANEL, corner_radius=0)
        self.app = app
        cfg = app.cfg

        box = ctk.CTkScrollableFrame(
            self, fg_color=BG_PANEL, corner_radius=0,
            scrollbar_button_color=BG_INPUT, scrollbar_button_hover_color=ACCENT
        )
        box.pack(fill="both", expand=True)

        ctk.CTkLabel(
            box, text="LAUNCHER SETTINGS", text_color=HEADER_FG,
            font=("Sans", 13, "bold"), anchor="w"
        ).pack(anchor="w", pady=(0, 10))

        # ---- .minecraft directory ----
        self._label(box, "Custom .minecraft Directory:")
        row = self._row(box)
        self.mcdir_var = tk.StringVar(value=cfg.get("mc_dir", config_util.MC_DIR))
        self._entry(row, self.mcdir_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._button(row, "Browse...", self._browse_dir, bold=True).pack(side="left", padx=(0, 6))
        self._button(row, "Open Folder", self._open_dir, width=100).pack(side="left")

        # ---- RAM | JVM option ----
        mid = ctk.CTkFrame(box, fg_color="transparent", corner_radius=0)
        mid.pack(fill="x", pady=(0, 12))

        ram_col = ctk.CTkFrame(mid, fg_color="transparent", corner_radius=0)
        ram_col.pack(side="left", padx=(0, 20), anchor="n")
        self._label(ram_col, "RAM Allocation (GB):")
        self.ram_var = tk.StringVar(value=str(cfg.get("ram_gb", "4")))
        self._entry(ram_col, self.ram_var, width=90).pack(anchor="w", pady=(3, 0))

        jvm_col = ctk.CTkFrame(mid, fg_color="transparent", corner_radius=0)
        jvm_col.pack(side="left", fill="x", expand=True, anchor="n")
        self.use_jvm_var = tk.BooleanVar(value=java_helper.jvm_enabled(cfg))
        self._switch(jvm_col, "Use custom JVM arguments", self.use_jvm_var, self._toggle_jvm).pack(anchor="w")
        self.jvm_var = tk.StringVar(value=cfg.get("jvm_args", ""))
        self.jvm_entry = self._entry(jvm_col, self.jvm_var)
        self.jvm_entry.pack(fill="x", pady=(5, 0))
        self._toggle_jvm()

        # ---- Java path ----
        self._label(box, "Java Path (blank = auto-detect):")
        row = self._row(box)
        self.java_var = tk.StringVar(value=cfg.get("java_path", ""))
        self._entry(row, self.java_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._button(row, "Browse...", self._browse_java, bold=True).pack(side="left", padx=(0, 6))
        self._button(row, "Auto", self._auto_java, width=60).pack(side="left", padx=(0, 6))
        self._button(row, "Test", self._test_java, width=60).pack(side="left")
        self._button(row, "Get Java", lambda: webbrowser.open("https://adoptium.net/temurin/releases/"),
                     width=80).pack(side="left", padx=(6, 0))

        # ---- wallpaper ----
        self._label(box, "Launcher Background Wallpaper:")
        row = self._row(box)
        self.bg_var = tk.StringVar(value=cfg.get("bg_image", ""))
        self._entry(row, self.bg_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._button(row, "Choose Image...", self._choose_bg, bold=True, width=130).pack(side="left", padx=(0, 6))
        self._button(row, "Clear BG", self._clear_bg, fg=FG_MUTED, width=80).pack(side="left")

        # ---- snapshots ----
        self.snap_var = tk.BooleanVar(value=bool(cfg.get("show_snapshots", False)))
        self._switch(
            box, "Show Snapshots, Old Beta & Alpha versions in Vanilla installer dropdown", self.snap_var
        ).pack(anchor="w", pady=(2, 14))

        # ---- save | theme | opacity ----
        bottom = ctk.CTkFrame(box, fg_color="transparent", corner_radius=0)
        bottom.pack(fill="x", pady=(0, 6))

        ctk.CTkButton(
            bottom, text="SAVE SETTINGS", command=self._save, width=150, height=40, corner_radius=10,
            fg_color=PLAY_GREEN, hover_color=PLAY_GREEN_HOVER, text_color=PLAY_FG,
            font=("Sans", 12, "bold")
        ).pack(side="left")

        ctk.CTkLabel(bottom, text="Theme:", text_color=FG_TEXT, font=("Sans", 12, "bold")).pack(side="left", padx=(24, 8))
        self.theme_var = tk.StringVar(value=THEME_NAME)
        theme_dd = DropDown(bottom, self.theme_var, values=list(THEMES))
        theme_dd.configure(width=150)
        theme_dd.pack(side="left")

        ctk.CTkLabel(bottom, text="Opacity:", text_color=FG_TEXT, font=("Sans", 12, "bold")).pack(side="left", padx=(20, 8))
        self.opacity_var = tk.StringVar(value=f"{int(round(float(cfg.get('opacity', 0.95)) * 100))}%")
        op_dd = DropDown(
            bottom, self.opacity_var,
            values=["100%", "95%", "90%", "85%", "80%", "70%"],
            command=lambda v: self.app.apply_opacity(self._opacity())
        )
        op_dd.configure(width=90)
        op_dd.pack(side="left")

    # ---------------- widget factories ----------------
    def _label(self, parent, text):
        lbl = ctk.CTkLabel(parent, text=text, text_color=FG_TEXT, font=("Sans", 12, "bold"), anchor="w")
        lbl.pack(anchor="w")
        return lbl

    def _row(self, parent):
        row = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)
        row.pack(fill="x", pady=(3, 12))
        return row

    def _entry(self, parent, var, width=None):
        kw = {"width": width} if width else {}
        return ctk.CTkEntry(
            parent, textvariable=var, height=34, corner_radius=8, border_width=0,
            fg_color=BG_INPUT, text_color=FG_TEXT, font=("Monospace", 12), **kw
        )

    def _button(self, parent, text, cmd, bold=False, fg=FG_TEXT, width=90):
        return ctk.CTkButton(
            parent, text=text, command=cmd, width=width, height=34, corner_radius=8,
            fg_color=BG_INPUT, hover_color=BORDER, text_color=fg,
            font=("Sans", 12, "bold" if bold else "normal")
        )

    def _switch(self, parent, text, var, command=None):
        return ctk.CTkSwitch(
            parent, text=text, variable=var, command=command, onvalue=True, offvalue=False,
            text_color=FG_TEXT, font=("Sans", 12),
            fg_color=BG_INPUT, progress_color=ACCENT,
            button_color=FG_TEXT, button_hover_color=FG_MUTED
        )

    # ---------------- helpers ----------------
    def _opacity(self):
        try:
            return int(self.opacity_var.get().rstrip("%")) / 100
        except ValueError:
            return 0.95

    def _toggle_jvm(self):
        on = bool(self.use_jvm_var.get())
        self.jvm_entry.configure(
            state="normal" if on else "disabled",
            text_color=FG_TEXT if on else FG_MUTED
        )

    # ---------------- Java path ----------------
    def _browse_java(self):
        types = [("Java", "java.exe javaw.exe"), ("All files", "*.*")] if IS_WINDOWS else [("All files", "*.*")]
        path = filedialog.askopenfilename(title="Select Java executable", filetypes=types)
        if path:
            self.java_var.set(path)

    def _auto_java(self):
        found = java_helper.find_java()
        if found:
            self.java_var.set(found)
        else:
            messagebox.showwarning("Java", "No Java found. Install one or use Browse.")

    def _test_java(self):
        path = java_helper.resolve(self.java_var.get())
        try:
            messagebox.showinfo("Java OK", f"{path}\n\n{java_helper.test_java(path)}")
        except Exception as e:
            messagebox.showerror("Java Error", f"{path}\n\n{e}")

    # ---------------- folders / wallpaper ----------------
    def _browse_dir(self):
        chosen = filedialog.askdirectory(
            title="Select Custom .minecraft Directory", initialdir=self.mcdir_var.get()
        )
        if chosen:
            self.mcdir_var.set(chosen)

    def _open_dir(self):
        path = self.mcdir_var.get().strip()
        os.makedirs(path, exist_ok=True)
        open_folder(path)

    def _choose_bg(self):
        path = filedialog.askopenfilename(
            title="Select Launcher Background Image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.webp"), ("All files", "*.*")]
        )
        if path and self.app.background.apply(path):
            self.bg_var.set(path)
            self.app.cfg["bg_image"] = path
            config_util.save_launcher_config(self.app.cfg)

    def _clear_bg(self):
        self.app.background.clear()
        self.bg_var.set("")
        self.app.cfg["bg_image"] = ""
        config_util.save_launcher_config(self.app.cfg)

    # ---------------- save ----------------
    def _save(self):
        new_dir = os.path.expanduser(self.mcdir_var.get().strip())
        if not new_dir:
            messagebox.showerror("Invalid Directory", "Please enter a valid .minecraft directory path.")
            return

        java = self.java_var.get().strip()
        if java and not os.path.isfile(os.path.expanduser(java)):
            messagebox.showerror("Invalid Java Path", f"File not found:\n{java}")
            return

        cfg = self.app.cfg
        theme_changed = self.theme_var.get() != THEME_NAME

        mc_core.set_mc_dir(new_dir)
        cfg["mc_dir"] = new_dir
        cfg["ram_gb"] = self.ram_var.get().strip() or "4"
        cfg["java_path"] = java
        cfg["use_custom_jvm"] = bool(self.use_jvm_var.get())
        cfg["jvm_args"] = self.jvm_var.get().strip()
        cfg["show_snapshots"] = bool(self.snap_var.get())
        cfg["bg_image"] = self.bg_var.get().strip()
        cfg["theme"] = self.theme_var.get()
        cfg["opacity"] = self._opacity()
        if not self.app.ms_signed_in:
            cfg["username"] = self.app.dock.user_var.get().strip() or "Anikthedev"
        config_util.save_launcher_config(cfg)

        self.app.apply_opacity(cfg["opacity"])
        if cfg["bg_image"] and os.path.exists(cfg["bg_image"]):
            self.app.background.apply(cfg["bg_image"])

        self.app.on_settings_saved(new_dir)

        if theme_changed and messagebox.askyesno("Theme", "Settings saved. Restart now to apply the new theme?"):
            os.execv(sys.executable, [sys.executable] + sys.argv)
        else:
            messagebox.showinfo("Saved", "Launcher settings saved and applied!")