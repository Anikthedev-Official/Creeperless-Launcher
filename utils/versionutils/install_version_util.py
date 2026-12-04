import os
import re
import sys
import json
import time as _time
import shutil
import tempfile
import subprocess
import urllib.request
import urllib.parse

import utils.getutil.getutil as getutil
import utils.configutils.configutil as config_util
from utils.configutils.urlutil import RESOURCES_URL, OPTIFINE_DOWNLOADS_URL
import utils.LPUtil.LauncherProfileUtil as lp_util
import utils.versionutils.get_version as version_util
from helpers.download_helper import download_file, download_many
from helpers import java_helper
from helpers.platform_helper import IS_WINDOWS, IS_MAC

_CFG = config_util.load_launcher_config()
MC_DIR = _CFG["mc_dir"]

OS_NAME = "windows" if IS_WINDOWS else ("osx" if IS_MAC else "linux")
OLD_JAVA_VERSIONS = ("1.7", "1.8", "1.9", "1.10", "1.11", "1.12")


def maven_to_path(coord):
    parts = coord.split(":")
    grp, art, ver = parts[0].replace(".", "/"), parts[1], parts[2]
    classifier = f"-{parts[3]}" if len(parts) > 3 else ""
    return f"{grp}/{art}/{ver}/{art}-{ver}{classifier}.jar"


def rule_allows(rules):
    if not rules:
        return True
    allowed = False
    for r in rules:
        action = r.get("action") == "allow"
        os_info = r.get("os", {})
        if not os_info or os_info.get("name") == OS_NAME:
            allowed = action
    return allowed


def _javac_for(java_bin):
    d, _ = os.path.split(java_bin)
    javac = "javac.exe" if IS_WINDOWS else "javac"
    return os.path.join(d, javac) if d else javac


def _pick_java(mc_ver):
    """Configured Java, except old MC versions prefer Java 8 on Linux if installed."""
    old_java8 = "/usr/lib/jvm/java-8-openjdk-amd64/bin/java"
    if mc_ver.startswith(OLD_JAVA_VERSIONS) and not IS_WINDOWS and os.path.exists(old_java8):
        return old_java8
    cfg = config_util.load_launcher_config()
    return java_helper.resolve(cfg.get("java_path", ""))


# ---------------------------------------------------------------- OptiFine
def download_and_install_optifine(mc_ver, mc_dir=None, log_cb=print, progress_cb=None):
    """Finds the latest OptiFine JAR for mc_ver on optifine.net, downloads it, and installs it."""
    mc_dir = mc_dir or MC_DIR
    log_cb(f"Searching optifine.net for Minecraft {mc_ver}...")
    jars = version_util.get_optifine_versions(mc_ver)
    if not jars:
        raise ValueError(f"No OptiFine build found on optifine.net for Minecraft {mc_ver}.")

    final_jars = [j for j in jars if not j.startswith("preview_")]
    target_jar = final_jars[0] if final_jars else jars[0]
    log_cb(f"Found {target_jar} — resolving direct download link...")

    ua = "Mozilla/5.0 CustomMCLauncher/1.0"
    adload_url = f"https://optifine.net/adloadx?f={urllib.parse.quote(target_jar)}"
    req = urllib.request.Request(adload_url, headers={"User-Agent": ua, "Referer": OPTIFINE_DOWNLOADS_URL})
    with urllib.request.urlopen(req, timeout=20) as resp:
        page_html = resp.read().decode("utf-8", errors="ignore")

    dl_match = re.search(r'(downloadx\?f=[^"\']+)', page_html)
    if not dl_match:
        raise RuntimeError(f"Could not extract downloadx token for {target_jar}.")

    direct_url = "https://optifine.net/" + dl_match.group(1).replace("&amp;", "&")
    tmp_jar = os.path.join(tempfile.gettempdir(), target_jar)
    if os.path.exists(tmp_jar):
        os.remove(tmp_jar)

    log_cb(f"Downloading {target_jar}...")
    dl_req = urllib.request.Request(direct_url, headers={"User-Agent": ua, "Referer": adload_url})
    with urllib.request.urlopen(dl_req, timeout=30) as resp, open(tmp_jar, "wb") as out:
        shutil.copyfileobj(resp, out)

    if os.path.getsize(tmp_jar) < 100_000:
        raise RuntimeError("Downloaded OptiFine file is invalid or blocked (too small).")

    install_optifine(tmp_jar, mc_dir=mc_dir, log_cb=log_cb, progress_cb=progress_cb)


