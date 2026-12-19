import glob
import hashlib
import json
import os
import platform
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

import utils.configutils.configutil as config_util
from helpers import download_helper
from helpers.platform_helper import IS_WINDOWS

API = ("https://api.adoptium.net/v3/assets/latest/{major}/hotspot"
       "?architecture={arch}&image_type=jre&os={os}&vendor=eclipse"
       "&release_type=ga&jvm_impl=hotspot&heap_size=normal")
MANUAL_URL = "https://adoptium.net/temurin/releases/?version={major}"
UA = "CreeperLess-Launcher/0.0.2"


class JavaInstallError(Exception):
    pass


def runtimes_dir():
    d = os.path.join(config_util.config_dir(), "java")
    os.makedirs(d, exist_ok=True)
    return d


def _exe():
    return "java.exe" if IS_WINDOWS else "java"


def _find_bin(root):
    for dirpath, _dirs, files in os.walk(root):
        if os.path.basename(dirpath) == "bin" and _exe() in files:
            return os.path.join(dirpath, _exe())
    return ""


def managed_javas():
    """{major: path} for runtimes this launcher downloaded."""
    out = {}
    for d in glob.glob(os.path.join(runtimes_dir(), "*")):
        name = os.path.basename(d)
        if name.isdigit() and os.path.isfile(os.path.join(d, ".ok")):
            exe = _find_bin(d)
            if exe:
                out[int(name)] = exe
    return out


def _target(major):
    if sys.platform.startswith("win"):
        os_name = "windows"
    elif sys.platform == "darwin":
        os_name = "mac"
    else:
        os_name = "linux"
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        arch = "x64"
    elif machine in ("aarch64", "arm64"):
        arch = "aarch64"
    else:
        raise JavaInstallError(
            f"No automatic Java download for this CPU ({machine}). "
            f"Install Java {major} yourself: {MANUAL_URL.format(major=major)}")
    return os_name, arch


def _fetch_asset(major):
    os_name, arch = _target(major)
    url = API.format(major=major, arch=arch, os=os_name)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            assets = json.loads(r.read())
    except Exception as e:
        raise JavaInstallError(
            f"Could not reach Adoptium ({e}). Download Java {major} yourself: {MANUAL_URL.format(major=major)}")
    if not assets:
        raise JavaInstallError(
            f"No Java {major} runtime is published for {os_name}/{arch}. "
            f"Try: {MANUAL_URL.format(major=major)}")
    pkg = assets[0]["binary"]["package"]
    return pkg["link"], pkg["checksum"].lower(), int(pkg.get("size") or 0), pkg["name"]


def _download(url, dest, total, progress_cb):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    sha = hashlib.sha256()
    done = last = 0
    with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
        total = total or int(r.headers.get("Content-Length") or 0)
        while True:
            if download_helper.CANCEL.is_set():
                raise download_helper.DownloadCancelled()
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
            sha.update(chunk)
            done += len(chunk)
            if progress_cb and done - last >= 262144:
                last = done
                progress_cb(done, total or done)
    if progress_cb:
        progress_cb(done, done)
    return sha.hexdigest()


def _inside(base, target):
    base = os.path.realpath(base)
    target = os.path.realpath(target)
    return target == base or target.startswith(base + os.sep)


def _extract(archive, dest):
    if archive.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for n in z.namelist():
                if not _inside(dest, os.path.join(dest, n)):
                    raise JavaInstallError("The Java archive contains an unsafe path.")
            z.extractall(dest)
        return
    with tarfile.open(archive, "r:gz") as t:
        try:
            t.extractall(dest, filter="data")
        except TypeError:                       # older Python without extraction filters
            for m in t.getmembers():
                if not _inside(dest, os.path.join(dest, m.name)):
                    raise JavaInstallError("The Java archive contains an unsafe path.")
            t.extractall(dest)


def install(major, log_cb=print, progress_cb=None):
    """Download and unpack a Temurin JRE. Returns the java executable path."""
    existing = managed_javas().get(major)
    if existing:
        return existing

    log_cb(f"[Java] Looking up Java {major} (Eclipse Temurin)...")
    url, want, size, name = _fetch_asset(major)

    root = runtimes_dir()
    final = os.path.join(root, str(major))
    work = tempfile.mkdtemp(prefix=f"java{major}_", dir=root)
    try:
        archive = os.path.join(work, name)
        log_cb(f"[Java] Downloading {name}...")
        got = _download(url, archive, size, progress_cb)
        if got != want:
            raise JavaInstallError("The Java download failed its checksum check. Please try again.")

        log_cb("[Java] Unpacking...")
        extract_dir = os.path.join(work, "x")
        os.makedirs(extract_dir)
        _extract(archive, extract_dir)
        if not _find_bin(extract_dir):
            raise JavaInstallError("The downloaded Java has no bin/java.")

        if os.path.isdir(final):
            shutil.rmtree(final)
        os.replace(extract_dir, final)
        open(os.path.join(final, ".ok"), "w").close()
    finally:
        shutil.rmtree(work, ignore_errors=True)

    exe = _find_bin(final)
    if not IS_WINDOWS:
        os.chmod(exe, os.stat(exe).st_mode | 0o111)
    log_cb(f"[Java] Java {major} ready: {exe}")
    return exe