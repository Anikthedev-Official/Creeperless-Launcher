import re
import tkinter as tk
from helpers import icons
from helpers.theme import (
    BG_PANEL, BG_CARD, FG_MUTED, ACCENT, PLAY_GREEN, HEADER_FG, CARD_TITLE, BORDER
)

GLASS = 0.72      # how strong the panel tint is: 1.0 = solid, lower = more see-through
PAD = 12
HEADER_H = 38
STEP = 72         # pixels per mouse-wheel notch


def _rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class NewsTab(tk.Frame):
    """Translucent news panel: tinted wallpaper behind, solid cards on top.
    Mouse drag + wheel scrolling, no scrollbar. Placed directly on the root window."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG_PANEL)
        self.app = app
        self.canvas = tk.Canvas(self, bg=BG_PANEL, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self._bg_item = self.canvas.create_image(0, 0, anchor="nw")
        self._hdr_item = self.canvas.create_text(
            PAD + 2, 20, text="MINECRAFT JAVA NEWS & PATCH NOTES", anchor="w",
            fill=HEADER_FG, font=("Sans", 10, "bold")
        )
        self._cards = []        # (frame, window_id, body_label_or_None)
        self._content_h = 0
        self._glass = None
        self._job = None
        self._drag_last_y = 0
        self._bound = set()

        self._bind_events(self.canvas)
        self._bound.add(str(self.canvas))
        self.canvas.bind("<Configure>", lambda e: self._schedule_refresh())

    # ---- content ----
    def populate(self, items):
        for frame, _wid, _lbl in self._cards:
            frame.destroy()
        self.canvas.delete("card")
        self._cards = []
        self._bound = {str(self.canvas)}

        for item in items or []:
            card = tk.Frame(self.canvas, bg=BG_CARD, padx=12, pady=8,
                            highlightthickness=1, highlightbackground=BORDER)
            top = tk.Frame(card, bg=BG_CARD)
            top.pack(fill="x")
            tk.Label(top, text=item["title"], bg=BG_CARD, fg=CARD_TITLE,
                     font=("Sans", 10, "bold")).pack(side="left")
            badge_bg = PLAY_GREEN if item["type"] == "release" else ACCENT
            tk.Label(top, text=item["type"].upper(), bg=badge_bg, fg="#ffffff",
                     font=("Monospace", 8, "bold"), padx=6, pady=1).pack(side="right")

            lbl = None
            body = re.sub(r"<[^>]+>", "", item["body"]).strip()
            if body:
                lbl = tk.Label(card, text=body, bg=BG_CARD, fg=FG_MUTED,
                               font=("Sans", 9), justify="left")
                lbl.pack(anchor="w", pady=(4, 0))

            wid = self.canvas.create_window(PAD, 0, window=card, anchor="nw", tags="card")
            self._cards.append((card, wid, lbl))
            self._bind_tree(card)

        self._schedule_refresh()

    # ---- layout + glass ----
    def _schedule_refresh(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(80, self.refresh_glass)

    def refresh_glass(self):
        """Re-lay out the cards and redraw the translucent backdrop."""
        self._job = None
        if not self.winfo_ismapped():
            return
        self._relayout()
        self._rebuild_glass()

    def _relayout(self):
        w = self.canvas.winfo_width()
        if w < 50:
            return
        card_w = w - 2 * PAD
        wrap = max(120, card_w - 40)
        for _card, _wid, lbl in self._cards:
            if lbl is not None:
                lbl.configure(wraplength=wrap)
        self.update_idletasks()

        y = HEADER_H
        for card, wid, _lbl in self._cards:
            h = card.winfo_reqheight()
            self.canvas.coords(wid, PAD, y)
            self.canvas.itemconfigure(wid, width=card_w, height=h)
            y += h + 8
        self._content_h = y + PAD
        view_h = max(1, self.canvas.winfo_height())
        self.canvas.configure(scrollregion=(0, 0, w, max(self._content_h, view_h)))
        self._after_scroll()

    def _rebuild_glass(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        glass = None
        if icons.HAS_PIL and w > 20 and h > 20:
            top = self.winfo_toplevel()
            x = self.winfo_rootx() - top.winfo_rootx()
            y = self.winfo_rooty() - top.winfo_rooty()
            region = self.app.background.region(x, y, w, h)
            if region is not None:
                from PIL import Image, ImageDraw
                tint = Image.new("RGB", (w, h), _rgb(BG_PANEL))
                img = Image.blend(region, tint, GLASS)
                ImageDraw.Draw(img).rectangle([0, 0, w - 1, h - 1], outline=_rgb(BORDER))
                glass = icons._pil_to_tk(img)
        self._glass = glass  # keep a reference
        self.canvas.itemconfigure(self._bg_item, image=glass if glass else "")

    def _after_scroll(self):
        """Keep the backdrop and header pinned while the cards scroll."""
        y = self.canvas.canvasy(0)
        self.canvas.coords(self._bg_item, 0, y)
        self.canvas.coords(self._hdr_item, PAD + 2, y + 20)

    # ---- scrolling ----
    def _bind_events(self, widget):
        widget.bind("<ButtonPress-1>", self._on_press, add="+")
        widget.bind("<B1-Motion>", self._on_drag, add="+")
        widget.bind("<MouseWheel>", self._on_wheel, add="+")
        widget.bind("<Button-4>", lambda e: self._move_by(-STEP), add="+")
        widget.bind("<Button-5>", lambda e: self._move_by(STEP), add="+")

    def _bind_tree(self, root_widget):
        if str(root_widget) not in self._bound:
            self._bound.add(str(root_widget))
            self._bind_events(root_widget)
        for child in root_widget.winfo_children():
            self._bind_tree(child)

    def _on_press(self, event):
        self._drag_last_y = event.y_root

    def _on_drag(self, event):
        dy = self._drag_last_y - event.y_root
        self._drag_last_y = event.y_root
        if dy:
            self._move_by(dy)

    def _on_wheel(self, event):
        if not event.delta:
            return
        steps = int(-event.delta / 120) or (-1 if event.delta > 0 else 1)
        self._move_by(steps * STEP)

    def _move_by(self, dy):
        view_h = max(1, self.canvas.winfo_height())
        if self._content_h <= view_h:
            return
        top = self.canvas.canvasy(0)
        new_top = min(self._content_h - view_h, max(0.0, top + dy))
        self.canvas.yview_moveto(new_top / self._content_h)
        self._after_scroll()