def install_optifine(of_jar_path, mc_dir=None, log_cb=print, progress_cb=None):
    """Detects the MC version from an OptiFine JAR, makes sure vanilla is installed,
    and runs OptiFine's installer headlessly."""
    mc_dir = mc_dir or MC_DIR
    if not os.path.exists(of_jar_path):
        raise FileNotFoundError(f"OptiFine JAR not found: {of_jar_path}")

    fname = os.path.basename(of_jar_path)
    match = re.search(r"OptiFine[_-](\d+\.\d+(?:\.\d+)?)", fname, re.IGNORECASE)
    if not match:
        raise ValueError(f"Could not detect Minecraft version from filename: {fname}")

    mc_ver = match.group(1)
    log_cb(f"Detected OptiFine for Minecraft {mc_ver}...")

    base_jar = os.path.join(mc_dir, "versions", mc_ver, f"{mc_ver}.jar")
    base_json = os.path.join(mc_dir, "versions", mc_ver, f"{mc_ver}.json")
    if not (os.path.exists(base_jar) and os.path.exists(base_json)):
        log_cb(f"Base version {mc_ver} missing — downloading vanilla {mc_ver} first...")
        install_version(mc_ver, mc_dir=mc_dir, log_cb=log_cb, progress_cb=progress_cb)

    config_util.load_launcher_profiles(mc_dir)

    java_bin = _pick_java(mc_ver)
    javac_bin = _javac_for(java_bin)
    log_cb(f"Using Java: {java_bin}")

    log_cb(f"Running OptiFine headless installer into {mc_dir}...")
    helper_dir = os.path.join(tempfile.gettempdir(), "mc_of_installer")
    os.makedirs(helper_dir, exist_ok=True)
    helper_src = os.path.join(helper_dir, "RunOFInstall.java")
    with open(helper_src, "w") as hf:
        hf.write("""
import java.io.File;
import java.lang.reflect.Method;
public class RunOFInstall {
    public static void main(String[] args) throws Exception {
        File mcDir = new File(args[0]);
        Class<?> inst = Class.forName("optifine.Installer");
        try {
            Method m = inst.getMethod("doInstall", File.class);
            m.invoke(null, mcDir);
        } catch (NoSuchMethodException e) {
            inst.getMethod("main", String[].class).invoke(null, (Object) new String[]{});
        }
    }
}
""")

    flags = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
    subprocess.run([javac_bin, helper_src], check=True, creationflags=flags)
    res = subprocess.run(
        [java_bin, "-cp", f"{helper_dir}{os.pathsep}{of_jar_path}", "RunOFInstall", mc_dir],
        capture_output=True, text=True, creationflags=flags
    )
    if res.stdout:
        log_cb(res.stdout.strip())
    if res.returncode != 0:
        raise RuntimeError(f"OptiFine installer failed: {res.stderr.strip()}")

    data = config_util.load_launcher_profiles(mc_dir)
    for key, prof in data.get("profiles", {}).items():
        ver_id = prof.get("lastVersionId", "")
        if mc_ver in ver_id and "optifine" in ver_id.lower():
            data["selectedProfile"] = key
            prof["lastUsed"] = _time.strftime("%Y-%m-%dT%H:%M:%S.000Z", _time.gmtime())
            config_util.save_launcher_profiles(data, mc_dir)
            break

    log_cb(f"OptiFine for {mc_ver} installed successfully!")


# ---------------------------------------------------------------- Vanilla
def install_version(ver_id, mc_dir=None, log_cb=print, progress_cb=None):
    mc_dir = mc_dir or MC_DIR
    log_cb(f"Fetching manifest for {ver_id}...")
    versions = getutil.get_manifest()
    ver_entry = next((v for v in versions if v["id"] == ver_id), None)
    if not ver_entry:
        raise ValueError(f"Version '{ver_id}' not found in Mojang manifest.")

    ver_dir = os.path.join(mc_dir, "versions", ver_id)
    os.makedirs(ver_dir, exist_ok=True)
    json_path = os.path.join(ver_dir, f"{ver_id}.json")

    meta = getutil.fetch_json(ver_entry["url"])
    with open(json_path, "w") as f:
        json.dump(meta, f, indent=2)

    tasks = []  # (url, dest, sha1)

    client_dl = meta.get("downloads", {}).get("client", {})
    if "url" in client_dl:
        tasks.append((client_dl["url"], os.path.join(ver_dir, f"{ver_id}.jar"), client_dl.get("sha1")))

    for lib in meta.get("libraries", []):
        if not rule_allows(lib.get("rules")):
            continue
        art = lib.get("downloads", {}).get("artifact")
        if art and "url" in art:
            rel = art.get("path") or maven_to_path(lib["name"])
            tasks.append((art["url"], os.path.join(mc_dir, "libraries", rel), art.get("sha1")))
        elif "url" in lib:
            rel = maven_to_path(lib["name"])
            tasks.append((lib["url"].rstrip("/") + "/" + rel, os.path.join(mc_dir, "libraries", rel), None))

        natives = lib.get("natives", {})
        if OS_NAME in natives:
            nat_key = natives[OS_NAME].replace("${arch}", "64")
            nat_info = lib.get("downloads", {}).get("classifiers", {}).get(nat_key, {})
            if "url" in nat_info:
                nat_rel = nat_info.get("path") or maven_to_path(f"{lib['name']}:{nat_key}")
                tasks.append((nat_info["url"], os.path.join(mc_dir, "libraries", nat_rel), nat_info.get("sha1")))

    asset_idx_info = meta.get("assetIndex", {})
    if "url" in asset_idx_info:
        idx_id = asset_idx_info["id"]
        idx_path = os.path.join(mc_dir, "assets", "indexes", f"{idx_id}.json")
        download_file(asset_idx_info["url"], idx_path, asset_idx_info.get("sha1"))
        with open(idx_path, "r") as f:
            idx_data = json.load(f)
        for obj in idx_data.get("objects", {}).values():
            h = obj["hash"]
            prefix = h[:2]
            tasks.append((
                f"{RESOURCES_URL}/{prefix}/{h}",
                os.path.join(mc_dir, "assets", "objects", prefix, h),
                h,  # asset hash is its sha1
            ))

    total = len(tasks)
    log_cb(f"Downloading {total} files for {ver_id} into {mc_dir}...")
    if progress_cb:
        progress_cb(0, total)

    download_many(tasks, workers=12, progress_cb=progress_cb, log_cb=log_cb)

    lp_util.upsert_launcher_profile(
        ver_id, name=f"Minecraft {ver_id}", icon="Grass",
        profile_type="custom", mc_dir=mc_dir, select=True
    )
    log_cb(f"Installed {ver_id} successfully.")