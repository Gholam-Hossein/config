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
KEEP = 100       # posts kept per channel
PAGES = 8        # most pages per channel per run, about 20 posts each
MAX_CONFIGS = 2000
CONFIG_RE = re.compile(
    r"(?:vmess|vless|trojan|ss|ssr|hysteria2|hysteria|hy2|tuic)://[^\s<>\"'`]+", re.I)


def lines():
    text = (ROOT / "list.txt").read_text(encoding="utf-8-sig")
    return [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]


def is_sub(line):
    return line.startswith("http") and "//t.me/" not in line


def channels():
    names = []
    for line in lines():
        if not is_sub(line):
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


def get(url):
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    return r.text


def fetch(channel, known):
    """Page back until KEEP posts, or until old posts if we already have enough."""
    posts, before = [], None
    for _ in range(PAGES):
        url = f"https://t.me/s/{channel}" + (f"?before={before}" if before else "")
        try:
            page = parse(get(url), channel)
        except requests.RequestException:
            if posts:
                break
            raise
        if not page:
            break
        posts += page
        if len(known) >= KEEP and any(p["id"] in known for p in page):
            break
        if len(posts) >= KEEP:
            break
        before = min(p["id"] for p in page)
        if before <= 1:
            break
        time.sleep(1)
    return posts


def b64(text):
    text = "".join(text.split())
    return base64.b64decode(text + "=" * (-len(text) % 4), altchars=None).decode("utf-8", "ignore")


def fetch_sub(url):
    body = get(url.split("#")[0])
    if "://" not in body:
        try:
            body = b64(body)
        except ValueError:
            return []
    return CONFIG_RE.findall(body)


def key(config):
    """Same server with a different name counts as a duplicate."""
    if config.lower().startswith("vmess://"):
        try:
            data = json.loads(b64(config[8:]))
            data.pop("ps", None)
            return "vmess" + json.dumps(data, sort_keys=True)
        except (ValueError, AttributeError):
            pass
    return config.split("#")[0]


def load():
    posts = []
    for path in (ROOT / "posts").glob("*.json"):
        try:
            posts += json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print(f"cannot read {path.name}")
    return posts


def write(name, content):
    tmp = ROOT / (name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(ROOT / name)


def run():
    (ROOT / "posts").mkdir(exist_ok=True)
    (ROOT / "configs").mkdir(exist_ok=True)
    posts = {(p["channel"], p["id"]): p for p in load()}
    ok = 0
    for ch in channels():
        try:
            new = fetch(ch, {i for c, i in posts if c == ch})
        except requests.RequestException as e:
            print(f"{ch}: ERROR {e}")
            continue
        print(f"{ch}: {len(new)} posts")
        ok += bool(new)
        posts.update({(p["channel"], p["id"]): p for p in new})
    subs = []
    for url in filter(is_sub, lines()):
        try:
            found = fetch_sub(url)
        except requests.RequestException as e:
            print(f"{url}: ERROR {e}")
            continue
        print(f"{url}: {len(found)} configs")
        ok += bool(found)
        subs += found
    if not ok:
        print("nothing fetched; files left unchanged")
        return False

    result = []
    for ch in channels():
        mine = sorted((p for p in posts.values() if p["channel"] == ch),
                      key=lambda p: p["id"], reverse=True)
        if mine:
            write(f"posts/{ch}.json", json.dumps(mine[:KEEP], ensure_ascii=False, indent=1))
        own = {}
        for p in mine[:KEEP]:
            for c in CONFIG_RE.findall(p["text"]):
                own.setdefault(key(c), c)
        write(f"configs/{ch}.txt", "\n".join(own.values()))
        result += mine[:KEEP]
    result.sort(key=lambda p: p["date"] or "", reverse=True)

    # subscriptions first, then newest posts, without duplicates
    found = subs + [c for p in result for c in CONFIG_RE.findall(p["text"])]
    unique = {}
    for c in found:
        unique.setdefault(key(c), c)
    configs = list(unique.values())[:MAX_CONFIGS]
    joined = "\n".join(configs)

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
