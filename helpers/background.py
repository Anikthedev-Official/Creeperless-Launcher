import os
import tkinter as tk
from tkinter import messagebox
from helpers import icons
from helpers.theme import WIN_W, WIN_H


class Background:
    """Wallpaper that fills the window (scaled to cover, centre-cropped)."""

    def __init__(self, canvas, image_id):
        self.canvas = canvas
        self.image_id = image_id
        self.photo = None
        self.on_change = None   # called whenever the wallpaper is redraWINGIWNWINWIWN   im un-ai-ing all these comment im not a professional programmer i just want to make a minecraft launcher
        self._src = None        # original image no lies LIES LIES!
        self._full = None       # rendered window-sized image 
        self._size = (0, 0)
        self._job = None

    def apply(self, path):
        try:
            if icons.HAS_PIL:
                with icons.Image.open(path) as im:
                    self._src = im.convert("RGB").copy()
                self._render()
            else:
                self._src = None
                self._full = None
                self.photo = tk.PhotoImage(file=path)
                self.canvas.itemconfig(self.image_id, image=self.photo)
                self._notify()
            return True
        except Exception as e:
            messagebox.showerror(
                "Image Error",
                f"Could not load image:\n{e}\n\nTip: Run 'sudo apt install python3-pil.imagetk' for JPG/WebP support."
            )
            return False

    def _render(self):
        if self._src is None:
            return
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w < 50 or h < 50:           # window not drawn yet ofc
            w, h = WIN_W, WIN_H
        iw, ih = self._src.size
        scale = max(w / iw, h / ih)
        nw, nh = max(1, int(iw * scale)), max(1, int(ih * scale))
        im = self._src.resize((nw, nh), icons.Image.Resampling.BILINEAR)
        left, top = (nw - w) // 2, (nh - h) // 2
        im = im.crop((left, top, left + w, top + h))
        self._full = im
        self.photo = icons._pil_to_tk(im)
        self.canvas.itemconfig(self.image_id, image=self.photo)
        self._size = (w, h)
        self._notify()

    def region(self, x, y, w, h):
        """Piece of the drawn wallpaper under a rectangle, or None if unavailable."""
        full = self._full
        if full is None:
            return None
        if x < 0 or y < 0 or x + w > full.width or y + h > full.height:
            return None
        return full.crop((x, y, x + w, y + h))

    def _notify(self):
        if self.on_change:
            try:
                self.on_change()
            except Exception:
                pass

    def on_resize(self):
        """Call on every window resize; redraws once the dragging pauses."""
        if self._src is None:
            return
        if self._job:
            self.canvas.after_cancel(self._job)
        self._job = self.canvas.after(120, self._resize_now)

    def _resize_now(self):
        self._job = None
        if (self.canvas.winfo_width(), self.canvas.winfo_height()) != self._size:
            self._render()

    def clear(self):
        self._src = None
        self._full = None
        self.photo = None
        self.canvas.itemconfig(self.image_id, image="")
        self._notify()

    def load_saved(self, cfg, script_dir):
        candidates = []
        if cfg.get("bg_image"):
            candidates.append(cfg["bg_image"])
        for name in ("bg.png", "bg.jpg", "bg.jpeg", "bg.gif", "background.png", "background.jpg"):
            candidates.append(os.path.join(script_dir, name))
        for path in candidates:
            if path and os.path.exists(path) and self.apply(path):
                break