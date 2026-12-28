"""Find what is going viral in the survival-story Shorts niche, so the nightly story task can borrow what works.

Free, no key: reads YouTube's public search pages for a few niche searches (youtube/lessons/watch.json),
remembers channels that keep showing up with big numbers, and reads those channels' public RSS feeds,
which give each recent video's views and upload date. Results go to youtube/lessons/trends.json;
lessons.py shows them in lessons.md.

Only titles, channels and numbers are kept. The nightly task borrows formats, hook and title patterns,
pacing and topics (true stories are public history), never other creators' scripts, footage or audio.

  python trends.py
"""
import datetime as dt, json, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

YT = pathlib.Path(__file__).resolve().parents[1]
WATCH = YT / "lessons" / "watch.json"
OUT = YT / "lessons" / "trends.json"
NOW = dt.datetime.now(dt.timezone.utc)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9", "Cookie": "CONSENT=YES+1"}
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
DEFAULT_WATCH = {
    "note": "Searches and channels trends.py checks each night. Edit freely. Channels found by search are added automatically.",
    "own_channel": "@HumanLimits-h4s",
    "searches": ["true survival story", "survival story shorts", "trapped underwater survival story", "lost at sea survival story",
                 "cave diving gone wrong", "mountain climbing disaster story", "plane crash survivor story",
                 "submarine disaster story", "stranded alone survival story", "miners trapped rescue story"],
    "channels": {},
}


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or i == tries - 1:
                raise
            time.sleep(10 * (i + 1))


def load(p, default):
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return default


def count(text):
    """'1.2M views' / '1,234,567 views' / '12K' -> int"""
    text = (text or "").replace("\u00a0", " ")
    m = re.search(r"([\d.,]+)\s*([KMB]?)\s+views", text, re.I) or re.search(r"([\d.,]+)\s*([KMB]?)", text, re.I)
    if not m:
        return 0
    try:
        n = float(m.group(1).replace(",", ""))
    except ValueError:
        return 0
    if m.group(2):
        n *= {"K": 1e3, "M": 1e6, "B": 1e9}[m.group(2).upper()]
    return int(n)


def seconds(text):
    parts = [int(x) for x in re.findall(r"\d+", text or "")]
    s = 0
    for p in parts:
        s = s * 60 + p
    return s or None


def txt(o):
    if not isinstance(o, dict): return ""
    if "simpleText" in o: return o["simpleText"]
    if "runs" in o: return "".join(r.get("text", "") for r in o["runs"])
    return o.get("content", "")


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)


NICHE = re.compile(r"surviv|trapped|stranded|rescue|lost at sea|alone|alive|days|ocean|cave|mountain|everest|desert|jungle|arctic|"
                   r"island|raft|crash|sinking|sank|submarine|diver|miner|storm|frozen|ice|avalanche|shipwreck|castaway", re.I)
FILTERS = {"this year": "EgIIBQ%3D%3D", "short length": "EgIYAQ%3D%3D"}


def age_days(text):
    """'2w ago' / '3 months ago' / 'Streamed 5 days ago' -> days (None if unknown)"""
    m = re.search(r"(\d+)\s*(s|sec|m|min|h|hour|d|day|w|week|mo|month|y|year)", text or "", re.I)
    if not m:
        return None
    unit = m.group(2).lower()
    mult = {"s": 0, "sec": 0, "m": 0, "min": 0, "h": 1 / 24, "hour": 1 / 24, "d": 1, "day": 1, "w": 7, "week": 7,
            "mo": 30, "month": 30, "y": 365, "year": 365}[unit]
    return max(int(m.group(1)) * mult, 0.25)


def lockup(v):
    """a Shorts tile on the search page: its title and '4.3M views' text sit in generic content fields"""
    s = json.dumps(v)
    texts = [json.loads(f'"{x}"') for x in re.findall(r'"(?:content|accessibilityText)":\s*"((?:[^"\\]|\\.){4,300})"', s)]
    views = next((x for x in texts if re.fullmatch(r"[\d.,]+\s*[KMB]?\s+views.*", x.strip())), "") or \
        next((x for x in texts if re.search(r"[\d.,]+\s*[KMB]?\s+views", x)), "")
    title = next((x for x in texts if x not in ("Add to queue", "Send feedback") and " views" not in x), "")
    vid = re.search(r'"videoId":\s*"([\w-]{11})"', s)
    return {"id": vid.group(1) if vid else None, "title": title, "views": count(views), "length": None,
            "age": views.split("\u00b7")[-1].strip() if "\u00b7" in views else "", "channel": "", "channel_id": "", "short": True}


