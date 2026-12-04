from tkinter import ttk

WIN_W = 1000   # default size
WIN_H = 640
MIN_W = 860    # smallest allowed
MIN_H = 560
TB_H = 34      # custom title bar height

STOP_RED = "#b3261e"
STOP_RED_HOVER = "#d33a30"

_BASE = dict(
    BG_DARK="#0f0f0f", BG_PANEL="#181818", BG_CARD="#202020", BG_INPUT="#282828",
    FG_TEXT="#f0f0f0", FG_MUTED="#a0a0a0",
    ACCENT="#f2711c", ACCENT_FG="#000000", ACCENT_HOVER="#ff8533",
    PLAY_GREEN="#3c8527", PLAY_GREEN_HOVER="#4ea335", PLAY_FG="#ffffff",
    BTN_ALT="#2d2d2d", BTN_ALT_HOVER="#3e3e3e",
    BORDER="#2e2e2e", CARD_TITLE="#ffffff", CONSOLE_BG="#121212",
    XP_GREEN="#80ff20", XP_DARK="#14220c",
)

# these follow another colour unless a theme overrides them
_FOLLOW = dict(
    HEADER_FG="ACCENT",
    NAV_BG="BG_PANEL", NAV_BTN="BG_INPUT", NAV_FG="FG_TEXT",
    DOCK_BG="BG_PANEL", DOCK_FG="FG_TEXT", DOCK_MUTED="FG_MUTED",
    BTN_ALT_FG="FG_TEXT",
)

THEMES = {
    "Default": {},
    "TLauncher": dict(
        BG_DARK="#1c4f68", BG_PANEL="#f4f6f7", BG_CARD="#ffffff", BG_INPUT="#e6ebee",
        FG_TEXT="#2a3237", FG_MUTED="#667279",
        ACCENT="#f0a030", ACCENT_FG="#ffffff", ACCENT_HOVER="#f7b44f",
        PLAY_GREEN="#e8c34a", PLAY_GREEN_HOVER="#f2d160", PLAY_FG="#ffffff",
        BORDER="#d3dadf", CARD_TITLE="#1f7bb6", CONSOLE_BG="#ffffff",
        HEADER_FG="#1f7bb6",
        NAV_BG="#2c7fa8", NAV_BTN="#3f95c2", NAV_FG="#ffffff",
        DOCK_BG="#7ba33c", DOCK_FG="#ffffff", DOCK_MUTED="#eaf3d8",
        BTN_ALT="#5f8a2a", BTN_ALT_HOVER="#6f9c35", BTN_ALT_FG="#ffffff",
        XP_GREEN="#f7e07a", XP_DARK="#5e8a28",
    ),
    "Dirt": dict(
        BG_DARK="#1e1812", BG_PANEL="#2a2118", BG_CARD="#35291e", BG_INPUT="#443527",
        FG_TEXT="#f3ead9", FG_MUTED="#b3a58d", ACCENT="#7bc043",
        PLAY_GREEN="#4f8f2a", PLAY_GREEN_HOVER="#63a838",
        XP_GREEN="#8fe04a", XP_DARK="#1c2a10",
    ),
    "Ocean": dict(
        BG_DARK="#0a1118", BG_PANEL="#101b26", BG_CARD="#142333", BG_INPUT="#1c3247",
        FG_TEXT="#e6f1fa", FG_MUTED="#8fa8bd", ACCENT="#29b6f6",
        PLAY_GREEN="#1e88c7", PLAY_GREEN_HOVER="#2aa0e6",
        XP_GREEN="#4fc3f7", XP_DARK="#0b2230",
    ),
    "Amethyst": dict(
        BG_DARK="#100c16", BG_PANEL="#181222", BG_CARD="#21192e", BG_INPUT="#2c2240",
        FG_TEXT="#efe9f7", FG_MUTED="#a79bbd", ACCENT="#b072ff",
        PLAY_GREEN="#7a45c4", PLAY_GREEN_HOVER="#9059dc",
        XP_GREEN="#c79bff", XP_DARK="#1e1230",
    ),
    "Midnight": dict(
        BG_DARK="#000000", BG_PANEL="#08080a", BG_CARD="#101013", BG_INPUT="#18181d",
    ),
}


def _saved_theme():
    try:
        import utils.configutils.configutil as config_util
        return config_util.load_launcher_config().get("theme", "Default")
    except Exception:
        return "Default"


THEME_NAME = _saved_theme()
if THEME_NAME not in THEMES:
    THEME_NAME = "Default"

_T = {**_BASE, **THEMES[THEME_NAME]}
for _k, _src in _FOLLOW.items():
    _T.setdefault(_k, _T[_src])

BG_DARK = _T["BG_DARK"]
BG_PANEL = _T["BG_PANEL"]
BG_CARD = _T["BG_CARD"]
BG_INPUT = _T["BG_INPUT"]
FG_TEXT = _T["FG_TEXT"]
FG_MUTED = _T["FG_MUTED"]
ACCENT = _T["ACCENT"]
ACCENT_FG = _T["ACCENT_FG"]
ACCENT_HOVER = _T["ACCENT_HOVER"]
PLAY_GREEN = _T["PLAY_GREEN"]
PLAY_GREEN_HOVER = _T["PLAY_GREEN_HOVER"]
PLAY_FG = _T["PLAY_FG"]
BTN_ALT = _T["BTN_ALT"]
BTN_ALT_HOVER = _T["BTN_ALT_HOVER"]
BTN_ALT_FG = _T["BTN_ALT_FG"]
BORDER = _T["BORDER"]
CARD_TITLE = _T["CARD_TITLE"]
CONSOLE_BG = _T["CONSOLE_BG"]
HEADER_FG = _T["HEADER_FG"]
NAV_BG = _T["NAV_BG"]
NAV_BTN = _T["NAV_BTN"]
NAV_FG = _T["NAV_FG"]
DOCK_BG = _T["DOCK_BG"]
DOCK_FG = _T["DOCK_FG"]
DOCK_MUTED = _T["DOCK_MUTED"]
XP_GREEN = _T["XP_GREEN"]
XP_DARK = _T["XP_DARK"]


def setup_styles():
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TFrame", background=BG_DARK)
    style.configure("Panel.TFrame", background=BG_PANEL)
    style.configure("Bar.TFrame", background=DOCK_BG)
    style.configure("Bar.TLabel", background=DOCK_BG, foreground=DOCK_MUTED, font=("Sans", 9, "bold"))
    style.configure("Panel.TLabel", background=BG_PANEL, foreground=FG_TEXT, font=("Sans", 10))
    style.configure("TCheckbutton", background=BG_PANEL, foreground=FG_TEXT, font=("Sans", 10))
    style.map("TCheckbutton", background=[("active", BG_PANEL)])
    style.configure("TCombobox", fieldbackground=BG_INPUT, background=BG_INPUT, foreground=FG_TEXT, arrowcolor=FG_TEXT)
    style.map("TCombobox", fieldbackground=[("readonly", BG_INPUT)], foreground=[("readonly", FG_TEXT)])