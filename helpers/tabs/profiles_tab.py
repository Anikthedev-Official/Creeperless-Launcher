import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import utils.configutils.configutil as config_util
from helpers.icons import make_profile_icon, encode_file_to_base64_uri, ICON_NAMES
from helpers.theme import (
    BG_PANEL, BG_CARD, BG_INPUT, FG_TEXT, FG_MUTED, ACCENT, PLAY_GREEN, WIN_W
)


class ProfilesTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG_PANEL)
        self.app = app
        self._icon_refs = []

        top = tk.Frame(self, bg=BG_PANEL)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="INSTALLATIONS (launcher_profiles.json)", bg=BG_PANEL, fg=ACCENT, font=("Sans", 10, "bold")).pack(side="left")
        tk.Button(
            top, text="Refresh", bg=BG_INPUT, fg=FG_TEXT, relief="flat",
            font=("Sans", 9), cursor="hand2", command=self.refresh
        ).pack(side="right")

        self.canvas = tk.Canvas(self, bg=BG_PANEL, highlightthickness=0)
        self.scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.list_frame = tk.Frame(self.canvas, bg=BG_PANEL)
        self.list_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._win = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))        
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")

    @property
    def _mc_dir(self):
        return self.app.cfg["mc_dir"]

    def refresh(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        self._icon_refs.clear()

        data = config_util.load_launcher_profiles(self._mc_dir)
        sel_key = data.get("selectedProfile", "")
        profiles = data.get("profiles", {})

        if not profiles:
            tk.Label(self.list_frame, text="No profiles in launcher_profiles.json yet.", bg=BG_PANEL, fg=FG_MUTED).pack(pady=20)
            return

        for key, prof in profiles.items():
            self._build_card(key, prof, key == sel_key)

    def _build_card(self, key, prof, is_active):
        border = ACCENT if is_active else "#2e2e2e"
        card = tk.Frame(self.list_frame, bg=BG_CARD, padx=10, pady=7, highlightthickness=1, highlightbackground=border)
        card.pack(fill="x", pady=4)

        raw_icon = prof.get("icon", "Grass")
        icon_img = make_profile_icon(raw_icon, size=30)
        self._icon_refs.append(icon_img)
        tk.Label(card, image=icon_img, bg=BG_CARD).pack(side="left", padx=(0, 10))

        info = tk.Frame(card, bg=BG_CARD)
        info.pack(side="left", fill="x", expand=True)
        title = f"{'★ ' if is_active else ''}{prof.get('name', 'Unnamed')}"
        tk.Label(info, text=title, bg=BG_CARD, fg="#ffffff", font=("Sans", 10, "bold"), anchor="w").pack(fill="x")
        icon_desc = "Base64 Image" if raw_icon.startswith("data:image") else raw_icon
        sub = f"Version: {prof.get('lastVersionId', '?')}   •   Icon: {icon_desc}"
        tk.Label(info, text=sub, bg=BG_CARD, fg=FG_MUTED, font=("Monospace", 8), anchor="w").pack(fill="x")

        icon_var = tk.StringVar(value=raw_icon if raw_icon in ICON_NAMES else "Grass")
        box = ttk.Combobox(card, textvariable=icon_var, values=ICON_NAMES, state="readonly", width=13, font=("Monospace", 8))
        box.pack(side="left", padx=(0, 4))
        box.bind("<<ComboboxSelected>>", lambda e, k=key, v=icon_var: self._change_icon(k, v.get()))

        tk.Button(
            card, text="Base64", bg=BG_INPUT, fg=FG_TEXT, font=("Sans", 8, "bold"),
            relief="flat", padx=6, pady=3, cursor="hand2",
            command=lambda k=key: self._set_base64_icon(k)
        ).pack(side="left", padx=(0, 4))

        tk.Button(
            card, text="Use", bg=PLAY_GREEN, fg="#ffffff", font=("Sans", 8, "bold"),
            relief="flat", padx=8, pady=3, cursor="hand2",
            command=lambda k=key, ver=prof.get("lastVersionId", ""): self._select(k, ver)
        ).pack(side="left", padx=(0, 4))

        tk.Button(
            card, text="X", bg="#8b2626", fg="#ffffff", font=("Sans", 8, "bold"),
            relief="flat", padx=6, pady=3, cursor="hand2",
            command=lambda k=key: self._delete(k)
        ).pack(side="left")

    # ---- actions ----
    def _change_icon(self, key, new_icon):
        data = config_util.load_launcher_profiles(self._mc_dir)
        if key in data.get("profiles", {}):
            data["profiles"][key]["icon"] = new_icon
            config_util.save_launcher_profiles(data, self._mc_dir)
            self.refresh()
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
                self.refresh()
                self.app.sync_active_icon()
        except Exception as e:
            messagebox.showerror("Base64 Error", f"Failed to encode image:\n{e}")

    def _select(self, key, ver):
        data = config_util.load_launcher_profiles(self._mc_dir)
        data["selectedProfile"] = key
        config_util.save_launcher_profiles(data, self._mc_dir)
        self.app.refresh_installed()
        self.refresh()
        self.app.dock.set_status(f"Selected profile: {ver}")

    def _delete(self, key):
        data = config_util.load_launcher_profiles(self._mc_dir)
        data.get("profiles", {}).pop(key, None)
        if data.get("selectedProfile") == key:
            data["selectedProfile"] = next(iter(data["profiles"]), "")
        config_util.save_launcher_profiles(data, self._mc_dir)
        self.refresh()
        self.app.refresh_installed()