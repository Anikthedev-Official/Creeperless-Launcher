import shutil
import subprocess
import tkinter as tk
import customtkinter as ctk
from helpers.platform_helper import IS_WINDOWS, IS_MAC
from helpers.app_icon import asset
from helpers.theme import NAV_BG, NAV_BTN, NAV_FG, BG_DARK, BORDER, TB_H

EDGE = 5
CORNER = 12
WIN_RADIUS = 12
CLOSE_RED = "#e81123"

if IS_WINDOWS:
    CURSORS = {
        "n": "size_ns", "s": "size_ns", "e": "size_we", "w": "size_we",
        "nw": "size_nw_se", "se": "size_nw_se", "ne": "size_ne_sw", "sw": "size_ne_sw",
    }
else:
    CURSORS = {
        "n": "top_side", "s": "bottom_side", "e": "right_side", "w": "left_side",
        "nw": "top_left_corner", "ne": "top_right_corner",
        "sw": "bottom_left_corner", "se": "bottom_right_corner",
    }

_CTRL_GLYPHS = {
    "min": "─",
    "max": "□",
    "restore": "❐",
    "close": "✕",
}


class _CtrlButton(ctk.CTkButton):
    """Rounded CustomTkinter minimise / maximise / restore / close button."""

    def __init__(self, parent, kind, command, bg, fg, hover_bg, hover_fg):
        self.kind = kind
        self._fg = fg
        self._hover_fg = hover_fg
        btn_h = max(20, TB_H - 12)
        super().__init__(
            parent,
            text=_CTRL_GLYPHS.get(kind, ""),
            width=36,
            height=btn_h,
            corner_radius=8,
            fg_color="transparent",
            hover_color=hover_bg,
            text_color=fg,
            font=("Sans", 11, "bold"),
            command=command,
        )
        self.bind("<Enter>", lambda e: self.configure(text_color=self._hover_fg))
        self.bind("<Leave>", lambda e: self.configure(text_color=self._fg))

    def set_kind(self, kind):
        self.kind = kind
        self.configure(text=_CTRL_GLYPHS.get(kind, ""))


