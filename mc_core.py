#!/usr/bin/env python3
"""CreeperLess core: builds the Java command for an installed Minecraft version and runs it.

Also a small CLI:
    python3 mc_core.py [gui|list|remote|install|play|optifine|cli|help]
"""
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import uuid as uuidlib
import zipfile

LAUNCHER_NAME = "CreeperLess"
LAUNCHER_VERSION = "0.0.3"
DEBUG = bool(os.environ.get("CREEPERLESS_DEBUG"))

# ---------------------------------------------------------------- platform
if sys.platform.startswith("win"):
    OS_NAME = "windows"
elif sys.platform == "darwin":
    OS_NAME = "osx"
else:
    OS_NAME = "linux"

_machine = platform.machine().lower()
if _machine in ("i386", "i686", "x86"):
    OS_ARCH = "x86"
elif _machine in ("aarch64", "arm64"):
    OS_ARCH = "arm64"
else:
    OS_ARCH = "x86_64"
IS_64 = OS_ARCH != "x86"

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if OS_NAME == "windows" else 0

# ---------------------------------------------------------------- built-in profile icons
_DEFAULT_ICONS = [
    "Grass", "Dirt", "Cobblestone", "Stone", "Crafting_Table", "Furnace",
    "Chest", "Bookshelf", "TNT", "Diamond_Block", "Gold_Block", "Iron_Block",
    "Obsidian", "Bedrock", "Netherrack", "Glowstone", "End_Stone", "Creeper",
]


def _discover_icons():
    """Icon names = the picture files in images/ (falls back to a default list)."""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    names = []
    img_dir = os.path.join(base, "images")
    if os.path.isdir(img_dir):
        for f in sorted(os.listdir(img_dir)):
            stem, ext = os.path.splitext(f)
            if ext.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp") and stem not in names:
                names.append(stem)
    return names or list(_DEFAULT_ICONS)


BUILTIN_ICONS = _discover_icons()

# ---------------------------------------------------------------- minecraft folder
MC_DIR = None


def set_mc_dir(path):
    global MC_DIR
    MC_DIR = os.path.expanduser(path)


def get_mc_dir():
    if MC_DIR:
        return MC_DIR
    import utils.configutils.configutil as config_util
    return config_util.get_mc_dir()


# ---------------------------------------------------------------- small helpers
def maven_to_path(coord):
    """'group:artifact:version[:classifier][@ext]' -> relative path inside libraries/"""
    ext = "jar"
    if "@" in coord:
        coord, ext = coord.split("@", 1)
    parts = coord.split(":")
    grp, art, ver = parts[0].replace(".", "/"), parts[1], parts[2]
    classifier = f"-{parts[3]}" if len(parts) > 3 else ""
    return f"{grp}/{art}/{ver}/{art}-{ver}{classifier}.{ext}"


def offline_uuid(name):
    """The UUID an offline-mode server (online-mode=false) gives this player name."""
    h = bytearray(hashlib.md5(("OfflinePlayer:" + name).encode("utf-8")).digest())
    h[6] = (h[6] & 0x0F) | 0x30
    h[8] = (h[8] & 0x3F) | 0x80
    return str(uuidlib.UUID(bytes=bytes(h)))


def _lib_key(name):
    parts = name.split("@")[0].split(":")
    key = ":".join(parts[:2])
    if len(parts) > 3:
        key += ":" + parts[3]          # keep the classifier so natives don't collide
    return key


def _rule_ok(rules, features=None):
    """Mojang rule logic: the last matching rule wins; no rules means allowed."""
    if not rules:
        return True
    features = features or {}
    allowed = False
    for r in rules:
        match = True
        osi = r.get("os")
        if osi:
            if "name" in osi and osi["name"] != OS_NAME:
                match = False
            if match and "arch" in osi and osi["arch"] != OS_ARCH:
                match = False
        feats = r.get("features")
        if match and feats:
            for k, v in feats.items():
                if bool(features.get(k, False)) != bool(v):
                    match = False
                    break
        if match:
            allowed = (r.get("action") == "allow")
    return allowed


def _fill(text, sub):
    return re.sub(r"\$\{([^}]+)\}", lambda m: str(sub.get(m.group(1), "")), text)


def _expand(entries, features, sub):
    out = []
    for e in entries:
        if isinstance(e, str):
            vals = [e]
        else:
            if not _rule_ok(e.get("rules"), features):
                continue
            v = e.get("value", [])
            vals = [v] if isinstance(v, str) else list(v)
        out += [_fill(x, sub) for x in vals]
    return out


