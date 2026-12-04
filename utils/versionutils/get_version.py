import os
import re
import json
import urllib.request
import urllib.parse
from utils.configutils.configutil import MC_DIR, load_launcher_config
from utils.configutils.urlutil import OPTIFINE_DOWNLOADS_URL

def get_installed_versions(mc_dir=None):
    mc_dir = mc_dir or MC_DIR
    vdir = os.path.join(mc_dir, "versions")
    os.makedirs(vdir, exist_ok=True)
    return sorted([
        d for d in os.listdir(vdir)
        if os.path.isdir(os.path.join(vdir, d)) and os.path.exists(os.path.join(vdir, d, f"{d}.json"))
    ])

def get_optifine_versions(mc_ver=None):
    """Scrapes optifine.net/downloads for available OptiFine JAR filenames."""
    req = urllib.request.Request(
        OPTIFINE_DOWNLOADS_URL,
        headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) CustomMCLauncher/1.0"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode("utf-8", errors="ignore")

    matches = re.findall(r'adloadx\?f=((?:preview_)?OptiFine_[^"\'&]+\.jar)', html)
    seen = set()
    jars = [m for m in matches if not (m in seen or seen.add(m))]

    if mc_ver:
        prefix = f"OptiFine_{mc_ver}_"
        preview_prefix = f"preview_OptiFine_{mc_ver}_"
        jars = [j for j in jars if j.startswith(prefix) or j.startswith(preview_prefix)]
    return jars