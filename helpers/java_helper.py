import os
import glob
import shutil
import subprocess
from helpers.platform_helper import IS_WINDOWS

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0


def _exe():
    return "java.exe" if IS_WINDOWS else "java"


def find_java():
    """Best-guess Java path, or '' if none found."""
    home = os.environ.get("JAVA_HOME")
    if home:
        p = os.path.join(home, "bin", _exe())
        if os.path.isfile(p):
            return p

    found = shutil.which("java")
    if found:
        return found

    patterns = []
    if IS_WINDOWS:
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            if not base:
                continue
            for vendor in ("Java", "Eclipse Adoptium", "Microsoft", "Zulu", "BellSoft", "Amazon Corretto"):
                patterns.append(os.path.join(base, vendor, "*", "bin", _exe()))
    else:
        patterns.append("/usr/lib/jvm/*/bin/java")

    for pat in patterns:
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


def jvm_enabled(cfg):
    """Old configs with saved args count as enabled."""
    return bool(cfg.get("use_custom_jvm", bool(cfg.get("jvm_args"))))


def effective_jvm_args(cfg):
    return cfg.get("jvm_args", "") if jvm_enabled(cfg) else ""