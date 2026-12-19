import os
import platform
import sys
import threading
import tkinter as tk
import traceback
from importlib import metadata

import customtkinter as ctk
import io
from contextlib import redirect_stderr, redirect_stdout
import utils.configutils.configutil as config_util
from helpers import icons, java_helper, ms_auth
from helpers.platform_helper import open_folder
from helpers.theme import (
    BG_PANEL, BG_INPUT, FG_TEXT, FG_MUTED, HEADER_FG, BORDER, ACCENT,
    CONSOLE_BG, PLAY_GREEN, PLAY_GREEN_HOVER, PLAY_FG, THEME_NAME
)

MAX_REPR = 4000


def _version():
    try:
        return metadata.version("CreeperLess-Launcher")
    except Exception:
        return "from source"


class DevTab(ctk.CTkFrame):
    """Developer tab: inspect the running launcher. Visible only in developer mode."""

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=BG_PANEL, corner_radius=0)
        self.app = app
        self._history = []
        self._hist_i = 0

        ctk.CTkLabel(
            self, text="CREEPERLESS DEV", text_color=HEADER_FG, font=("Sans", 13, "bold")
        ).pack(anchor="w")
        ctk.CTkLabel(
            self, text="Probe the running launcher. Only shown in developer mode.",
            text_color=FG_MUTED, font=("Sans", 11)
        ).pack(anchor="w", pady=(0, 6))

        rows = [
            [("System", self.show_system), ("Config", self.show_config), ("Java", self.show_java),
             ("Microsoft", self.show_ms), ("Profiles", self.show_profiles), ("Copy all", self.copy_all)],
            [("MS debug log", self.toggle_ms_debug), ("Refresh token", self.refresh_token),
             ("Reload news", self.reload_news), ("Fake offline", self.fake_offline),
             ("Config folder", self.open_config), ("Clear", self.clear)],
        ]
        for row in rows:
            r = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
            r.pack(fill="x", pady=2)
            for text, cmd in row:
                ctk.CTkButton(
                    r, text=text, command=cmd, width=108, height=28, corner_radius=8,
                    fg_color=BG_INPUT, hover_color=BORDER, text_color=FG_TEXT,
                    font=("Sans", 11, "bold")
                ).pack(side="left", padx=(0, 6))

        self.out = ctk.CTkTextbox(
            self, fg_color=CONSOLE_BG, text_color=FG_TEXT, font=("Monospace", 12),
            corner_radius=8, border_width=1, border_color=BORDER, wrap="word",
            scrollbar_button_color=BG_INPUT, scrollbar_button_hover_color=ACCENT
        )
        self.out.pack(fill="both", expand=True, pady=(6, 0))
        self.out.configure(state="disabled")

        row = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        row.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(row, text=">>>", text_color=ACCENT, font=("Monospace", 13, "bold")).pack(side="left", padx=(0, 6))
        self.probe_var = tk.StringVar()
        self.probe = ctk.CTkEntry(
            row, textvariable=self.probe_var, height=32, corner_radius=8, border_width=0,
            fg_color=BG_INPUT, text_color=FG_TEXT, font=("Monospace", 12),
            placeholder_text="python, e.g. app.cfg   ms_auth.status()   app.dock.installed_var.get()"
        )
        self.probe.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.probe.bind("<Return>", self._probe, add="+")
        self.probe.bind("<Up>", lambda e: self._recall(-1), add="+")
        self.probe.bind("<Down>", lambda e: self._recall(1), add="+")
        ctk.CTkButton(
            row, text="Run", command=self._probe, width=64, height=32, corner_radius=8,
            fg_color=PLAY_GREEN, hover_color=PLAY_GREEN_HOVER, text_color=PLAY_FG,
            font=("Sans", 12, "bold")
        ).pack(side="left")

        self._print("CreeperLess Dev ready. Click a button or type Python in the box below.")

    # ---------------- output ----------------
    def _print(self, text=""):
        self.out.configure(state="normal")
        self.out.insert("end", text + "\n")
        self.out.see("end")
        self.out.configure(state="disabled")

    def _say(self, text):          # safe to call from threads
        self.after(0, lambda: self._print(text))

    def clear(self):
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.out.configure(state="disabled")

    # ---------------- sections ----------------
    def _system(self):
        app, root = self.app, self.app.root
        chrome = getattr(app, "chrome", None)
        bar = "system"
        if chrome is not None:
            bar = (chrome.mode or "system") + (f"  ({chrome.why})" if chrome.why else "")
        return "\n".join([
            "== System ==",
            f"CreeperLess   {_version()}",
            f"Python        {platform.python_version()}  {sys.executable}",
            f"OS            {platform.platform()}",
            f"Session       {os.environ.get('XDG_SESSION_TYPE', '-')} / {os.environ.get('XDG_CURRENT_DESKTOP', '-')}",
            f"Tk            {root.tk.call('info', 'patchlevel')}   customtkinter {ctk.__version__}",
            f"Pillow        {icons.HAS_PIL}   ImageTk {icons.HAS_IMAGETK}",
            f"Window        {root.winfo_width()}x{root.winfo_height()}   alpha {root.attributes('-alpha')}",
            f"Title bar     {bar}",
            f"Theme         {THEME_NAME}",
        ])

    def _config(self):
        lines = ["== Config ==", f"file  {config_util.CONFIG_FILE}"]
        lines += [f"{k:<16} {v}" for k, v in sorted(self.app.cfg.items())]
        return "\n".join(lines)

    def _java(self):
        app = self.app
        mc_dir = app.cfg["mc_dir"]
        ver = app.dock.installed_var.get().strip()
        lines = ["== Java =="]
        javas = java_helper.installed_javas()
        if javas:
            lines += [f"Java {m:<3} {javas[m]}" for m in sorted(javas)]
        else:
            lines.append("no Java found")
        if ver:
            need = java_helper.required_major(mc_dir, ver)
            path, note = java_helper.java_for_version(mc_dir, ver, app.cfg)
            lines += [f"profile  {ver}", f"needs    Java {need}", f"picked   {path}  ({note})"]
        return "\n".join(lines)

    def _ms(self):
        lines = ["== Microsoft =="]
        lines += [f"{k:<16} {v}" for k, v in ms_auth.status().items()]
        lines.append(f"{'ms_signed_in':<16} {self.app.ms_signed_in}")
        return "\n".join(lines)

    def _profiles(self):
        data = config_util.load_launcher_profiles(self.app.cfg["mc_dir"])
        sel = data.get("selectedProfile", "")
        lines = ["== Profiles ==", f"selected  {sel}"]
        for key, p in data.get("profiles", {}).items():
            icon = p.get("icon", "")
            icon = "base64 image" if str(icon).startswith("data:image") else icon
            lines.append(f"{'*' if key == sel else ' '} {p.get('name') or '(no name)'} | "
                         f"{p.get('lastVersionId')} | {p.get('type')} | icon={icon}")
        return "\n".join(lines)

    def show_system(self):
        self._print(self._system())

    def show_config(self):
        self._print(self._config())

    def show_java(self):
        self._print(self._java())

    def show_ms(self):
        self._print(self._ms())

    def show_profiles(self):
        self._print(self._profiles())

    def copy_all(self):
        text = "\n\n".join([self._system(), self._config(), self._java(), self._ms(), self._profiles()])
        root = self.app.root
        root.clipboard_clear()
        root.clipboard_append(text)
        self._print("Copied diagnostics to the clipboard (no tokens in it).")

    # ---------------- actions ----------------
    def toggle_ms_debug(self):
        on = ms_auth.set_debug(not ms_auth.DEBUG)
        self._print("Microsoft debug printing: " + ("ON (tokens are redacted, output goes to the terminal)" if on else "off"))

    def refresh_token(self):
        self._print("Refreshing the Microsoft token...")

        def work():
            try:
                acc = ms_auth.force_refresh()
                self._say(f"OK: {acc['name']}, valid for about {ms_auth.status()['token_valid_min']} min")
            except ms_auth.AuthError as e:
                self._say(f"Failed: {e}")

        threading.Thread(target=work, daemon=True).start()

    def reload_news(self):
        threading.Thread(target=self.app._load_news, daemon=True).start()
        self._print("Reloading news...")

    def fake_offline(self):
        self.app._hide_news_tab()
        self._print("Hid the News tab, same as when you're offline. Click Reload news to bring it back.")

    def open_config(self):
        open_folder(config_util.config_dir())

    # ---------------- probe ----------------
    def _recall(self, step):
        if not self._history:
            return
        self._hist_i = max(0, min(len(self._history), self._hist_i + step))
        self.probe_var.set(self._history[self._hist_i] if self._hist_i < len(self._history) else "")

    def _probe(self, _e=None):
        src = self.probe_var.get().strip()
        if not src:
            return
        self._history.append(src)
        self._hist_i = len(self._history)
        self.probe_var.set("")
        self._print(f">>> {src}")
        ns = {
            "app": self.app, "cfg": self.app.cfg, "ms_auth": ms_auth, "java_helper": java_helper,
            "config_util": config_util, "ctk": ctk, "os": os, "sys": sys,
        }
        buf = io.StringIO()
        result = None
        error = ""
        try:
            with redirect_stdout(buf), redirect_stderr(buf):
                try:
                    result = eval(src, ns)
                except SyntaxError:
                    exec(src, ns)
        except Exception:
            error = traceback.format_exc().rstrip()

        out = buf.getvalue().rstrip()
        if out:
            self._print(out)
        if result is not None:
            text = repr(result)
            self._print(text if len(text) <= MAX_REPR else text[:MAX_REPR] + " ...")
        if error:
            self._print(error)