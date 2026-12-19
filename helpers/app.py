import os
import inspect
import threading
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
import mc_core
import utils.versionutils.get_version as version_util
import utils.versionutils.install_version_util as version_util2
import utils.configutils.configutil as config_util
import utils.LPUtil.LauncherProfileUtil as lp_util
import utils.getutil.getutil as get_util
import webbrowser
from helpers import ms_auth
from helpers import java_installer
from helpers import process_helper, download_helper, java_helper
from helpers.background import Background
from helpers.dock import Dock
from helpers.window_chrome import WindowChrome
from helpers.theme import (
    BG_DARK, BG_PANEL, BG_INPUT, FG_TEXT, FG_MUTED, HEADER_FG,
    ACCENT, ACCENT_FG, ACCENT_HOVER, PLAY_GREEN, PLAY_GREEN_HOVER, PLAY_FG,
    STOP_RED, STOP_RED_HOVER,
    NAV_BG, NAV_BTN, NAV_FG, BORDER,
    WIN_W, WIN_H, MIN_W, MIN_H, TB_H, setup_styles
)
from helpers.tabs.news_tab import NewsTab
from helpers.tabs.profiles_tab import ProfilesTab
from helpers.tabs.console_tab import ConsoleTab
from helpers.tabs.settings_tab import SettingsTab
from helpers.tabs.dev_tab import DevTab



