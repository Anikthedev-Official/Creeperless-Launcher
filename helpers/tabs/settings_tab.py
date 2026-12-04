import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import mc_core
import utils.configutils.configutil as config_util
from helpers import java_helper
from helpers.platform_helper import IS_WINDOWS, open_folder
from helpers.theme import (
    BG_PANEL, BG_INPUT, FG_TEXT, FG_MUTED, HEADER_FG,
    PLAY_GREEN, PLAY_GREEN_HOVER, PLAY_FG, THEMES, THEME_NAME
)


class SettingsTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG_PANEL)
        self.app = app
        cfg = app.cfg

        tk.Label(
            self, text="LAUNCHER SETTINGS", bg=BG_PANEL, fg=HEADER_FG,
            font=("Sans", 10, "bold")
        ).pack(anchor="w", pady=(0, 10))

        # ---- .minecraft directory ----
        self._label(self, "Custom .minecraft Directory:")
        dir_row = tk.Frame(self, bg=BG_PANEL)
        dir_row.pack(fill="x", pady=(3, 10))
        self.mcdir_var = tk.StringVar(value=cfg.get("mc_dir", config_util.MC_DIR))
        self._entry(dir_row, self.mcdir_var).pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        self._button(dir_row, "Browse...", self._browse_dir, bold=True).pack(side="left", padx=(0, 6))
        self._button(dir_row, "Open Folder", self._open_dir).pack(side="left")

        # ---- RAM | JVM option ----
        mid = tk.Frame(self, bg=BG_PANEL)
        mid.pack(fill="x", pady=(0, 10))

        ram_col = tk.Frame(mid, bg=BG_PANEL)
        ram_col.pack(side="left", padx=(0, 20), anchor="n")
        self._label(ram_col, "RAM Allocation (GB):")
        self.ram_var = tk.StringVar(value=str(cfg.get("ram_gb", "4")))
        self._entry(ram_col, self.ram_var, width=10).pack(anchor="w", ipady=5, pady=(3, 0))

        jvm_col = tk.Frame(mid, bg=BG_PANEL)
        jvm_col.pack(side="left", fill="x", expand=True, anchor="n")
        self.use_jvm_var = tk.BooleanVar(value=java_helper.jvm_enabled(cfg))
        ttk.Checkbutton(
            jvm_col, text="Use custom JVM arguments",
            variable=self.use_jvm_var, command=self._toggle_jvm
        ).pack(anchor="w")
        self.jvm_var = tk.StringVar(value=cfg.get("jvm_args", ""))
        self.jvm_entry = self._entry(jvm_col, self.jvm_var)
        self.jvm_entry.pack(fill="x", ipady=5, pady=(3, 0))
        self._toggle_jvm()

        # ---- Java path ----
        self._label(self, "Java Path (blank = auto-detect):")
        java_row = tk.Frame(self, bg=BG_PANEL)
        java_row.pack(fill="x", pady=(3, 10))
        self.java_var = tk.StringVar(value=cfg.get("java_path", ""))
        self._entry(java_row, self.java_var).pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        self._button(java_row, "Browse...", self._browse_java, bold=True).pack(side="left", padx=(0, 6))
        self._button(java_row, "Auto", self._auto_java).pack(side="left", padx=(0, 6))
        self._button(java_row, "Test", self._test_java).pack(side="left")

        # ---- wallpaper ----
        self._label(self, "Launcher Background Wallpaper:")
        bg_row = tk.Frame(self, bg=BG_PANEL)
        bg_row.pack(fill="x", pady=(3, 10))
        self.bg_var = tk.StringVar(value=cfg.get("bg_image", ""))
        self._entry(bg_row, self.bg_var).pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        self._button(bg_row, "Choose Image...", self._choose_bg, bold=True).pack(side="left", padx=(0, 6))
        self._button(bg_row, "Clear BG", self._clear_bg, fg=FG_MUTED).pack(side="left")

        # ---- snapshots ----
        self.snap_var = tk.BooleanVar(value=bool(cfg.get("show_snapshots", False)))
        ttk.Checkbutton(
            self, text="Show Snapshots, Old Beta & Alpha versions in Vanilla installer dropdown",
            variable=self.snap_var
        ).pack(anchor="w", pady=(2, 10))

        # ---- save | theme | opacity ----
        bottom = tk.Frame(self, bg=BG_PANEL)
        bottom.pack(fill="x")
        tk.Button(
            bottom, text="SAVE SETTINGS", bg=PLAY_GREEN, fg=PLAY_FG,
            activebackground=PLAY_GREEN_HOVER, activeforeground=PLAY_FG,
            font=("Sans", 10, "bold"), relief="flat", padx=18, pady=7,
            cursor="hand2", command=self._save
        ).pack(side="left")

        tk.Label(bottom, text="Theme:", bg=BG_PANEL, fg=FG_TEXT, font=("Sans", 9, "bold")).pack(side="left", padx=(24, 6))
        self.theme_var = tk.StringVar(value=THEME_NAME)
        ttk.Combobox(
            bottom, textvariable=self.theme_var, values=list(THEMES),
            state="readonly", width=12
        ).pack(side="left", ipady=3)

        tk.Label(bottom, text="Opacity:", bg=BG_PANEL, fg=FG_TEXT, font=("Sans", 9, "bold")).pack(side="left", padx=(18, 6))
        self.opacity_var = tk.StringVar(value=f"{int(round(float(cfg.get('opacity', 0.95)) * 100))}%")
        op_box = ttk.Combobox(
            bottom, textvariable=self.opacity_var,
            values=["100%", "95%", "90%", "85%", "80%", "70%"], state="readonly", width=6
        )
        op_box.pack(side="left", ipady=3)
        op_box.bind("<<ComboboxSelected>>", lambda e: self.app.apply_opacity(self._opacity()))

    # ---------------- widget factories ----------------
    def _label(self, parent, text):
        lbl = tk.Label(parent, text=text, bg=BG_PANEL, fg=FG_TEXT, font=("Sans", 9, "bold"))
        lbl.pack(anchor="w")
        return lbl

    def _entry(self, parent, var, width=None):
        kw = {"width": width} if width else {}
        return tk.Entry(
            parent, textvariable=var, bg=BG_INPUT, fg=FG_TEXT, insertbackground=FG_TEXT,
            disabledbackground=BG_PANEL, disabledforeground=FG_MUTED,
            relief="flat", font=("Monospace", 10), **kw
        )

    def _button(self, parent, text, cmd, bold=False, fg=FG_TEXT):
        return tk.Button(
            parent, text=text, bg=BG_INPUT, fg=fg, relief="flat",
            font=("Sans", 9, "bold" if bold else "normal"),
            padx=10, pady=4, cursor="hand2", command=cmd
        )

    # ---------------- helpers ----------------
    def _opacity(self):
        try:
            return int(self.opacity_var.get().rstrip("%")) / 100
        except ValueError:
            return 0.95

    def _toggle_jvm(self):
        self.jvm_entry.configure(state="normal" if self.use_jvm_var.get() else "disabled")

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
        cfg["username"] = self.app.dock.user_var.get().strip() or "Anikthedev"
        cfg["ram_gb"] = self.ram_var.get().strip() or "4"
        cfg["java_path"] = java
        cfg["use_custom_jvm"] = bool(self.use_jvm_var.get())
        cfg["jvm_args"] = self.jvm_var.get().strip()
        cfg["show_snapshots"] = bool(self.snap_var.get())
        cfg["bg_image"] = self.bg_var.get().strip()
        cfg["theme"] = self.theme_var.get()
        cfg["opacity"] = self._opacity()
        config_util.save_launcher_config(cfg)

        self.app.apply_opacity(cfg["opacity"])
        if cfg["bg_image"] and os.path.exists(cfg["bg_image"]):
            self.app.background.apply(cfg["bg_image"])

        self.app.on_settings_saved(new_dir)

        if theme_changed and messagebox.askyesno("Theme", "Settings saved. Restart now to apply the new theme?"):
            os.execv(sys.executable, [sys.executable] + sys.argv)
        else:
            messagebox.showinfo("Saved", "Launcher settings saved and applied!")