def _xmx(ram):
    s = str(ram or "4").strip().upper()
    if re.fullmatch(r"\d+[MG]", s):
        return s
    try:
        gb = float(s)
    except ValueError:
        gb = 4.0
    return f"{int(gb)}G" if gb == int(gb) else f"{int(gb * 1024)}M"


# ---------------------------------------------------------------- version json
def _load_version(mc_dir, ver_id, _depth=0):
    """Reads versions/<id>/<id>.json and merges 'inheritsFrom' parents (OptiFine, Forge...)."""
    if _depth > 8:
        raise RuntimeError("Version inheritance loop.")
    path = os.path.join(mc_dir, "versions", ver_id, f"{ver_id}.json")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Version {ver_id} is not installed ({path} is missing).")
    with open(path, encoding="utf-8") as f:
        meta = json.load(f)

    parent_id = meta.get("inheritsFrom")
    if not parent_id:
        meta["_jar_id"] = meta.get("jar") or ver_id
        return meta

    parent = _load_version(mc_dir, parent_id, _depth + 1)
    merged = dict(parent)
    for key, val in meta.items():
        if key in ("libraries", "arguments", "inheritsFrom"):
            continue
        merged[key] = val
    merged["libraries"] = list(meta.get("libraries", [])) + list(parent.get("libraries", []))   # child first

    p_args = parent.get("arguments") or {}
    c_args = meta.get("arguments")
    if c_args is not None:
        p_game = list(p_args.get("game") or [])
        if not p_game and parent.get("minecraftArguments"):
            p_game = parent["minecraftArguments"].split()
        merged["arguments"] = {
            "game": p_game + list(c_args.get("game") or []),
            "jvm": list(p_args.get("jvm") or []) + list(c_args.get("jvm") or []),
        }
    elif "minecraftArguments" in meta:
        merged.pop("arguments", None)               # child uses the old style and overrides the parent

    merged["id"] = ver_id
    merged["_jar_id"] = meta.get("jar") or parent["_jar_id"]
    return merged


# ---------------------------------------------------------------- classpath / natives / assets
def _classpath(mc_dir, meta, client_jar, log):
    entries, seen = [], set()
    for lib in meta.get("libraries", []):
        if not _rule_ok(lib.get("rules")):
            continue
        name = lib.get("name", "")
        if not name:
            continue
        key = _lib_key(name)
        if key in seen:
            continue
        dl = lib.get("downloads")
        art = (dl or {}).get("artifact")
        if dl is not None and art is None:
            continue                                  # natives-only library, not on the classpath
        rel = (art or {}).get("path") or maven_to_path(name)
        full = os.path.join(mc_dir, "libraries", *rel.split("/"))
        if not os.path.isfile(full):
            log(f"[Warn] missing library: {rel}")
            continue
        seen.add(key)
        entries.append(full)
    entries.append(client_jar)                        # the game jar goes last
    return os.pathsep.join(entries)


def _extract_natives(mc_dir, meta, natives_dir, log):
    shutil.rmtree(natives_dir, ignore_errors=True)
    os.makedirs(natives_dir, exist_ok=True)
    base = os.path.realpath(natives_dir)
    count = 0
    for lib in meta.get("libraries", []):
        if not _rule_ok(lib.get("rules")):
            continue
        natives = lib.get("natives")
        if not natives or OS_NAME not in natives:
            continue
        classifier = natives[OS_NAME].replace("${arch}", "64" if IS_64 else "32")
        info = ((lib.get("downloads") or {}).get("classifiers") or {}).get(classifier) or {}
        rel = info.get("path") or maven_to_path(f"{lib['name']}:{classifier}")
        jar = os.path.join(mc_dir, "libraries", *rel.split("/"))
        if not os.path.isfile(jar):
            log(f"[Warn] natives jar missing: {rel}")
            continue
        excludes = tuple((lib.get("extract") or {}).get("exclude", ["META-INF/"]))
        with zipfile.ZipFile(jar) as z:
            for n in z.namelist():
                if n.endswith("/") or n.startswith(excludes):
                    continue
                target = os.path.realpath(os.path.join(natives_dir, n))
                if not target.startswith(base + os.sep):
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(n) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                count += 1
    return count


