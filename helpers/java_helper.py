import os
import re
import json
import glob
import shutil
import subprocess
from helpers.platform_helper import IS_WINDOWS

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
_major_cache = {}


def _exe():
    return "java.exe" if IS_WINDOWS else "java"


def _java_patterns():
    patterns = []
    if IS_WINDOWS:
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if not base:
                continue
            for vendor in ("Java", "Eclipse Adoptium", "Microsoft", "Zulu", "BellSoft", "Amazon Corretto"):
                patterns.append(os.path.join(base, vendor, "*", "bin", _exe()))
    else:
        patterns += [
            "/usr/lib/jvm/*/bin/java",
            "/usr/lib/jvm/*/jre/bin/java",
            os.path.expanduser("~/.sdkman/candidates/java/*/bin/java"),
        ]
    return patterns


def find_java():
    """Best-guess default Java path, or '' if none found."""
    home = os.environ.get("JAVA_HOME")
    if home:
        p = os.path.join(home, "bin", _exe())
        if os.path.isfile(p):
            return p

    found = shutil.which("java")
    if found:
        return found

    for pat in _java_patterns():
        hits = sorted(glob.glob(pat), reverse=True)
        if hits:
            return hits[0]
    return ""


def resolve(path=""):
    """Configured path if valid, else auto-detect, else plain 'java'."""
    path = os.path.expanduser((path or "").strip())
    if path and os.path.isfile(path):
        return path
    return find_java() or "java"


def test_java(path):
    """Returns the first line of `java -version`. Raises on failure."""
    r = subprocess.run([path, "-version"], capture_output=True, text=True,
                       timeout=10, creationflags=_NO_WINDOW)
    out = (r.stderr or r.stdout).strip().splitlines()
    if r.returncode != 0 or not out:
        raise RuntimeError("java -version failed")
    return out[0]


def java_major(path):
    """Major version of a Java executable (8, 17, 21...), 0 if unknown."""
    if path in _major_cache:
        return _major_cache[path]
    major = 0
    try:
        r = subprocess.run([path, "-version"], capture_output=True, text=True,
                           timeout=10, creationflags=_NO_WINDOW)
        m = re.search(r'version "(\d+)(?:\.(\d+))?', r.stderr or r.stdout)
        if m:
            major = int(m.group(1))
            if major == 1 and m.group(2):
                major = int(m.group(2))
    except Exception:
        pass
    _major_cache[path] = major
    return major


def installed_javas():
    """{major_version: path} for every Java found on this PC, plus ones the launcher downloaded."""
    candidates = [find_java()]
    home = os.environ.get("JAVA_HOME")
    if home:
        candidates.append(os.path.join(home, "bin", _exe()))
    for pat in _java_patterns():
        candidates += glob.glob(pat)

    found = {}
    for c in candidates:
        if c and os.path.isfile(c):
            m = java_major(c)
            if m and m not in found:
                found[m] = c

    try:
        from helpers import java_installer
        for m, p in java_installer.managed_javas().items():
            found.setdefault(m, p)
    except Exception:
        pass
    return found


def required_major(mc_dir, ver_id):
    """Java version Mojang says this version needs (follows inheritsFrom, e.g. OptiFine). Default 8."""
    seen = set()
    while ver_id and ver_id not in seen:
        seen.add(ver_id)
        p = os.path.join(mc_dir, "versions", ver_id, f"{ver_id}.json")
        try:
            with open(p, encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, ValueError):
            break
        jv = meta.get("javaVersion", {}).get("majorVersion")
        if jv:
            return int(jv)
        ver_id = meta.get("inheritsFrom")
    return 8


def missing_major(mc_dir, ver_id, cfg):
    """Java major version this profile needs but the PC doesn't have, else None."""
    manual = os.path.expanduser((cfg.get("java_path") or "").strip())
    if manual and os.path.isfile(manual):
        return None
    need = required_major(mc_dir, ver_id)
    javas = installed_javas()
    if need in javas:
        return None
    if need > 8 and any(m > need for m in javas):   # newer versions run on a newer Java
        return None
    return need


def java_for_version(mc_dir, ver_id, cfg):
    """Returns (path, note). A Java path set in Settings always wins."""
    manual = os.path.expanduser((cfg.get("java_path") or "").strip())
    if manual and os.path.isfile(manual):
        return manual, "from Settings"

    need = required_major(mc_dir, ver_id)
    javas = installed_javas()
    if need in javas:
        return javas[need], f"Java {need}"

    if need > 8:
        newer = sorted(m for m in javas if m > need)
        if newer:
            return javas[newer[0]], f"Java {newer[0]} (wanted {need})"

    fallback = find_java() or "java"
    return fallback, f"no Java {need} found"


def use_java(path):
    """Put this Java first on PATH for code that just runs 'java'."""
    if not path or not os.path.isfile(path):
        return
    bin_dir = os.path.dirname(path)
    os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")
    os.environ["JAVA_HOME"] = os.path.dirname(bin_dir)


def jvm_enabled(cfg):
    """Old configs with saved args count as enabled."""
    return bool(cfg.get("use_custom_jvm", bool(cfg.get("jvm_args"))))


def effective_jvm_args(cfg):
    return cfg.get("jvm_args", "") if jvm_enabled(cfg) else ""