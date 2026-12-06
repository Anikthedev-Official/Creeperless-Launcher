#!/usr/bin/env python3
import os

import sys
import json
import time
import uuid
import shutil
import zipfile
import subprocess
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import utils.versionutils.install_version_util as version_util1
import utils.versionutils.get_version as version_util2
import utils.configutils.configutil as config_util
import utils.configutils.urlutil as urlutil
import utils.LPUtil.LauncherProfileUtil as lp_util
from helpers import java_helper
from helpers.platform_helper import IS_WINDOWS, IS_MAC

OS_NAME = "windows" if IS_WINDOWS else ("osx" if IS_MAC else "linux")
_NATIVE_EXTS = (".dll",) if IS_WINDOWS else ((".dylib", ".jnilib") if IS_MAC else (".so",))
_CFG = config_util.load_launcher_config()
MC_DIR = _CFG["mc_dir"]
DEFAULT_USER = _CFG["username"]

OPTIFINE_DOWNLOADS_URL = urlutil.OPTIFINE_DOWNLOADS_URL
MANIFEST_URL = urlutil.MANIFEST_URL
RESOURCES_URL = urlutil.RESOURCES_URL
NEWS_URL = "https://launchercontent.mojang.com/v2/javaPatchNotes.json"
BUILTIN_ICONS = urlutil.BUILTIN_ICONS

def set_mc_dir(new_dir):
    global MC_DIR
    MC_DIR = os.path.expanduser(new_dir.strip())
    cfg = config_util.load_launcher_config()
    cfg["mc_dir"] = MC_DIR
    config_util.save_launcher_config(cfg)
    os.makedirs(os.path.join(MC_DIR, "versions"), exist_ok=True)
    return MC_DIR

def maven_to_path(coord):
    parts = coord.split(":")
    grp, art, ver = parts[0].replace(".", "/"), parts[1], parts[2]
    classifier = f"-{parts[3]}" if len(parts) > 3 else ""
    return f"{grp}/{art}/{ver}/{art}-{ver}{classifier}.jar"

def load_merged_json(vid, mc_dir=None):
    mc_dir = mc_dir or MC_DIR
    jpath = os.path.join(mc_dir, "versions", vid, f"{vid}.json")
    if not os.path.exists(jpath):
        raise FileNotFoundError(f"Missing version JSON: {jpath}")
    with open(jpath, "r") as f:
        data = json.load(f)
    if "inheritsFrom" in data:
        parent = load_merged_json(data["inheritsFrom"], mc_dir)
        data["libraries"] = data.get("libraries", []) + parent.get("libraries", [])
        data.setdefault("assetIndex", parent.get("assetIndex"))
        data.setdefault("assets", parent.get("assets"))
        data.setdefault("javaVersion", parent.get("javaVersion"))
        if "arguments" in parent:
            data.setdefault("arguments", {})
            data["arguments"]["game"] = parent["arguments"].get("game", []) + data["arguments"].get("game", [])
            data["arguments"]["jvm"] = parent["arguments"].get("jvm", []) + data["arguments"].get("jvm", [])
        elif "minecraftArguments" in parent and "minecraftArguments" not in data:
            data["minecraftArguments"] = parent["minecraftArguments"]
        child_jar = os.path.join(mc_dir, "versions", vid, f"{vid}.jar")
        if not os.path.exists(child_jar):
            data["_client_jar"] = os.path.join(mc_dir, "versions", data["inheritsFrom"], f"{data['inheritsFrom']}.jar")
    data.setdefault("_client_jar", os.path.join(mc_dir, "versions", vid, f"{vid}.jar"))
    return data

def rule_allows(rules):
    if not rules:
        return True
    allowed = False
    for r in rules:
        action = r.get("action") == "allow"
        os_info = r.get("os", {})
        if not os_info or os_info.get("name") == "linux":
            allowed = action
    return allowed

