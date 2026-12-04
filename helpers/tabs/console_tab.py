import tkinter as tk
from helpers.theme import BG_PANEL, BG_INPUT, FG_TEXT, FG_MUTED, ACCENT


class ConsoleTab(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=BG_PANEL)
        top = tk.Frame(self, bg=BG_PANEL)
        top.pack(fill="x", pady=(0, 6))
        tk.Label(top, text="GAME & DOWNLOADER OUTPUT", bg=BG_PANEL, fg=ACCENT, font=("Sans", 10, "bold")).pack(side="left")
        tk.Button(
            top, text="Clear Log", bg=BG_INPUT, fg=FG_TEXT, relief="flat",
            font=("Sans", 9), cursor="hand2", command=self.clear
        ).pack(side="right")

        self.box = tk.Text(self, bg="#121212", fg=FG_MUTED, relief="flat", font=("Monospace", 9), state="disabled")
        self.box.pack(fill="both", expand=True)

    def append(self, msg):
        self.box.configure(state="normal")
        self.box.insert("end", msg + "\n")
        self.box.see("end")
        self.box.configure(state="disabled")

    def clear(self):
        self.box.configure(state="normal")
        self.box.delete("1.0", "end")
        self.box.configure(state="disabled")