class MCLauncherGUI:
    def __init__(self, root):
        self.root = root
        self.root.withdraw()   # build hidden, so the system title bar can be removed before it shows
        self.root.title("CreeperLess Launcher")
        self.root.geometry(f"{WIN_W}x{WIN_H}")
        self.root.minsize(MIN_W, MIN_H)
        self.root.resizable(True, True)
        self.root.configure(bg=BG_DARK)
        

        self.cfg = config_util.load_launcher_config()
        self.script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        # set CREEPERLESS_NATIVE=1 to keep the normal system title bar ugh i sound ai ai 
        self.use_chrome = bool(self.cfg.get("custom_titlebar", True)) and not os.environ.get("CREEPERLESS_NATIVE")
        self.dev_mode = bool(self.cfg.get("dev_mode")) or bool(os.environ.get("CREEPERLESS_DEV"))
        self.manifest_versions = []
        self.news_items = []
        self.is_busy = False
        self.game_running = False
        self.cancelled = False
        self.installing = False
        self.install_cancelled = False
        self.panel_open = True
        self.active_tab = "news"
        self._last_tab = "news"
        self.ms_signed_in = False
        self._ms_busy = False
        self._ms_cancel = threading.Event()
        self._ms_win = None

        setup_styles()
        self._build_ui()
        self.apply_opacity(self.cfg.get("opacity", 0.95))
        self.root.bind("<Escape>", lambda e: self._hide_panel() if self.panel_open else None)
        self.background.load_saved(self.cfg, self.script_dir)
        self.refresh_installed()
        self.profiles_tab.refresh()

        threading.Thread(target=self._load_manifest, daemon=True).start()
        threading.Thread(target=self._load_news, daemon=True).start()
        threading.Thread(target=self._ms_restore, daemon=True).start()

        self._start_chrome()
    # ================= Microsoft account =================
    def on_account_click(self):
        if self.ms_signed_in:
            ms_auth.sign_out()
            self.ms_signed_in = False
            self.dock.set_account(None)
            self.dock.set_status("Signed out")
        else:
            self.start_ms_login()

    def _ms_restore(self):
        """On startup: show the saved Microsoft account, then refresh its token quietly."""
        saved = ms_auth.load_saved()
        if not saved:
            return
        self.ms_signed_in = True
        self.root.after(0, lambda: self.dock.set_account(saved["name"]))
        try:
            ms_auth.ensure_valid()
        except ms_auth.AuthError as e:
            if not e.network:           # offline is fine, the token refreshes when you play
                self.log(f"[Microsoft] {e}")
                self.ms_signed_in = False
                self.root.after(0, lambda: self.dock.set_account(None))

    def start_ms_login(self):
        if self._ms_busy:
            return
        self._ms_busy = True
        self._ms_cancel = threading.Event()
        self.dock.set_status("Contacting Microsoft...")
        threading.Thread(target=self._ms_login_worker, daemon=True).start()

    def _ms_login_worker(self):
        try:
            flow = ms_auth.start_device_flow()
            self.root.after(0, lambda: self._ms_show_code(flow))
            acc = ms_auth.sign_in(flow, self._ms_cancel)
            self.root.after(0, lambda: self._ms_done(acc))
        except ms_auth.AuthError as e:
            self.root.after(0, lambda m=str(e): self._ms_failed(m))
        except Exception as e:
            self.root.after(0, lambda m=f"Unexpected error: {e}": self._ms_failed(m))
        finally:
            self._ms_busy = False

    def _ms_show_code(self, flow):
        code = flow["user_code"]
        url = flow.get("verification_uri") or "https://www.microsoft.com/link"

        win = ctk.CTkToplevel(self.root)
        win.title("Sign in with Microsoft")
        win.geometry("440x290")
        win.resizable(False, False)
        win.configure(fg_color=BG_PANEL)
        win.transient(self.root)
        win.protocol("WM_DELETE_WINDOW", self._ms_cancel_login)
        self._ms_win = win

        ctk.CTkLabel(win, text="On any device, open", text_color=FG_MUTED, font=("Sans", 12)).pack(pady=(20, 0))
        ctk.CTkLabel(win, text=url, text_color=HEADER_FG, font=("Sans", 15, "bold")).pack()
        ctk.CTkLabel(win, text="and enter this code:", text_color=FG_MUTED, font=("Sans", 12)).pack(pady=(12, 0))
        ctk.CTkLabel(win, text=code, text_color=FG_TEXT, font=("Monospace", 30, "bold")).pack(pady=(4, 14))

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(code)

        row = ctk.CTkFrame(win, fg_color="transparent")
        row.pack()
        for text, cmd, fg, hov in (
            ("Copy code", copy, BG_INPUT, BORDER),
            ("Open page", lambda: webbrowser.open(url), PLAY_GREEN, PLAY_GREEN_HOVER),
            ("Cancel", self._ms_cancel_login, STOP_RED, STOP_RED_HOVER),
        ):
            ctk.CTkButton(
                row, text=text, command=cmd, width=110, height=36, corner_radius=8,
                fg_color=fg, hover_color=hov, text_color=PLAY_FG, font=("Sans", 12, "bold")
            ).pack(side="left", padx=5)

        ctk.CTkLabel(win, text="Waiting for you to finish in the browser...",
                     text_color=FG_MUTED, font=("Sans", 11)).pack(pady=(16, 0))
        webbrowser.open(url)
        win.after(250, win.lift)

    def _ms_close_win(self):
        if self._ms_win is not None:
            try:
                self._ms_win.destroy()
            except Exception:
                pass
            self._ms_win = None

    def _ms_cancel_login(self):
        self._ms_cancel.set()
        self._ms_close_win()
        self.dock.set_status("Sign-in cancelled")

    def _ms_done(self, acc):
        self._ms_close_win()
        self.ms_signed_in = True
        self.dock.set_account(acc["name"])
        self.dock.set_status(f"Signed in as {acc['name']}")

    def _ms_failed(self, msg):
        self._ms_close_win()
        if self._ms_cancel.is_set():
            return
        self.dock.set_status("Microsoft sign-in failed")
        messagebox.showerror("Microsoft sign-in", msg)
    # this was a beutiful ui comment but NO IM NOT GOIGN TTO BE AI LIKE
    def _build_ui(self):
        # everything lives in `boxy` so a titlle bar above it just shifts it down maybe
        self.body = tk.Frame(self.root, bg=BG_DARK)
        self.body.place(x=0, y=0, relwidth=1, relheight=1)

        self.bg_canvas = tk.Canvas(self.body, bg=BG_DARK, highlightthickness=0)
        self.bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        bg_image_id = self.bg_canvas.create_image(0, 0, anchor="nw")
        self.background = Background(self.bg_canvas, bg_image_id)

        title = "CREEPERLESS LAUNCHER"
        subtitle = "Minecraft: Java Edition Launcher"
        self.bg_canvas.create_text(22, 23, text=title, anchor="w", fill="#000000", font=("Monospace", 17, "bold"))
        self.bg_canvas.create_text(20, 21, text=title, anchor="w", fill="#ffffff", font=("Monospace", 17, "bold"))
        self.bg_canvas.create_text(21, 44, text=subtitle, anchor="w", fill="#000000", font=("Monospace", 9, "bold"))
        self.bg_canvas.create_text(20, 43, text=subtitle, anchor="w", fill="#e0e0e0", font=("Monospace", 9, "bold"))

        nav_bar = ctk.CTkFrame(
            self.body, fg_color=NAV_BG, corner_radius=12, border_width=1, border_color=BORDER
        )
        nav_bar.place(relx=1.0, x=-20, y=13, anchor="ne")

        self.toggle_btn = ctk.CTkButton(
            nav_bar, text="✕", width=34, height=28, corner_radius=8,
            fg_color=NAV_BTN, hover_color=ACCENT, text_color=NAV_FG,
            font=("Sans", 12, "bold"), command=self.toggle_panel
        )
        self.toggle_btn.pack(side="left", padx=(6, 8), pady=5)

        self.nav_buttons = {}
        nav_items = [("news", "News"), ("profiles", "Installations"), ("log", "Console"), ("settings", "Settings")]
        if self.dev_mode:
            nav_items.append(("dev", "Dev"))
        for tab_id, label in nav_items:
            btn = ctk.CTkButton(
                nav_bar, text=label, width=80, height=28, corner_radius=8,
                fg_color=NAV_BTN, hover_color=BG_INPUT, text_color=NAV_FG,
                font=("Sans", 12, "bold"),
                command=lambda t=tab_id: self.switch_tab(t, toggle=True)
            )
            btn.pack(side="left", padx=3, pady=5)
            self.nav_buttons[tab_id] = btn
        # solid panel for buttonssssssssssssssssssss ugh
        self.center = tk.Frame(self.body, bg=BG_PANEL, padx=12, pady=10, highlightthickness=1, highlightbackground=BORDER)

        self.dock = Dock(self.body, self)
        self.news_tab = NewsTab(self.body, self)          
        self.profiles_tab = ProfilesTab(self.center, self)
        self.console_tab = ConsoleTab(self.center)
        self.settings_tab = SettingsTab(self.center, self)
        self.tabs = {
            "profiles": self.profiles_tab,
            "log": self.console_tab,
            "settings": self.settings_tab,
        }
        if self.dev_mode:
            self.dev_tab = DevTab(self.center, self)
            self.tabs["dev"] = self.dev_tab
        self.background.on_change = self.news_tab.refresh_glass

        self.dock.place(x=0, rely=1.0, anchor="sw", relwidth=1)
        self.dock.bind("<Configure>", self._fit_center, add="+")
        self.body.bind("<Configure>", self._on_body_resize)
        self.switch_tab("news")
        self.root.after(50, self._fit_center)
        self.chrome = WindowChrome(self.root, self.root.title(), (MIN_W, MIN_H))

    # tity bar stuff
    def _start_chrome(self):
        """Hide the system title bar while the window is still hidden, then show it."""
        # fallbacks if the clean method fails; add override with CREEPERLESS_OVERRIDE=1 bleh bleh bleh
        self._chrome_modes = ["splash"] + (["override"] if os.environ.get("CREEPERLESS_OVERRIDE") else [])
        if self.use_chrome:
            try:
                self.chrome.enable("motif")
            except Exception as e:
                self.chrome.why = str(e)
        self.root.deiconify()
        if self.use_chrome:
            self.root.after(400, self._verify_chrome)

    def _verify_chrome(self):
        """Show our bar only once the system confirms its own bar is gone."""
        top = self.chrome.frame_top()
        if top <= 8:
            self.chrome.show()
            self.body.place(x=0, y=TB_H, relwidth=1, relheight=1, height=-TB_H)
            self.root.minsize(MIN_W, MIN_H + TB_H)
            self.root.after(80, self._fit_center)
            if self.chrome.mode in ("splash", "override"):
                self.log(f"[Window] Custom title bar active ({self.chrome.mode} mode: no minimise button)")
            return
        if self._chrome_modes:
            mode = self._chrome_modes.pop(0)
            self.log(f"[Window] System bar still there, trying '{mode}' mode...")
            self.chrome.enable(mode)
            self.root.after(500, self._verify_chrome)
            return
        why = self.chrome.why or f"the system still draws a {top}px title bar"
        self.log(f"[Window] Keeping the system title bar: {why}")
        self.dock.set_status("Using the system title bar, see Console tab")

    # laylayt (layout) stuff
    def _on_body_resize(self, event):
        if event.widget is not self.body:   # ignore child support events
            return
        self._fit_center()
        self.background.on_resize()

    def _panel(self):
        return self.news_tab if self.active_tab == "news" else self.center

    def _fit_center(self, _event=None):
        """Dock shrinks/grows, the open panel fills whatever is left."""
        if not self.panel_open:
            return
        body_h = self.body.winfo_height()
        if body_h < 100:   # not drawn yet or idk
            body_h = WIN_H
        h = max(150, body_h - self.dock.winfo_reqheight() - 17 - 64)
        self._panel().place_configure(height=h)

 
    def toggle_panel(self):
        if self.panel_open:
            self._hide_panel()
            return
        tab = self._last_tab
        if tab == "news" and not self.nav_buttons["news"].winfo_ismapped():
            tab = "profiles"
        self.switch_tab(tab)

        def _style_nav(self, active):
         for tid, btn in self.nav_buttons.items():
            if tid == active:
                btn.configure(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ACCENT_FG)
            else:
                btn.configure(fg_color=NAV_BTN, hover_color=BG_INPUT, text_color=NAV_FG)

    def _style_nav(self, active):
        for tid, btn in self.nav_buttons.items():
            if tid == active:
                btn.configure(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ACCENT_FG)
            else:
                btn.configure(fg_color=NAV_BTN, hover_color=BG_INPUT, text_color=NAV_FG)

    def _hide_panel(self):
        """Hide the panel so the wallpaper shows."""
        self.panel_open = False
        self.active_tab = None
        self.center.place_forget()
        self.news_tab.place_forget()
        self.toggle_btn.configure(text="☰")
        self._style_nav(None)

    def switch_tab(self, tab_id, toggle=False):
        if toggle and self.panel_open and self.active_tab == tab_id:
            self._hide_panel()
            return
        self.panel_open = True
        self.active_tab = tab_id
        self._last_tab = tab_id
        self.toggle_btn.configure(text="✕")
        self._style_nav(tab_id)

        if tab_id == "news":
            self.center.place_forget()
            self.news_tab.place(x=20, y=64, relwidth=1, width=-40, height=300)
            self._fit_center()
            self.root.after(30, self.news_tab.refresh_glass)
        else:
            self.news_tab.place_forget()
            self.center.place(x=20, y=64, relwidth=1, width=-40, height=300)
            for frame in self.tabs.values():
                frame.pack_forget()
            self.tabs[tab_id].pack(fill="both", expand=True)
            self._fit_center()
    def apply_opacity(self, value):
        try:
            self.root.attributes("-alpha", max(0.5, min(1.0, float(value))))
        except (tk.TclError, ValueError):
            pass

    # jsut to be fucking safe shut up copilot i dont want your ai sugesstions
    def log(self, msg):
        self.root.after(0, lambda: self.console_tab.append(msg))

    def set_progress(self, val, maximum=100, status_text=None):
        self.root.after(0, lambda: self.dock.set_progress(val, maximum, status_text))

    def set_busy(self, busy, status_text=None):
        self.is_busy = busy
        self.root.after(0, lambda: self.dock.set_busy(busy, status_text))

    # refresh ===(=====>
    def refresh_installed(self):
        mc_dir = self.cfg["mc_dir"]
        versions = version_util.get_installed_versions(mc_dir)
        dock = self.dock
        dock.installed_combo["values"] = versions
        active = lp_util.get_selected_profile_version(mc_dir)
        if active and active in versions:
            dock.installed_var.set(active)
        elif versions and dock.installed_var.get() not in versions:
            dock.installed_var.set(versions[0])
        elif not versions:
            dock.installed_var.set("")
        self.sync_active_icon()

    def sync_active_icon(self):
        ver = self.dock.installed_var.get().strip()
        data = config_util.load_launcher_profiles(self.cfg["mc_dir"])
        icon_str = "Diamond_Block" if "optifine" in ver.lower() else "Grass"
        for prof in data.get("profiles", {}).values():
            if prof.get("lastVersionId") == ver:
                icon_str = prof.get("icon", icon_str)
                break
        self.dock.set_icon(icon_str)

    def _update_remote_dropdown(self):
        show_all = self.cfg.get("show_snapshots", False)
        items = [v["id"] for v in self.manifest_versions if show_all or v.get("type") == "release"]
        self.dock.remote_combo["values"] = items
        if items and self.dock.remote_var.get() not in items:
            self.dock.remote_var.set(items[0])

    def on_settings_saved(self, new_dir):
        self._update_remote_dropdown()
        self.refresh_installed()
        self.profiles_tab.refresh()
        self.dock.set_status(f"Settings saved — using {new_dir}")

    # data became remote 
    def _load_manifest(self):
        try:
            self.manifest_versions = get_util.get_manifest()
            self.root.after(0, self._update_remote_dropdown)
        except Exception as e:
            self.log(f"[Manifest Error] {e}")

    def _load_news(self):
        show_snaps = bool(self.cfg.get("show_snapshots", False))
        try:
            items = get_util.get_minecraft_news(limit=120, include_snapshots=show_snaps)
            if not items:
                raise RuntimeError("empty news feed")
            self.news_items = items
            self.root.after(0, lambda: self._show_news_tab(items))
        except Exception as e:
            self.log(f"[News Error] {e}")
            self.root.after(0, self._hide_news_tab)

    def _show_news_tab(self, items):
        self.nav_buttons["news"].pack(side="left", padx=2, before=self.nav_buttons["profiles"])
        self.news_tab.populate(items)

    def _hide_news_tab(self):
        """No internet: drop the News button, and the panel too if News was open."""
        self.nav_buttons["news"].pack_forget()
        if self.active_tab == "news":
            self._hide_panel()

    # WHO WANTS A COMMENT OF CANCEL AND INSTALL BUTTON!
    def on_install_click(self):
        if self.installing:
            self.cancel_install()
        else:
            self.start_install()

    def cancel_install(self):
        self.install_cancelled = True
        download_helper.CANCEL.set()
        self.log("[Cancel] Cancelling install...")
        self.dock.status_label.configure(text="Cancelling...")
        process_helper.kill_children()  