def launch_game(ver_id, username, ram_gb, mc_dir, extra_jvm_args="", log_cb=print,
                java_path=None, uuid=None, access_token=None, user_type=None):
    cfg = config_util.load_launcher_config()
    mc_dir = mc_dir or cfg.get("mc_dir") or MC_DIR
    username = username or cfg.get("username") or DEFAULT_USER
    ram_gb = str(ram_gb or cfg.get("ram_gb") or "4")
    extra_jvm_args = extra_jvm_args if extra_jvm_args is not None else cfg.get("jvm_args", "")

    log_cb(f"Preparing {ver_id} for {username} in {mc_dir}...")
    lp_util.upsert_launcher_profile(ver_id, mc_dir=mc_dir, select=True)

    # Check if profile specifies a custom sub-gameDir
    prof_data = config_util.load_launcher_profiles(mc_dir)
    sel_prof = prof_data.get("profiles", {}).get(prof_data.get("selectedProfile", ""), {})
    game_dir = sel_prof.get("gameDir") or mc_dir
    os.makedirs(game_dir, exist_ok=True)

    meta = load_merged_json(ver_id, mc_dir)
    natives_dir = os.path.join(mc_dir, "versions", ver_id, "natives")
    os.makedirs(natives_dir, exist_ok=True)

    cp = []
    for lib in meta.get("libraries", []):
        if not rule_allows(lib.get("rules")):
            continue
        rel = lib.get("downloads", {}).get("artifact", {}).get("path") or maven_to_path(lib["name"])
        jar_path = os.path.join(mc_dir, "libraries", rel)
        if os.path.exists(jar_path) and jar_path not in cp:
            cp.append(jar_path)
        natives = lib.get("natives", {})
        if OS_NAME in natives:
            nat_key = natives[OS_NAME].replace("${arch}", "64")
            nat_info = lib.get("downloads", {}).get("classifiers", {}).get(nat_key, {})
            nat_rel = nat_info.get("path") or maven_to_path(f"{lib['name']}:{nat_key}")
            nat_jar = os.path.join(mc_dir, "libraries", nat_rel)
            if os.path.exists(nat_jar):
                with zipfile.ZipFile(nat_jar, "r") as z:
                    for member in z.namelist():
                        if member.endswith(_NATIVE_EXTS):
                            z.extract(member, natives_dir)

    cp.append(meta["_client_jar"])

    req_java = meta.get("javaVersion", {}).get("majorVersion", 17)
    java_bin = java_helper.resolve(config_util.load_launcher_config().get("java_path", ""))
    if req_java <= 8 and os.path.exists("/usr/lib/jvm/java-8-openjdk-amd64/bin/java"):
        java_bin = "/usr/lib/jvm/java-8-openjdk-amd64/bin/java"
    elif req_java >= 17 and os.path.exists("/usr/lib/jvm/java-17-openjdk-amd64/bin/java"):
        java_bin = "/usr/lib/jvm/java-17-openjdk-amd64/bin/java"

    assets_dir = os.path.join(mc_dir, "assets")
    asset_idx = meta.get("assets", meta.get("assetIndex", {}).get("id", "1.19"))

    vars_map = {
        "${auth_player_name}": username,
        "${version_name}": ver_id,
        "${game_directory}": game_dir,
        "${assets_root}": assets_dir,
        "${assets_index_name}": asset_idx,
        "${auth_uuid}": uuid or "00000000-0000-0000-0000-000000000000",
        "${auth_access_token}": access_token or "0",
        "${auth_session}": access_token or "0",
        "${user_type}": user_type or "legacy",
        "${auth_xuid}": "0",
        "${clientid}": "",
        "${version_type}": meta.get("type", "release"),
        "${natives_directory}": natives_dir,
        "${launcher_name}": "custom-mc",
        "${launcher_version}": "1.0",
        "${classpath}": os.pathsep.join(cp),
        "${user_properties}": "{}",
    }

    def sub_vars(s):
        for k, v in vars_map.items():
            s = s.replace(k, v)
        return s

    game_args = []
    if "arguments" in meta:
        for item in meta["arguments"].get("game", []):
            if isinstance(item, str):
                game_args.append(sub_vars(item))
    elif "minecraftArguments" in meta:
        game_args = [sub_vars(x) for x in meta["minecraftArguments"].split()]

    START_PREFILLED_FLAGS = {
        "--version",
        "--accessToken",
        "--assetsDir",
        "--assetIndex",
        "--userProperties",
    }

    main_class = meta.get("mainClass", "")
    is_start_main = main_class == "Start"

    if is_start_main:
        filtered_args = []
        skip_next = False
        for token in game_args:
            if skip_next:
                skip_next = False
                continue
            if token in START_PREFILLED_FLAGS:
                skip_next = True
                continue
            filtered_args.append(token)
        game_args = filtered_args

    required_args = [
        ("--username", username),
        ("--version", ver_id),
        ("--gameDir", game_dir),
        ("--assetsDir", assets_dir),
        ("--assetIndex", asset_idx),
        ("--uuid", "00000000-0000-0000-0000-000000000000"),
        ("--accessToken", "0"),
        ("--userType", "legacy"),
    ]
    for flag, val in required_args:
        if is_start_main and flag in START_PREFILLED_FLAGS:
            continue
        if flag not in game_args:
            game_args.extend([flag, val])

    if main_class == "net.minecraft.launchwrapper.Launch" and "--tweakClass" not in game_args:
        if "optifine" in ver_id.lower():
            game_args.extend(["--tweakClass", "optifine.OptiFineTweaker"])
        else:
            game_args.extend(["--tweakClass", "net.minecraft.launchwrapper.AlphaVanillaTweaker"])
    jvm_args = [
        f"-Djava.library.path={natives_dir}",
        f"-Dminecraft.client.jar={meta['_client_jar']}",
        f"-Xmx{ram_gb}G",
    ]
    if extra_jvm_args.strip():
        jvm_args.extend(extra_jvm_args.strip().split())

    if req_java >= 17:
        jvm_args.extend([
            "--add-opens", "java.base/java.lang=ALL-UNNAMED",
            "--add-opens", "java.base/java.util=ALL-UNNAMED",
            "--add-opens", "java.base/java.io=ALL-UNNAMED",
        ])
    jvm_args.extend(["-cp", ":".join(cp)])

    cmd = [java_bin] + jvm_args + [main_class] + game_args
    log_cb(f"Executing {java_bin} ({main_class})...")
    proc = subprocess.Popen(cmd, cwd=game_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        log_cb(line.rstrip())
    proc.wait()
    log_cb(f"Game exited with code {proc.returncode}.")
def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "list"
    if action == "list":
        for v in version_util2.get_installed_versions():
            print(v)
    elif action == "dir" and len(sys.argv) > 2:
        print("MC_DIR set to:", set_mc_dir(sys.argv[2]))
    elif action == "install" and len(sys.argv) > 2:
        version_util1.install_version(sys.argv[2])
    elif action == "optifine" and len(sys.argv) > 2:
        arg = sys.argv[2]
        if arg.endswith(".jar") and os.path.exists(arg):
            version_util1.install_optifine(arg)
        else:
            version_util2.download_and_install_optifine(arg)
    elif action == "play" and len(sys.argv) > 2:
        ver = sys.argv[2]
        user = sys.argv[3] if len(sys.argv) > 3 else None
        ram = sys.argv[4] if len(sys.argv) > 4 else None
        launch_game(ver, user, ram)
    else:
        print("Usage: creeperless-cli [list | dir <path> | install <ver> | optifine <ver|OptiFine.jar> | play <ver> [user] [ram_gb]]")


if __name__ == "__main__":
    main()