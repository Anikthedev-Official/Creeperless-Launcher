from utils.configutils.urlutil import MANIFEST_URL, NEWS_URL
import urllib.request
import urllib.parse
import json

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "CustomMCLauncher/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def get_manifest():
    return fetch_json( MANIFEST_URL).get("versions", [])



    
def get_minecraft_news(limit=120, include_snapshots=False):
    data = fetch_json(NEWS_URL)
    entries = data.get("entries", [])

    filtered = []
    for item in entries:
        entry_type = (item.get("type") or "release").lower()
        if not include_snapshots and "snapshot" in entry_type:
            continue
        filtered.append(item)
        if len(filtered) >= limit:
            break

    news_list = []
    for item in filtered:
        img_path = item.get("image", {}).get("url", "")
        img_url = f"https://launchercontent.mojang.com{img_path}" if img_path.startswith("/") else img_path
        news_list.append({
            "title": item.get("title", "Minecraft Update"),
            "version": item.get("version", ""),
            "type": item.get("type", "release"),
            "body": item.get("shortText", ""),
            "image_url": img_url,
        })
    return news_list