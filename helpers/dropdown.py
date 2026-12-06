import tkinter as tk
import customtkinter as ctk
from helpers.theme import BG_INPUT, BG_CARD, FG_TEXT, ACCENT, ACCENT_FG, BORDER

ROWS = 8   # rows visible before the list scrolls


def _inside(path, parent):
    return path == parent or path.startswith(parent + ".")


class DropDown(ctk.CTkFrame):
    """Combo box whose list is drawn inside the window (no tk.Menu popup),
    so it works in borderless windows too. Same API as the bits we use of CTkComboBox."""

    def __init__(self, parent, variable, values=None, command=None, height=34,
                 font=("Monospace", 12)):
        super().__init__(parent, width=100, height=height, corner_radius=8, fg_color=BG_INPUT)
        self.pack_propagate(False)
        self._var = variable
        self._values = list(values or [])
        self._command = command
        self._font = font
        self._popup = None

        self._text = ctk.CTkLabel(self, textvariable=variable, anchor="w",
                                  text_color=FG_TEXT, font=font)
        self._text.pack(side="left", fill="x", expand=True, padx=(10, 0))
        self._arrow = ctk.CTkLabel(self, text="▾", width=28, text_color=FG_TEXT, font=("Sans", 14))
        self._arrow.pack(side="right", padx=(0, 4))

        for w in (self, self._text, self._arrow):
            w.bind("<Button-1>", self._toggle, add="+")
        top = self.winfo_toplevel()
        top.bind("<Button-1>", self._outside, add="+")
        top.bind("<Escape>", lambda e: self._close(), add="+")

    # ---------- CTkComboBox-style API ----------
    def configure(self, require_redraw=False, **kw):
        if "values" in kw:
            self._values = list(kw.pop("values") or [])
        if "command" in kw:
            self._command = kw.pop("command")
        if "variable" in kw:
            self._var = kw.pop("variable")
            self._text.configure(textvariable=self._var)
        super().configure(require_redraw=require_redraw, **kw)

    def cget(self, attribute_name):
        if attribute_name == "values":
            return list(self._values)
        return super().cget(attribute_name)

    def __setitem__(self, key, value):      # lets old code like combo["values"] = [...] keep working
        self.configure(**{key: value})

    # ---------- open / close ----------
    def _toggle(self, _e=None):
        if self._popup is not None:
            self._close()
        else:
            self._open()

    def _outside(self, e):
        if self._popup is None:
            return
        w = str(e.widget)
        if _inside(w, str(self)) or _inside(w, str(self._popup)):
            return
        self._close()

    def _open(self):
        if self._popup is not None or not self._values:
            return
        top = self.winfo_toplevel()
        self.update_idletasks()
        n = len(self._values)
        rows = min(n, ROWS)

        box = tk.Frame(top, bg=BORDER)
        lb = tk.Listbox(
            box, height=rows, bg=BG_CARD, fg=FG_TEXT, font=self._font,
            selectbackground=ACCENT, selectforeground=ACCENT_FG,
            activestyle="none", borderwidth=0, highlightthickness=0, exportselection=False
        )
        for v in self._values:
            lb.insert("end", v)
        if n > rows:
            sb = ctk.CTkScrollbar(box, command=lb.yview, width=12, fg_color=BG_CARD,
                                  button_color=BG_INPUT, button_hover_color=ACCENT)
            lb.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y", padx=(0, 1), pady=1)
        lb.pack(side="left", fill="both", expand=True, padx=1, pady=1)

        cur = self._var.get()
        if cur in self._values:
            i = self._values.index(cur)
            lb.selection_set(i)
            lb.see(i)

        box.update_idletasks()
        h = lb.winfo_reqheight() + 2
        w = self.winfo_width()
        x = self.winfo_rootx() - top.winfo_rootx()
        y_top = self.winfo_rooty() - top.winfo_rooty()
        below = y_top + self.winfo_height() + 2
        y = below if below + h <= top.winfo_height() else max(0, y_top - h - 2)
        box.place(x=x, y=y, width=w, height=h)
        box.lift()

        lb.bind("<Motion>", lambda e: self._hover(lb, e))
        lb.bind("<ButtonRelease-1>", lambda e: self._pick(lb, e))
        self._popup = box

    def _hover(self, lb, e):
        i = lb.nearest(e.y)
        lb.selection_clear(0, "end")
        lb.selection_set(i)

    def _pick(self, lb, e):
        i = lb.nearest(e.y)
        if not 0 <= i < len(self._values):
            return
        value = self._values[i]
        self._close()
        self._var.set(value)
        if self._command:
            self._command(value)

    def _close(self):
        if self._popup is not None:
            self._popup.destroy()
            self._popup = None