class WindowChrome:
    """Custom rounded CTk title bar + notch-free edge/corner resizing for a borderless window."""

    def __init__(self, root, title, min_size):
        self.root = root
        self.title = title
        self.min_w, self.min_h = min_size
        self.maximized = False
        self.mode = ""           # which method hid the system bar
        self.why = ""            # reason the last attempt failed
        self._manual = False     # splash / overrideredirect: we move and maximise by hand
        self._shown = False
        self._normal_geo = ""
        self._drag = (0, 0)
        self._rs = None
        self._hover_edge = ""
        self._build()

    # ---------- build ----------
    def _build(self):
        root = self.root
        self._bar_wrap = tk.Frame(root, bg=BG_DARK)
        bar = ctk.CTkFrame(
            self._bar_wrap,
            fg_color=NAV_BG,
            bg_color=BG_DARK,
            corner_radius=WIN_RADIUS,
            border_width=1,
            border_color=BORDER,
            height=TB_H - 4,
        )
        self.bar = bar
        bar.pack(fill="both", expand=True, padx=4, pady=(4, 0))
        bar.pack_propagate(False)

        self._icon_img = None
        self.icon_lbl = tk.Label(bar, bg=NAV_BG, bd=0)
        png = asset("icon.png")
        if png:
            try:
                from PIL import Image
                from helpers.icons import _pil_to_tk
                with Image.open(png) as im:
                    im = im.convert("RGBA").resize((18, 18), Image.Resampling.LANCZOS)
                    self._icon_img = _pil_to_tk(im)
                self.icon_lbl.configure(image=self._icon_img)
                self.icon_lbl.pack(side="left", padx=(10, 0))
            except Exception:
                pass
        self.title_lbl = tk.Label(bar, text=self.title, bg=NAV_BG, fg=NAV_FG, font=("Sans", 9, "bold"))
        self.title_lbl.pack(side="left", padx=(8, 14))
        self.btn_close = _CtrlButton(bar, "close", self.close, NAV_BG, NAV_FG, CLOSE_RED, "#ffffff")
        self.btn_close.pack(side="right", padx=(2, 6), pady=3)
        self.btn_max = _CtrlButton(bar, "max", self.toggle_maximize, NAV_BG, NAV_FG, NAV_BTN, NAV_FG)
        self.btn_max.pack(side="right", padx=2, pady=3)
        self.btn_min = _CtrlButton(bar, "min", self.minimize, NAV_BG, NAV_FG, NAV_BTN, NAV_FG)
        self.btn_min.pack(side="right", padx=2, pady=3)

        for w in (bar, self.title_lbl):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<Double-Button-1>", lambda e: self.toggle_maximize())

        # Global edge/corner resize detection (replaces opaque tk.Frame corner overlays)
        root.bind_all("<Motion>", self._on_pointer_move, add="+")
        root.bind_all("<ButtonPress-1>", self._on_pointer_down, add="+")
        root.bind_all("<B1-Motion>", self._on_pointer_drag, add="+")
        root.bind_all("<ButtonRelease-1>", self._on_pointer_up, add="+")
        root.bind("<Configure>", self._on_root_configure, add="+")

    def _on_root_configure(self, _event=None):
        if self._shown:
            self._apply_window_rounding()

    def _apply_window_rounding(self):
        """Round actual outer window corners on Windows 11 or Linux X11."""
        r = self.root
        radius = 0 if self.maximized else WIN_RADIUS
        if IS_WINDOWS:
            try:
                import ctypes
                hwnd = ctypes.windll.user32.GetParent(r.winfo_id())
                pref = ctypes.c_int(1 if self.maximized else 2)  # DWMWCP_DONOTROUND=1, DWMWCP_ROUND=2
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
            except Exception:
                pass
            return

        # Linux X11: shape outer window corners if python3-xlib is installed
        try:
            from Xlib import display
            from Xlib.ext import shape
            w, h = r.winfo_width(), r.winfo_height()
            if w <= 1 or h <= 1:
                return
            d = display.Display()
            wid = r.winfo_id()
            win = d.create_resource_object("window", wid)
            if radius <= 0:
                win.shape_mask(shape.SO.Set, shape.SK.Bounding, 0, 0, 0)
            else:
                pm = win.create_pixmap(w, h, 1)
                gc_clear = pm.create_gc(foreground=0)
                pm.fill_rectangle(gc_clear, 0, 0, w, h)
                gc_fill = pm.create_gc(foreground=1)
                dia = radius * 2
                pm.fill_arcs(gc_fill, [
                    (0, 0, dia, dia, 90 * 64, 90 * 64),
                    (w - dia, 0, dia, dia, 0, 90 * 64),
                    (0, h - dia, dia, dia, 180 * 64, 90 * 64),
                    (w - dia, h - dia, dia, dia, 270 * 64, 90 * 64),
                ])
                pm.fill_rectangles(gc_fill, [
                    (radius, 0, max(1, w - dia), h),
                    (0, radius, w, max(1, h - dia)),
                ])
                win.shape_mask(shape.SO.Set, shape.SK.Bounding, 0, 0, pm)
                pm.free()
            d.flush()
        except Exception:
            pass

    # ---------- edge / corner hit testing ----------
    def _detect_edge(self, x_root: int, y_root: int) -> str:
        if not self._shown or self.maximized:
            return ""
        r = self.root
        wx, wy = r.winfo_rootx(), r.winfo_rooty()
        ww, wh = r.winfo_width(), r.winfo_height()
        rx, ry = x_root - wx, y_root - wy

        if rx < 0 or ry < 0 or rx > ww or ry > wh:
            return ""

        on_n = ry < EDGE
        on_s = ry >= wh - EDGE
        on_w = rx < EDGE
        on_e = rx >= ww - EDGE

        # Slightly larger corner grab zone without blocking titlebar buttons
        if not (on_n or on_s or on_w or on_e):
            if rx < CORNER and ry < CORNER:
                return "nw"
            if rx >= ww - CORNER and ry >= wh - CORNER:
                return "se"
            if rx < CORNER and ry >= wh - CORNER:
                return "sw"
            return ""

        vert = "n" if (on_n or ry < CORNER) else ("s" if (on_s or ry >= wh - CORNER) else "")
        horiz = "w" if (on_w or rx < CORNER) else ("e" if (on_e or rx >= ww - CORNER) else "")
        return f"{vert}{horiz}"

    def _on_pointer_move(self, e):
        if self._rs is not None:
            return
        edge = self._detect_edge(e.x_root, e.y_root)
        if edge != self._hover_edge:
            self._hover_edge = edge
            try:
                self.root.configure(cursor=CURSORS[edge] if edge else "")
            except tk.TclError:
                pass

    def _on_pointer_down(self, e):
        edge = self._detect_edge(e.x_root, e.y_root)
        if not edge:
            return
        r = self.root
        self._rs = (edge, e.x_root, e.y_root, r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height())
        return "break"

    def _on_pointer_drag(self, e):
        if not self._rs:
            return
        mode, sx, sy, x, y, w, h = self._rs
        dx, dy = e.x_root - sx, e.y_root - sy
        nx, ny, nw, nh = x, y, w, h
        if "e" in mode:
            nw = max(self.min_w, w + dx)
        if "s" in mode:
            nh = max(self.min_h, h + dy)
        if "w" in mode:
            nw = max(self.min_w, w - dx)
            nx = x + (w - nw)
        if "n" in mode:
            nh = max(self.min_h, h - dy)
            ny = y + (h - nh)
        self.root.geometry(f"{nw}x{nh}+{nx}+{ny}")
        return "break"

    def _on_pointer_up(self, _e):
        if self._rs is not None:
            self._rs = None
            self._hover_edge = ""
            try:
                self.root.configure(cursor="")
            except tk.TclError:
                pass

    # ---------- remove the system title bar ----------
    def enable(self, mode="motif"):
        """Hide the system title bar. mode: 'motif' (xprop), 'splash' or 'override'."""
        self.root.update_idletasks()
        if IS_WINDOWS:
            return self._strip_windows()
        if IS_MAC:
            self.why = "macOS keeps its own title bar"
            return False
        if mode == "splash":
            return self._strip_splash()
        if mode == "override":
            return self._strip_override()
        return self._strip_x11()

    def _strip_x11(self):
        """Keeps Alt-Tab, taskbar and minimise. Needs xprop."""
        if not shutil.which("xprop"):
            self.why = "xprop is missing. Run: sudo apt install x11-utils"
            return False
        hints = ["-f", "_MOTIF_WM_HINTS", "32c", "-set", "_MOTIF_WM_HINTS", "2, 0, 0, 0, 0"]
        targets = [["-name", self.title], ["-id", hex(self.root.winfo_id())]]
        try:
            targets.append(["-id", hex(int(self.root.wm_frame(), 16))])
        except (tk.TclError, ValueError):
            pass
        for target in targets:
            try:
                r = subprocess.run(["xprop", *target, *hints],
                                   capture_output=True, text=True, timeout=3)
                if r.returncode == 0:
                    self.mode = "motif"
                    return True
                self.why = r.stderr.strip() or "xprop failed"
            except Exception as e:
                self.why = str(e)
        return False

    def _strip_splash(self):
        """-type splash: the window manager draws no bar. Must be set before the window shows,
        so we hide it, set the type, and show it again."""
        try:
            viewable = self.root.winfo_viewable()
            if viewable:
                self.root.withdraw()
                self.root.update_idletasks()
            self.root.wm_attributes("-type", "splash")
            if viewable:
                self.root.deiconify()
            self.root.after(150, self.root.focus_force)
            self._go_manual()
            self.mode = "splash"
            return True
        except tk.TclError as e:
            self.why = str(e)
            return False

    def _strip_override(self):
        """Last resort: the window manager ignores the window completely."""
        try:
            viewable = self.root.winfo_viewable()
            if viewable:
                self.root.withdraw()
            self.root.overrideredirect(True)
            if viewable:
                self.root.deiconify()
            self.root.after(150, self.root.focus_force)
            self._go_manual()
            self.mode = "override"
            return True
        except tk.TclError as e:
            self.why = str(e)
            return False

    def _go_manual(self):
        self._manual = True
        self.btn_min.pack_forget()   # these modes can't be minimised

    def _strip_windows(self):
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetParent(self.root.winfo_id())
            style = user32.GetWindowLongW(hwnd, -16)                   # GWL_STYLE
            user32.SetWindowLongW(hwnd, -16, style & ~0x00C00000)      # drop WS_CAPTION, keep resize frame
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)           # NOMOVE|NOSIZE|NOZORDER|FRAMECHANGED
            self.mode = "windows"
            return True
        except Exception as e:
            self.why = str(e)
            return False

    def frame_top(self):
        """Height in px of the title bar the system still draws above our window."""
        if IS_WINDOWS:
            return 0
        if shutil.which("xprop"):
            try:
                out = subprocess.run(
                    ["xprop", "-name", self.title, "_NET_FRAME_EXTENTS"],
                    capture_output=True, text=True, timeout=3
                ).stdout
                if "=" in out:
                    nums = [int(n) for n in out.split("=", 1)[1].replace(",", " ").split()]
                    if len(nums) == 4:
                        return nums[2]          # left, right, top, bottom
            except Exception:
                pass
        self.root.update_idletasks()
        return max(0, self.root.winfo_rooty() - self.root.winfo_y())

    # ---------- show / hide ----------
    def show(self):
        if self._shown:
            return
        self._shown = True
        r = self.root
        if not IS_WINDOWS:   # the old system bar sat outside the window, so add our bar's height
            r.update_idletasks()
            r.geometry(f"{r.winfo_width()}x{r.winfo_height() + TB_H}")
        self._bar_wrap.place(x=0, y=0, relwidth=1, height=TB_H)
        r.after(20, self._apply_window_rounding)

    def hide(self):
        self._bar_wrap.place_forget()

    # ---------- window buttons ----------
    def minimize(self):
        self.root.iconify()

    def close(self):
        self.root.destroy()

    def toggle_maximize(self):
        r = self.root
        self.maximized = not self.maximized
        if self._manual:
            if self.maximized:
                self._normal_geo = r.geometry()
                r.geometry(f"{r.winfo_screenwidth()}x{r.winfo_screenheight()}+0+0")
            elif self._normal_geo:
                r.geometry(self._normal_geo)
        elif IS_WINDOWS:
            r.state("zoomed" if self.maximized else "normal")
        else:
            r.attributes("-zoomed", self.maximized)
        self.btn_max.set_kind("restore" if self.maximized else "max")
        if self.maximized:
            self.bar.configure(corner_radius=0, height=TB_H)
            self.bar.pack_configure(padx=0, pady=0)
        else:
            self.bar.configure(corner_radius=WIN_RADIUS, height=TB_H - 4)
            self.bar.pack_configure(padx=4, pady=(4, 0))
        self._apply_window_rounding()

    # ---------- move ----------
    def _drag_start(self, e):
        if self._detect_edge(e.x_root, e.y_root):
            return
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def _drag_move(self, e):
        if self.maximized or self._rs is not None:
            return
        self.root.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")