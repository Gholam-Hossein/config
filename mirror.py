#!/usr/bin/env python3
"""Mirror public Telegram channels from t.me/s/<channel>.

python mirror.py               run once
python mirror.py --loop 30     run every 30 minutes (for a VPS)
"""
import base64, json, re, sys, time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
KEEP = 100  # posts kept per channel
CONFIG_RE = re.compile(
    r"(?:vmess|vless|trojan|ss|ssr|hysteria2|hysteria|hy2|tuic)://[^\s<>\"'`]+", re.I)


def channels():
    names = []
    for line in (ROOT / "list.txt").read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name = line.split("?")[0].rstrip("/").split("/")[-1].lstrip("@")
            if name not in names:
                names.append(name)
    return names


def bg_url(tag):
    m = re.search(r"url\(['\"]?(.*?)['\"]?\)", tag.get("style", ""))
    return m.group(1) if m else None


def parse(html, channel):
    posts = []
    for msg in BeautifulSoup(html, "html.parser").select(".tgme_widget_message[data-post]"):
        post_id = int(msg["data-post"].split("/")[-1])
        bodies = [t for t in msg.select(".tgme_widget_message_text")
                  if not t.find_parent(class_="tgme_widget_message_reply")]
        text = ""
        if bodies:
            for br in bodies[-1].find_all("br"):
                br.replace_with("\n")
            text = bodies[-1].get_text().strip()
        date = msg.select_one(".tgme_widget_message_date time")
        posts.append({
            "channel": channel,
            "id": post_id,
            "date": date.get("datetime") if date else None,
            "url": f"https://t.me/{channel}/{post_id}",
            "text": text,
            "images": [u for a in msg.select(".tgme_widget_message_photo_wrap") if (u := bg_url(a))],
            "videos": [v["src"] for v in msg.select("video[src]")],
        })
    return posts


def fetch(channel):
    r = requests.get(f"https://t.me/s/{channel}",
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    return parse(r.text, channel)


def load():
    try:
        return json.loads((ROOT / "posts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def write(name, content):
    tmp = ROOT / (name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(ROOT / name)


def run():
    posts = {(p["channel"], p["id"]): p for p in load()}
    ok = 0
    for ch in channels():
        try:
            new = fetch(ch)
        except requests.RequestException as e:
            print(f"{ch}: ERROR {e}")
            continue
        print(f"{ch}: {len(new)} posts")
        ok += bool(new)
        posts.update({(p["channel"], p["id"]): p for p in new})
    if not ok:
        print("nothing fetched; files left unchanged")
        return False

    result = []
    for ch in channels():
        mine = sorted((p for p in posts.values() if p["channel"] == ch),
                      key=lambda p: p["id"], reverse=True)
        result += mine[:KEEP]
    result.sort(key=lambda p: p["date"] or "", reverse=True)

    # newest first, without duplicates
    configs = list(dict.fromkeys(
        c for p in result for c in CONFIG_RE.findall(p["text"])))[:500]
    joined = "\n".join(configs)

    write("posts.json", json.dumps(result, ensure_ascii=False, indent=1))
    write("configs.txt", joined)
    write("sub.txt", base64.b64encode(joined.encode()).decode())
    print(f"saved {len(result)} posts, {len(configs)} configs")
    return True


if __name__ == "__main__":
    if "--loop" in sys.argv:
        minutes = int(sys.argv[sys.argv.index("--loop") + 1])
        while True:
            try:
                run()
            except Exception as e:
                print("ERROR", e)
            time.sleep(minutes * 60)
    else:
        sys.exit(0 if run() else 1)