# also stops the OptiFine java installer WHYYYYYYYYYYYYYYYYYYYYYYYYYYYYy

    def _begin_install(self):
        download_helper.CANCEL.clear()
        self.install_cancelled = False
        self.installing = True
        self.root.after(0, lambda: self.dock.set_install_mode(True))

    def _end_install(self):
        self.installing = False
        self.root.after(0, lambda: self.dock.set_install_mode(False))

    def start_install(self):
        if self.is_busy:
            return
        ver_id = self.dock.remote_var.get().strip()
        if ver_id:
            threading.Thread(target=self._run_install, args=(ver_id,), daemon=True).start()

    def _run_install(self, ver_id):
        mc_dir = self.cfg["mc_dir"]
        self.set_busy(True, f"Installing Minecraft {ver_id}...")
        self._begin_install()
        self.set_progress(0, 100, f"Fetching metadata for {ver_id}...")
        try:
            version_util2.install_version(
                ver_id, mc_dir=mc_dir, log_cb=self.log,
                progress_cb=lambda d, t: self.set_progress(d, t, f"Downloading {ver_id}...")
            )
            self.set_progress(1, 1, f"Installed {ver_id}!")
            self.root.after(0, self.refresh_installed)
            self.root.after(0, self.profiles_tab.refresh)
            msg = f"Ready — {ver_id} installed"
        except Exception as e:
            if self.install_cancelled:
                self.log("[Cancel] Install cancelled. Click INSTALL to resume.")
                msg = "Install cancelled"
            else:
                self.log(f"[Install Error] {e}")
                msg = "Install failed — check Console tab"
        finally:
            self._end_install()
        self.set_busy(False, msg)

    def start_optifine_install(self):
        if self.is_busy:
            return
        ver_id = self.dock.remote_var.get().strip()
        if not ver_id:
            messagebox.showwarning("Select Version", "Select a Minecraft version in the Vanilla dropdown first.")
            return
        self.switch_tab("log")
        threading.Thread(target=self._run_optifine, args=(ver_id,), daemon=True).start()

    def _run_optifine(self, ver_id):
        mc_dir = self.cfg["mc_dir"]
        self.set_busy(True, f"Auto-downloading OptiFine for {ver_id}...")
        self._begin_install()
        self.set_progress(0, 100, f"Checking optifine.net for {ver_id}...")
        try:
            version_util2.download_and_install_optifine(
                ver_id, mc_dir=mc_dir, log_cb=self.log,
                progress_cb=lambda d, t: self.set_progress(d, t, f"Downloading base {ver_id} files...")
            )
            self.set_progress(1, 1, f"OptiFine {ver_id} installed!")
            self.root.after(0, self.refresh_installed)
            self.root.after(0, self.profiles_tab.refresh)
            msg = f"Ready — OptiFine {ver_id} installed"
        except Exception as e:
            if self.install_cancelled:
                self.log("[Cancel] OptiFine install cancelled.")
                msg = "Install cancelled"
            else:
                self.log(f"[OptiFine Error] {e}")
                msg = "OptiFine install failed — check Console"
        finally:
            self._end_install()
        self.set_busy(False, msg)


    def on_play_click(self):
        if self.game_running:
            self.cancel_game()
        else:
            self.start_launch()

    def start_launch(self):
        if self.is_busy:
            return
        ver_id = self.dock.installed_var.get().strip()
        if not ver_id:
            messagebox.showwarning("Select Version", "Pick an installed version first.")
            return
        need = java_helper.missing_major(self.cfg["mc_dir"], ver_id, self.cfg)
        if need and not messagebox.askyesno(
            "Java needed",
            f"{ver_id} needs Java {need}, which isn't installed.\n\n"
            "Download it now? (about 50 MB, one time, saved inside the launcher's own folder)"
        ):
            return
        user = self.dock.user_var.get().strip() or self.cfg.get("username", "Anikthedev")
        self.cfg["username"] = user
        config_util.save_launcher_config(self.cfg)

        self.switch_tab("log")
        threading.Thread(target=self._run_launch, args=(ver_id, user), daemon=True).start()

    def cancel_game(self):
        self.cancelled = True
        self.log("[Cancel] Stopping game...")
        if not process_helper.kill_children():
            self.log("[Cancel] No running game process found.")

    def _run_launch(self, ver_id, user):
        mc_dir = self.cfg["mc_dir"]
        ram = self.cfg.get("ram_gb", "4")
        jvm = java_helper.effective_jvm_args(self.cfg)

        # download the Java this version needs, if it's missing
        need = java_helper.missing_major(mc_dir, ver_id, self.cfg)
        if need:
            self.set_busy(True, f"Downloading Java {need}...")
            self._begin_install()          # turns INSTALL into CANCEL
            try:
                java_installer.install(
                    need, log_cb=self.log,
                    progress_cb=lambda d, t: self.set_progress(d, t, f"Downloading Java {need}...")
                )
            except Exception as e:
                if self.install_cancelled:
                    msg = "Java download cancelled"
                else:
                    self.log(f"[Java] {e}")
                    msg = "Java download failed, see Console"
                self._end_install()
                self.set_busy(False, msg)
                return
            self._end_install()

        java, note = java_helper.java_for_version(mc_dir, ver_id, self.cfg)
        self.log(f"[Java] {java} ({note})")

        auth = None
        if self.ms_signed_in:
            self.set_busy(True, "Checking your Microsoft login...")
            try:
                auth = ms_auth.ensure_valid()
                user = auth["name"]
            except ms_auth.AuthError as e:
                self.log(f"[Microsoft] {e}")
                self.set_busy(False, "Microsoft login problem: sign in again")
                return

        self.cancelled = False
        self.game_running = True
        self.set_busy(True, f"Running Minecraft {ver_id}...")
        self.root.after(0, lambda: self.dock.set_play_mode(True))
        try:
            params = inspect.signature(mc_core.launch_game).parameters
            kwargs = dict(username=user, ram_gb=ram, mc_dir=mc_dir, extra_jvm_args=jvm, log_cb=self.log)
            if "java_path" in params:
                kwargs["java_path"] = java
            else:
                java_helper.use_java(java)   # mc_core has no java_path: PATH override instead
            if auth:
                if {"uuid", "access_token", "user_type"} <= set(params):
                    kwargs.update(uuid=auth["uuid"], access_token=auth["mc_token"], user_type="msa")
                else:
                    self.log("[Microsoft] mc_core.launch_game has no uuid/access_token/user_type "
                             "parameters yet, so the game starts without your Microsoft login.")
            mc_core.launch_game(ver_id, **kwargs)
            self.root.after(0, self.profiles_tab.refresh)
            if self.cancelled:
                self.log("[Cancel] Game stopped.")
        except Exception as e:
            if self.cancelled:
                self.log("[Cancel] Game stopped.")
            else:
                self.log(f"[Launch Error] {e}")
        finally:
            self.game_running = False
            self.set_busy(False, "Ready")
            self.root.after(0, lambda: self.dock.set_play_mode(False))