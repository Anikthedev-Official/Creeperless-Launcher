import customtkinter as ctk
from helpers.theme import (
    BG_PANEL, BG_INPUT, FG_TEXT, FG_MUTED, HEADER_FG, BORDER, ACCENT, CONSOLE_BG
)

MAX_LINES = 5000
ERR_COLOR = "#ff6b6b"
WARN_COLOR = "#ffb347"


class ConsoleTab(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color=BG_PANEL, corner_radius=0)

        top = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        top.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            top, text="GAME & DOWNLOADER OUTPUT", text_color=HEADER_FG,
            font=("Sans", 13, "bold")
        ).pack(side="left")
        ctk.CTkButton(
            top, text="Clear Log", command=self.clear, width=90, height=30, corner_radius=8,
            fg_color=BG_INPUT, hover_color=BORDER, text_color=FG_TEXT, font=("Sans", 12)
        ).pack(side="right")

        self.box = ctk.CTkTextbox(
            self, fg_color=CONSOLE_BG, text_color=FG_MUTED, font=("Monospace", 12),
            corner_radius=8, border_width=1, border_color=BORDER, wrap="word",
            scrollbar_button_color=BG_INPUT, scrollbar_button_hover_color=ACCENT
        )
        self.box.pack(fill="both", expand=True)
        self.box.tag_config("err", foreground=ERR_COLOR)
        self.box.tag_config("warn", foreground=WARN_COLOR)
        self.box.configure(state="disabled")

    @staticmethod
    def _tag(msg):
        low = msg.lower()
        if "error" in low or "exception" in low or "failed" in low or "traceback" in low:
            return "err"
        if low.startswith(("[warn", "[cancel", "[window")):
            return "warn"
        return None

    def append(self, msg):
        tag = self._tag(msg)
        self.box.configure(state="normal")
        if tag:
            self.box.insert("end", msg + "\n", tag)
        else:
            self.box.insert("end", msg + "\n")
        lines = int(self.box.index("end-1c").split(".")[0])
        if lines > MAX_LINES:
            self.box.delete("1.0", f"{lines - MAX_LINES + 1}.0")
        self.box.see("end")
        self.box.configure(state="disabled")

    def clear(self):
        self.box.configure(state="normal")
        self.box.delete("1.0", "end")
        self.box.configure(state="disabled")