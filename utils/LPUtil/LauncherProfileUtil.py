import time as _time
import uuid
import os
import utils.configutils.configutil  as config_util


def upsert_launcher_profile(ver_id, name=None, icon=None, profile_type="custom", mc_dir=None, select=True, java_args=None, game_dir=None, profile_key=None):
    """Creates or updates a profile entry in launcher_profiles.json and sets lastUsed."""
    mc_dir = mc_dir or config_util.MC_DIR
    data = config_util.load_launcher_profiles(mc_dir)
    profiles = data["profiles"]
    now_iso = _time.strftime("%Y-%m-%dT%H:%M:%S.000Z", _time.gmtime())

    target_key = profile_key
    if not target_key:
        for key, prof in profiles.items():
            if prof.get("lastVersionId") == ver_id:
                target_key = key
                break

    if not target_key or target_key not in profiles:
        target_key = target_key or uuid.uuid4().hex
        profiles[target_key] = {
            "created": now_iso,
            "icon": icon or "Grass",
            "lastUsed": now_iso,
            "lastVersionId": ver_id,
            "name": name or ver_id,
            "type": profile_type,
        }
    else:
        profiles[target_key]["lastUsed"] = now_iso
        profiles[target_key]["lastVersionId"] = ver_id
        if name:
            profiles[target_key]["name"] = name
        if icon:
            profiles[target_key]["icon"] = icon

    if java_args is not None:
        profiles[target_key]["javaArgs"] = java_args
    if game_dir is not None:
        if game_dir.strip():
            profiles[target_key]["gameDir"] = game_dir.strip()
        else:
            profiles[target_key].pop("gameDir", None)

    if select:
        data["selectedProfile"] = target_key
    config_util.save_launcher_profiles(data, mc_dir)
    return target_key


def get_selected_profile_version(mc_dir=None):
    """Returns the lastVersionId of the active profile in launcher_profiles.json."""
    mc_dir = mc_dir or config_util.MC_DIR
    data = config_util.load_launcher_profiles(mc_dir)
    sel = data.get("selectedProfile", "")
    profiles = data.get("profiles", {})
    if sel in profiles:
        return profiles[sel].get("lastVersionId")
    if profiles:
        latest = max(profiles.values(), key=lambda p: p.get("lastUsed", ""))
        return latest.get("lastVersionId")
    return None
def _default_profiles_data():
    return {
        "profiles": {},
        "selectedProfile": "",
        "settings": {
            "crashAssistance": True,
            "enableAdvanced": True,
            "enableHistorical": True,
            "enableReleases": True,
            "enableSnapshots": False,
        },
        "version": 3,
    }