def _prepare_assets(mc_dir, index_id, log):
    """Returns (assets_root, game_assets). Very old versions need the files copied to a plain folder."""
    assets_root = os.path.join(mc_dir, "assets")
    idx_path = os.path.join(assets_root, "indexes", f"{index_id}.json")
    if not os.path.isfile(idx_path):
        log(f"[Warn] asset index {index_id} not found, sounds and some textures may be missing")
        return assets_root, assets_root
    with open(idx_path, encoding="utf-8") as f:
        idx = json.load(f)
    if not (idx.get("virtual") or idx.get("map_to_resources")):
        return assets_root, assets_root

    if idx.get("virtual"):
        target_root = os.path.join(assets_root, "virtual", index_id)
    else:
        target_root = os.path.join(mc_dir, "resources")
    for name, obj in idx.get("objects", {}).items():
        if ".." in name.split("/"):
            continue
        h = obj["hash"]
        src = os.path.join(assets_root, "objects", h[:2], h)
        dst = os.path.join(target_root, *name.split("/"))
        if os.path.isfile(src) and not os.path.isfile(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
    return assets_root, target_root


def _pick_java(mc_dir, ver_id, java_path, log):
    if java_path:
        return java_path
    try:
        from helpers import java_helper
        import utils.configutils.configutil as config_util
        java, note = java_helper.java_for_version(mc_dir, ver_id, config_util.load_launcher_config())
        log(f"[Java] {java} ({note})")
        return java
    except ImportError:
        return "java"


# ---------------------------------------------------------------- build + run
def prepare_launch(ver_id, username="Player", ram_gb="4", mc_dir=None, extra_jvm_args="",
                   log_cb=print, java_path=None, uuid=None, access_token=None, user_type=None):
    """Builds everything needed to start the game and returns the command (nothing is started)."""
    mc_dir = mc_dir or get_mc_dir()
    meta = _load_version(mc_dir, ver_id)

    jar_id = meta["_jar_id"]
    client_jar = os.path.join(mc_dir, "versions", jar_id, f"{jar_id}.jar")
    if not os.path.isfile(client_jar):
        raise FileNotFoundError(f"Game jar is missing: {client_jar}. Install {jar_id} first.")

    main_class = meta.get("mainClass")
    if not main_class:
        raise RuntimeError(f"{ver_id}: the version file has no mainClass.")

    java = _pick_java(mc_dir, ver_id, java_path, log_cb)

    natives_dir = os.path.join(mc_dir, "versions", ver_id, "natives")
    _extract_natives(mc_dir, meta, natives_dir, log_cb)
    classpath = _classpath(mc_dir, meta, client_jar, log_cb)

    index_id = (meta.get("assetIndex") or {}).get("id") or meta.get("assets") or "legacy"
    assets_root, game_assets = _prepare_assets(mc_dir, index_id, log_cb)

    token = access_token or "0"
    uid = (uuid or offline_uuid(username)).replace("-", "")
    sub = {
        "auth_player_name": username,
        "version_name": ver_id,
        "game_directory": mc_dir,
        "assets_root": assets_root,
        "assets_index_name": index_id,
        "game_assets": game_assets,
        "auth_uuid": uid,
        "auth_access_token": token,
        "auth_session": f"token:{token}:{uid}",
        "auth_xuid": "0",
        "clientid": "",
        "user_type": user_type or "legacy",
        "user_properties": "{}",
        "version_type": meta.get("type", "release"),
        "natives_directory": natives_dir,
        "launcher_name": LAUNCHER_NAME,
        "launcher_version": LAUNCHER_VERSION,
        "classpath": classpath,
        "classpath_separator": os.pathsep,
        "library_directory": os.path.join(mc_dir, "libraries"),
    }
    features = {}          # demo mode, custom resolution, quick play: all off
    args = meta.get("arguments") or {}

    if args.get("jvm"):
        jvm = _expand(args["jvm"], features, sub)
    else:
        jvm = _expand([
            "-Djava.library.path=${natives_directory}",
            "-Dminecraft.launcher.brand=${launcher_name}",
            "-Dminecraft.launcher.version=${launcher_version}",
        ], features, sub)
    if "-cp" not in jvm and "-classpath" not in jvm:
        jvm += ["-cp", classpath]

    if args.get("game"):
        game = _expand(args["game"], features, sub)
    else:
        game = [_fill(x, sub) for x in (meta.get("minecraftArguments") or "").split()]

    extra = shlex.split(extra_jvm_args or "", posix=(OS_NAME != "windows"))
    cmd = (
        [java, f"-Xmx{_xmx(ram_gb)}"] + extra
        + ["-Dlog4j2.formatMsgNoLookups=true"]       # blunts the Log4Shell hole in older versions
        + jvm + [main_class] + game
    )
    return {"cmd": cmd, "cwd": mc_dir, "java": java, "main_class": main_class,
            "token": token, "natives": natives_dir}


def _redacted(plan):
    token = plan["token"]
    out = []
    for c in plan["cmd"]:
        if len(token) > 1:
            c = c.replace(token, "<hidden>")
        out.append(shlex.quote(c))
    return " ".join(out)


def launch_game(ver_id, username="Player", ram_gb="4", mc_dir=None, extra_jvm_args="",
                log_cb=print, java_path=None, uuid=None, access_token=None, user_type=None):
    """Starts the game and blocks until it exits (the GUI runs this in a thread). Returns the exit code."""
    mc_dir = mc_dir or get_mc_dir()
    log_cb(f"Preparing {ver_id} for {username} in {mc_dir}...")
    plan = prepare_launch(
        ver_id, username=username, ram_gb=ram_gb, mc_dir=mc_dir, extra_jvm_args=extra_jvm_args,
        log_cb=log_cb, java_path=java_path, uuid=uuid, access_token=access_token, user_type=user_type,
    )
    log_cb(f"Executing {plan['java']} ({plan['main_class']})...")
    if DEBUG:
        log_cb(_redacted(plan))                      # tokens are hidden

    proc = subprocess.Popen(
        plan["cmd"], cwd=plan["cwd"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=_NO_WINDOW,
    )
    try:
        for line in proc.stdout:
            log_cb(line.rstrip())
    finally:
        code = proc.wait()
    log_cb(f"Game exited with code {code}.")
    return code


# ---------------------------------------------------------------- CLI
def _progress(done, total):
    if total:
        print(f"\r  {done}/{total}  ({int(done * 100 / total)}%)", end="", flush=True)
        if done >= total:
            print()


HELP = """CreeperLess CLI
  gui                                   open the launcher window (default)
  list                                  installed versions
  remote [all]                          versions you can install (all = with snapshots)
  install <version>                     install a vanilla version
  play <version> [name] [ram_gb] [--ms] launch (--ms = use the saved Microsoft account)
  optifine <path_to_jar>                install OptiFine from a local jar
  cli                                   interactive prompt"""


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0].lower() if argv else "gui"
    rest = argv[1:]

    if cmd == "gui":
        import mc_gui
        mc_gui.main()
        return 0

    if cmd in ("help", "-h", "--help"):
        print(HELP)
        return 0

    if cmd == "cli":
        print(HELP)
        while True:
            try:
                line = input("> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return 0
            if not line:
                continue
            if line.lower() in ("q", "quit", "exit"):
                return 0
            try:
                main(shlex.split(line))
            except SystemExit:
                pass
            except Exception as e:
                print(f"Error: {e}")

    mc_dir = get_mc_dir()

    if cmd == "list":
        import utils.versionutils.get_version as version_util
        for v in version_util.get_installed_versions(mc_dir):
            print(v)
        return 0

    if cmd == "remote":
        import utils.getutil.getutil as get_util
        show_all = bool(rest and rest[0].lower() == "all")
        for v in get_util.get_manifest():
            if show_all or v.get("type") == "release":
                print(v["id"])
        return 0

    if cmd == "install":
        if not rest:
            print("Usage: install <version>")
            return 1
        import utils.versionutils.install_version_util as install_util
        install_util.install_version(rest[0], mc_dir=mc_dir, log_cb=print, progress_cb=_progress)
        return 0

    if cmd == "optifine":
        if not rest:
            print("Usage: optifine <path_to_jar>")
            return 1
        import utils.versionutils.install_version_util as install_util
        install_util.install_optifine(rest[0], mc_dir=mc_dir, log_cb=print, progress_cb=_progress)
        return 0

    if cmd == "play":
        use_ms = "--ms" in rest
        rest = [r for r in rest if r != "--ms"]
        if not rest:
            print("Usage: play <version> [username] [ram_gb] [--ms]")
            return 1
        import utils.configutils.configutil as config_util
        cfg = config_util.load_launcher_config()
        kwargs = {
            "username": rest[1] if len(rest) > 1 else cfg.get("username", "Player"),
            "ram_gb": rest[2] if len(rest) > 2 else cfg.get("ram_gb", "4"),
            "extra_jvm_args": cfg.get("jvm_args", "") if cfg.get("use_custom_jvm", bool(cfg.get("jvm_args"))) else "",
        }
        if use_ms:
            from helpers import ms_auth
            try:
                acc = ms_auth.ensure_valid()
            except ms_auth.AuthError as e:
                print(f"Microsoft login: {e}\nSign in from the launcher window first.")
                return 1
            kwargs.update(username=acc["name"], uuid=acc["uuid"], access_token=acc["mc_token"], user_type="msa")
        return launch_game(rest[0], mc_dir=mc_dir, log_cb=print, **kwargs)

    print(f"Unknown command: {cmd}\n\n{HELP}")
    return 1


if __name__ == "__main__":
    sys.exit(main())