def search(q, sp):
    url = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q}) + "&sp=" + sp
    page = get(url)
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S) or re.search(r'ytInitialData"\]\s*=\s*(\{.*?\});', page, re.S)
    if not m:
        raise RuntimeError("no ytInitialData on the search page")
    data = json.loads(m.group(1))
    out = []
    for d in walk(data):
        if "videoRenderer" in d:
            v = d["videoRenderer"]
            own = (v.get("ownerText") or {}).get("runs", [{}])[0]
            out.append({"id": v.get("videoId"), "title": txt(v.get("title")), "views": count(txt(v.get("viewCountText"))),
                        "length": seconds(txt(v.get("lengthText"))), "age": txt(v.get("publishedTimeText")),
                        "channel": own.get("text", ""),
                        "channel_id": own.get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId", "")})
        elif "shortsLockupViewModel" in d:
            out.append(lockup(d["shortsLockupViewModel"]))
        elif "reelItemRenderer" in d:
            v = d["reelItemRenderer"]
            out.append({"id": v.get("videoId"), "title": txt(v.get("headline")), "views": count(txt(v.get("viewCountText"))),
                        "length": None, "age": "", "channel": "", "channel_id": "", "short": True})
    return [x for x in out if x["id"] and x["title"]]


def feed(cid):
    root = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"))
    name = root.findtext("a:title", "", NS)
    vids = []
    for e in root.findall("a:entry", NS):
        st = e.find("m:group/m:community/m:statistics", NS)
        pub = e.findtext("a:published", "", NS)
        try:
            days = max((NOW - dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))).total_seconds() / 86400, 0.25)
        except ValueError:
            continue
        views = int(st.get("views", 0)) if st is not None else 0
        link = e.find("a:link", NS)
        href = link.get("href", "") if link is not None else ""
        vids.append({"id": e.findtext("yt:videoId", "", NS), "title": e.findtext("a:title", "", NS), "views": views,
                     "days": round(days, 1), "per_day": int(views / days), "short": "/shorts/" in href, "channel": name})
    return name, vids


def main():
    w = load(WATCH, None) or DEFAULT_WATCH
    w.setdefault("channels", {})
    hits, errors = [], []
    for q in w.get("searches", []):
        for fname, sp in FILTERS.items():
            try:
                for x in search(q, sp):
                    x["query"] = q
                    days = age_days(x.get("age"))
                    if days is not None and days > 365:
                        continue  # only what works now
                    if not NICHE.search(x["title"]):
                        continue
                    x["days"] = days
                    x["per_day"] = int(x["views"] / days) if days else None
                    x["short"] = x.get("short") or bool(x.get("length") and x["length"] <= 180)
                    hits.append(x)
            except Exception as e:  # noqa: BLE001
                errors.append(f"search '{q}' ({fname}): {type(e).__name__}: {e}"[:200])
    seen, top = set(), []
    for x in sorted(hits, key=lambda x: -x["views"]):
        if x["id"] in seen: continue
        seen.add(x["id"]); top.append(x)
    # channels that show up with a big short video are worth watching
    for x in top:
        cid = x.get("channel_id")
        if cid and x["views"] >= 100_000 and x.get("days"):
            c = w["channels"].setdefault(cid, {"name": x["channel"], "added": NOW.date().isoformat(), "hits": 0})
            c["hits"] = c.get("hits", 0) + 1
    # keep the 25 channels with the most hits
    w["channels"] = dict(sorted(w["channels"].items(), key=lambda kv: -kv[1].get("hits", 0))[:25])
    recent = []
    for cid, c in list(w["channels"].items())[:12]:  # the 12 strongest: many quick feed reads get 503s
        time.sleep(2)
        try:
            name, vids = feed(cid)
            c["name"] = name or c.get("name", "")
            recent += [v for v in vids if v["days"] <= 30 and NICHE.search(v["title"])]
        except Exception as e:  # noqa: BLE001
            errors.append(f"feed {c.get('name', cid)}: {type(e).__name__}: {e}"[:200])
    recent.sort(key=lambda v: -v["per_day"])
    WATCH.parent.mkdir(exist_ok=True)
    WATCH.write_text(json.dumps(w, indent=1, ensure_ascii=False))
    OUT.write_text(json.dumps({"fetched": NOW.isoformat(timespec="minutes"), "errors": errors,
                               "search_top": top[:40], "rising": recent[:40]}, indent=1, ensure_ascii=False))
    print(f"trends: {len(top)} search hits, {len(w['channels'])} channels watched, {len(recent)} recent videos, {len(errors)} errors")
    for e in errors[:5]:
        print(" -", e)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"trends failed ({type(e).__name__}: {e})"); sys.exit(0)
