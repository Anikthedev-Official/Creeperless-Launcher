from pathlib import Path
import sys


def resolve_asset(*parts: str) -> str:
    # Frozen PyInstaller bundle path first, local repo root second
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = Path(__file__).resolve().parent.parent
    return str(base.joinpath(*parts))