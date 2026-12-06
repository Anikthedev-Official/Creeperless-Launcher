import time
import tkinter as tk
import customtkinter as ctk
from helpers.icons import make_profile_icon
from helpers.dropdown import DropDown
from helpers.theme import (
    BG_INPUT, BG_CARD, FG_TEXT, FG_MUTED, ACCENT, ACCENT_FG, ACCENT_HOVER,
    PLAY_GREEN, PLAY_GREEN_HOVER, PLAY_FG,
    BTN_ALT, BTN_ALT_HOVER, BTN_ALT_FG,
    DOCK_BG, DOCK_FG, DOCK_MUTED,
    STOP_RED, STOP_RED_HOVER, XP_GREEN, XP_DARK
)


class Dock(ctk.CTkFrame):
    """Bottom bar. Stretches with the window; progress area only exists while loading."""

    def __init__(self, parent, app):
        super().__init__(parent, fg_color=DOCK_BG, corner_radius=0)
        self.app = app
        self._val = 0
        self._max = 100
        self._shown = 0.0
        self._samples = []
        self._t_start = time.time()
        self._row_visible = False
        self._bar_visible = False
        self._hide_job = None
        self._install_mode = False
        self._build()
        self.after(30, self._animate)
        self.after(1000, self._tick)


    def _column(self, parent, title):
        col = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)
        ctk.CTkLabel(
            col, text=title, text_color=DOCK_MUTED, font=("Sans", 11, "bold"), anchor="w"
        ).pack(anchor="w")
        return col

    def _combo(self, parent, var, command=None):
        return DropDown(parent, var, command=command)
        
    def _build(self):
        app = self.app

        self.inner = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.inner.pack(fill="x", padx=16, pady=12)


        self.prog_box = ctk.CTkFrame(self.inner, fg_color="transparent", corner_radius=0)
        prog_row = ctk.CTkFrame(self.prog_box, fg_color="transparent", corner_radius=0)
        prog_row.pack(fill="x", pady=(0, 4))
        self.status_label = ctk.CTkLabel(prog_row, text="Ready", text_color=DOCK_FG, font=("Sans", 12, "bold"))
        self.status_label.pack(side="left")
        self.pct_label = ctk.CTkLabel(prog_row, text="0%", text_color=DOCK_FG, font=("Sans", 12, "bold"))
        self.xp_bar = ctk.CTkProgressBar(
            self.prog_box, height=14, corner_radius=7, border_width=0,
            fg_color=XP_DARK, progress_color=XP_GREEN
        )
        self.xp_bar.set(0)


        self.ctrl = ctk.CTkFrame(self.inner, fg_color="transparent", corner_radius=0)
        self.ctrl.pack(fill="x")
        ctrl = self.ctrl

        c1 = self._column(ctrl, "ACCOUNT")
        c1.pack(side="left", padx=(0, 10))
        row1 = ctk.CTkFrame(c1, fg_color="transparent", corner_radius=0)
        row1.pack(pady=(2, 0))
        self.user_var = tk.StringVar(value=app.cfg.get("username", "Anikthedev"))
        self.user_entry = ctk.CTkEntry(
            row1, textvariable=self.user_var, width=130, height=34, corner_radius=8,
            border_width=0, fg_color=BG_INPUT, text_color=FG_TEXT, font=("Monospace", 12)
        )
        self.user_entry.pack(side="left")
        self.account_btn = ctk.CTkButton(
            row1, text="Sign in", width=76, height=34, corner_radius=8,
            fg_color=BTN_ALT, hover_color=BTN_ALT_HOVER, text_color=BTN_ALT_FG,
            font=("Sans", 12, "bold"), command=app.on_account_click
        )
        self.account_btn.pack(side="left", padx=(6, 0))


        c2 = self._column(ctrl, "INSTALLED PROFILE")
        c2.pack(side="left", fill="x", expand=True, padx=(0, 10))
        prof_row = ctk.CTkFrame(c2, fg_color="transparent", corner_radius=0)
        prof_row.pack(fill="x", pady=(2, 0))
        self.active_icon_img = make_profile_icon("Grass", size=26)
        self.active_icon_lbl = tk.Label(prof_row, image=self.active_icon_img, bg=DOCK_BG, bd=0)
        self.active_icon_lbl.pack(side="left", padx=(0, 8))
        self.installed_var = tk.StringVar()
        self.installed_combo = self._combo(prof_row, self.installed_var, lambda v: app.sync_active_icon())
        self.installed_combo.pack(side="left", fill="x", expand=True)

        self.launch_btn = ctk.CTkButton(
            ctrl, text="PLAY", width=120, height=40, corner_radius=10,
            fg_color=PLAY_GREEN, hover_color=PLAY_GREEN_HOVER, text_color=PLAY_FG,
            font=("Sans", 14, "bold"), command=app.on_play_click
        )
        self.launch_btn.pack(side="left", anchor="s", padx=(0, 14))


        c4 = self._column(ctrl, "VANILLA")
        c4.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.remote_var = tk.StringVar()
        self.remote_combo = self._combo(c4, self.remote_var)
        self.remote_combo.pack(fill="x", pady=(2, 0))

        self.install_btn = ctk.CTkButton(
            ctrl, text="INSTALL", width=90, height=40, corner_radius=10,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ACCENT_FG,
            font=("Sans", 12, "bold"), command=app.on_install_click
        )
        self.install_btn.pack(side="left", anchor="s", padx=(0, 8))

        self.of_btn = ctk.CTkButton(
            ctrl, text="+ OPTIFINE", width=110, height=40, corner_radius=10,
            fg_color=BTN_ALT, hover_color=BTN_ALT_HOVER, text_color=BTN_ALT_FG,
            font=("Sans", 12, "bold"), command=app.start_optifine_install
        )
        self.of_btn.pack(side="left", anchor="s")

    def _set_area(self, row, bar):
        """row: show the status row. bar: also show percent + bar."""
        if not row:
            bar = False
        if row and not self._row_visible:
            self.prog_box.pack(fill="x", pady=(0, 10), before=self.ctrl)
            self._row_visible = True
        elif not row and self._row_visible:
            self.prog_box.pack_forget()
            self._row_visible = False
        if bar and not self._bar_visible:
            self.pct_label.pack(side="right")
            self.xp_bar.pack(fill="x")
            self._bar_visible = True
        elif not bar and self._bar_visible:
            self.pct_label.pack_forget()
            self.xp_bar.pack_forget()
            self._bar_visible = False

    def _cancel_hide(self):
        if self._hide_job:
            self.after_cancel(self._hide_job)
            self._hide_job = None

    def _schedule_hide(self, delay=3000):
        self._cancel_hide()
        self._hide_job = self.after(delay, lambda: self._set_area(False, False))


    def set_status(self, text):
        self.status_label.configure(text=text)
        self._set_area(True, self._bar_visible)
        self._schedule_hide()

    def set_progress(self, val, maximum=100, status_text=None):
        now = time.time()
        self._cancel_hide()
        self._set_area(True, True)
        if val < self._val or maximum != self._max: 
            self._samples = []
            self._shown = 0.0
            self._t_start = now
        self._val, self._max = val, maximum
        self._samples.append((now, val))
        if status_text:
            self.status_label.configure(text=status_text)
        self._update_label()
        if maximum > 0 and val >= maximum:
            self._schedule_hide()

    @staticmethod
    def _fmt(n, is_bytes):
        return f"{n / 1048576:.1f} MB" if is_bytes else str(int(n))

    @staticmethod
    def _eta(sec):
        m, s = divmod(int(sec), 60)
        return f"{m}:{s:02d}"

    def _update_label(self):
        now = time.time()
        self._samples = [s for s in self._samples if now - s[0] <= 5] or self._samples[-1:]
        maxv = self._max
        pct = int(self._val / maxv * 100) if maxv > 0 else 0
        is_bytes = maxv > 1_000_000

        parts = [f"{pct}%"]
        if maxv > 1:
            parts.append(f"{self._fmt(self._val, is_bytes)}/{self._fmt(maxv, is_bytes)}")

        speed = 0.0
        if len(self._samples) > 1 and now - self._samples[0][0] > 0.5:
            t0, v0 = self._samples[0]
            speed = (self._val - v0) / (now - t0)
        if speed <= 0 and self._val > 0 and now - self._t_start > 0.5:
            speed = self._val / (now - self._t_start)

        if speed > 0:
            parts.append(f"{speed / 1048576:.1f} MB/s" if is_bytes else f"{speed:.1f}/s")
        if self._val >= maxv > 0:
            parts.append("ETA 0:00")
        elif speed > 0:
            parts.append("ETA " + self._eta((maxv - self._val) / speed))
        else:
            parts.append("ETA --:--")
        self.pct_label.configure(text="  •  ".join(parts))

    def _tick(self):
        if self._bar_visible:
            self._update_label()
        self.after(1000, self._tick)

    def _animate(self):
        if self._bar_visible:
            target = min(1.0, self._val / self._max) if self._max > 0 else 0.0
            diff = target - self._shown
            self._shown = target if abs(diff) < 0.002 else self._shown + diff * 0.2
            self.xp_bar.set(max(0.0, min(1.0, self._shown)))
        self.after(30, self._animate)

    def set_busy(self, busy, status_text=None):
        state = "disabled" if busy else "normal"
        self.launch_btn.configure(state=state)
        if not self._install_mode:
            self.install_btn.configure(state=state)
        self.of_btn.configure(state=state)
        if status_text:
            self.status_label.configure(text=status_text)
            self._set_area(True, self._bar_visible)
        if busy:
            self._cancel_hide()
        else:
            self._schedule_hide()

    def set_play_mode(self, running):
        """running=True -> red STOP button (enabled). False -> PLAY."""
        if running:
            self.launch_btn.configure(
                text="STOP", fg_color=STOP_RED, hover_color=STOP_RED_HOVER, state="normal"
            )
        else:
            self.launch_btn.configure(
                text="PLAY", fg_color=PLAY_GREEN, hover_color=PLAY_GREEN_HOVER, state="normal"
            )

    def set_install_mode(self, running):
        """running=True -> red CANCEL button. False -> normal INSTALL."""
        self._install_mode = running
        if running:
            self.install_btn.configure(
                text="CANCEL", fg_color=STOP_RED, hover_color=STOP_RED_HOVER,
                text_color="#ffffff", state="normal"
            )
        else:
            self.install_btn.configure(
                text="INSTALL", fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ACCENT_FG
            )

    def set_icon(self, icon_str):
        self.active_icon_img = make_profile_icon(icon_str, size=26)
        self.active_icon_lbl.configure(image=self.active_icon_img)

    def set_account(self, name):
        """name -> signed in with Microsoft (name box locked). None -> offline name box."""
        if name:
            self.user_var.set(name)
            self.user_entry.configure(state="disabled", text_color=FG_MUTED)
            self.account_btn.configure(text="Sign out")
        else:
            self.user_entry.configure(state="normal", text_color=FG_TEXT)
            self.user_var.set(self.app.cfg.get("username", "Anikthedev"))
            self.account_btn.configure(text="Sign in")