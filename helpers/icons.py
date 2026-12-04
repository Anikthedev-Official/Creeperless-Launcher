import io
import os
import re
import base64
import tkinter as tk
import mc_core

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    Image = None
    HAS_PIL = False

try:
    from PIL import ImageTk
    HAS_IMAGETK = True
except ImportError:
    ImageTk = None
    HAS_IMAGETK = False

IMAGES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "images")

ICON_NAMES = getattr(mc_core, "BUILTIN_ICONS", [
    "Grass", "Dirt", "Cobblestone", "Stone", "Crafting_Table", "Furnace",
    "Chest", "Bookshelf", "TNT", "Diamond_Block", "Gold_Block", "Iron_Block",
    "Obsidian", "Bedrock", "Netherrack", "Glowstone", "End_Stone", "Creeper"
])


def encode_file_to_base64_uri(img_path, max_dim=64):
    """Image file -> launcher_profiles.json data URI (always PNG)."""
    if not HAS_PIL:
        raise RuntimeError("Pillow missing: pip install pillow")
    with Image.open(img_path) as im:
        im = im.convert("RGBA")
        im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"


def _pil_to_tk(pil_img):
    """PIL image -> Tk image. Works with or without ImageTk."""
    if HAS_IMAGETK:
        return ImageTk.PhotoImage(pil_img)
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()))


def load_photo(path, width, height, resample=None):
    """Load any image file resized to width x height as a Tk image."""
    if HAS_PIL:
        with Image.open(path) as im:
            im = im.convert("RGBA").resize((width, height), resample or Image.Resampling.LANCZOS)
            return _pil_to_tk(im)
    return tk.PhotoImage(file=path)


def _load_image_file(path, size):
    if HAS_PIL:
        return load_photo(path, size, size, Image.Resampling.NEAREST)
    img = tk.PhotoImage(file=path)
    if size > 0 and img.width() > size:
        factor = max(1, img.width() // size)
        img = img.subsample(factor, factor)
    return img


def make_profile_icon(icon_str, size=28):
    """Loads a profile icon from a base64 data URI or from images/<name>.<ext>."""
    raw = (icon_str or "").strip()

    # 1. Base64 data URI or raw base64 string
    if raw.startswith("data:image") or (len(raw) > 120 and re.fullmatch(r"[A-Za-z0-9+/=\s]+", raw[:200] or "")):
        b64_part = raw.split(",", 1)[1].strip() if "," in raw else raw.strip()
        try:
            if HAS_PIL:
                pil_img = Image.open(io.BytesIO(base64.b64decode(b64_part))).convert("RGBA")
                pil_img = pil_img.resize((size, size), Image.Resampling.NEAREST)
                return _pil_to_tk(pil_img)
            img = tk.PhotoImage(data=b64_part)
            if size > 0 and img.width() > size:
                factor = max(1, img.width() // size)
                img = img.subsample(factor, factor)
            return img
        except Exception:
            pass

    # 2. Local file under images/<name> (with or without extension)
    key = raw or "Grass"
    candidates = [os.path.join(IMAGES_DIR, key)]
    for ext in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
        candidates.append(os.path.join(IMAGES_DIR, f"{key}{ext}"))
        candidates.append(os.path.join(IMAGES_DIR, f"{key.lower()}{ext}"))

    for candidate in candidates:
        if os.path.isfile(candidate):
            try:
                return _load_image_file(candidate, size)
            except Exception:
                pass

    # 3. Blank fallback
    fallback = tk.PhotoImage(width=max(1, size), height=max(1, size))
    fallback.put("#2b2b2b", to=(0, 0, max(1, size), max(1, size)))
    return fallback