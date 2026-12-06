import tkinter as tk
from tkinter import messagebox, filedialog

import customtkinter as ctk

import utils.configutils.configutil as config_util
from helpers.dropdown import DropDown
from helpers.icons import make_profile_icon, encode_file_to_base64_uri, ICON_NAMES
from helpers.theme import (
    BG_PANEL, BG_CARD, BG_INPUT, FG_TEXT, FG_MUTED, ACCENT, HEADER_FG, CARD_TITLE, BORDER,
    PLAY_GREEN, PLAY_GREEN_HOVER, PLAY_FG, STOP_RED, STOP_RED_HOVER
)


class ProfilesTab(ctk.CTkFrame):
    def __init__(self, parent, app):
        super().__init__(parent, fg_color=BG_PANEL, corner_radius=0)
        self.app = app
        self._icon_refs = []
        self._rows = []

        top = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        top.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            top, text="INSTALLATIONS (launcher_profiles.json)", text_color=HEADER_FG,
            font=("Sans", 13, "bold")
        ).pack(side="left")
        ctk.CTkButton(
            top, text="Refresh", command=self.refresh, width=90, height=30, corner_radius=8,
            fg_color=BG_INPUT, hover_color=BORDER, text_color=FG_TEXT, font=("Sans", 12)
        ).pack(side="right")

        self.items = ctk.CTkScrollableFrame(
            self, fg_color=BG_PANEL, corner_radius=0,
            scrollbar_button_color=BG_INPUT, scrollbar_button_hover_color=ACCENT
        )
        self.items.pack(fill="both", expand=True)

    @property
    def _mc_dir(self):
        return self.app.cfg["mc_dir"]

    # ---------------- list ----------------
    def refresh(self):
        for w in self._rows:
            w.destroy()
        self._rows = []
        self._icon_refs.clear()

        data = config_util.load_launcher_profiles(self._mc_dir)
        sel_key = data.get("selectedProfile", "")
        profiles = data.get("profiles", {})

        if not profiles:
            lbl = ctk.CTkLabel(
                self.items, text="No profiles in launcher_profiles.json yet.", text_color=FG_MUTED
            )
            lbl.pack(pady=20)
            self._rows.append(lbl)
            return

        for key, prof in profiles.items():
            self._rows.append(self._build_card(key, prof, key == sel_key))

    def _refresh_soon(self):
        """Rebuild after a short delay, so the button that was clicked isn't destroyed mid-click."""
        self.after(150, self.refresh)

    def _btn(self, parent, text, cmd, fg, hover, text_color=FG_TEXT, width=64):
        return ctk.CTkButton(
            parent, text=text, command=cmd, width=width, height=30, corner_radius=8,
            fg_color=fg, hover_color=hover, text_color=text_color, font=("Sans", 12, "bold")
        )

    def _build_card(self, key, prof, is_active):
        card = ctk.CTkFrame(
            self.items, fg_color=BG_CARD, corner_radius=10,
            border_width=2 if is_active else 1,
            border_color=ACCENT if is_active else BORDER
        )
        card.pack(fill="x", pady=4)
        row = ctk.CTkFrame(card, fg_color="transparent", corner_radius=0)
        row.pack(fill="x", padx=10, pady=8)

        raw_icon = prof.get("icon", "Grass")
        icon_img = make_profile_icon(raw_icon, size=34)
        self._icon_refs.append(icon_img)
        tk.Label(row, image=icon_img, bg=BG_CARD, bd=0).pack(side="left", padx=(0, 12))

        info = ctk.CTkFrame(row, fg_color="transparent", corner_radius=0)
        info.pack(side="left", fill="x", expand=True)
        title = f"{'★ ' if is_active else ''}{prof.get('name', 'Unnamed')}"
        ctk.CTkLabel(
            info, text=title, text_color=CARD_TITLE, font=("Sans", 13, "bold"), anchor="w"
        ).pack(fill="x")
        icon_desc = "Base64 Image" if raw_icon.startswith("data:image") else raw_icon
        ctk.CTkLabel(
            info, text=f"Version: {prof.get('lastVersionId', '?')}   •   Icon: {icon_desc}",
            text_color=FG_MUTED, font=("Monospace", 10), anchor="w"
        ).pack(fill="x")

        icon_var = tk.StringVar(value=raw_icon if raw_icon in ICON_NAMES else "Grass")
        dd = DropDown(
            row, icon_var, values=ICON_NAMES, height=30, font=("Monospace", 11),
            command=lambda v, k=key: self._change_icon(k, v)
        )
        dd.configure(width=150)
        dd.pack(side="left", padx=(8, 6))

        self._btn(row, "Base64", lambda k=key: self._set_base64_icon(k),
                  BG_INPUT, BORDER, width=70).pack(side="left", padx=(0, 6))
        self._btn(row, "Use", lambda k=key, ver=prof.get("lastVersionId", ""): self._select(k, ver),
                  PLAY_GREEN, PLAY_GREEN_HOVER, text_color=PLAY_FG, width=60).pack(side="left", padx=(0, 6))
        self._btn(row, "X", lambda k=key: self._delete(k),
                  STOP_RED, STOP_RED_HOVER, text_color="#ffffff", width=36).pack(side="left")
        return card

    # ---------------- actions ----------------
    def _change_icon(self, key, new_icon):
        data = config_util.load_launcher_profiles(self._mc_dir)
        if key in data.get("profiles", {}):
            data["profiles"][key]["icon"] = new_icon
            config_util.save_launcher_profiles(data, self._mc_dir)
            self._refresh_soon()
            self.app.sync_active_icon()

    def _set_base64_icon(self, key):
        path = filedialog.askopenfilename(
            title="Select Image to Encode as Base64 Icon",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.webp"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            uri = encode_file_to_base64_uri(path, max_dim=64)
            data = config_util.load_launcher_profiles(self._mc_dir)
            if key in data.get("profiles", {}):
                data["profiles"][key]["icon"] = uri
                config_util.save_launcher_profiles(data, self._mc_dir)
                self._refresh_soon()
                self.app.sync_active_icon()
        except Exception as e:
            messagebox.showerror("Base64 Error", f"Failed to encode image:\n{e}")

    def _select(self, key, ver):
        data = config_util.load_launcher_profiles(self._mc_dir)
        data["selectedProfile"] = key
        config_util.save_launcher_profiles(data, self._mc_dir)
        self.app.refresh_installed()
        self._refresh_soon()
        self.app.dock.set_status(f"Selected profile: {ver}")

    def _delete(self, key):
        data = config_util.load_launcher_profiles(self._mc_dir)
        data.get("profiles", {}).pop(key, None)
        if data.get("selectedProfile") == key:
            data["selectedProfile"] = next(iter(data["profiles"]), "")
        config_util.save_launcher_profiles(data, self._mc_dir)
        self._refresh_soon()
        self.app.refresh_installed()