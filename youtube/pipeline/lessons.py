"""Build youtube/lessons.md: what past nights made, how their videos did, and what to change tonight.

The nightly Claude story task reads lessons.md before it picks and writes the next story.
Inputs, all free:
  - youtube/batches/*/review.json   (written by review.py after each render)
  - youtube/batches/*/story.json    (titles, hooks, and the "lessons_applied" each night tried)
  - the channel's public YouTube RSS feed (views and likes of the latest 15 videos, no key needed),
    saved over time in youtube/lessons/views.json so older videos keep their last count.
Retention and watch time need the YouTube Analytics API with the channel's sign-in, which lives in the
private uploader repo, so they are not here.

  python lessons.py            # fetch views (skipped quietly if YouTube can't be reached) and rewrite lessons.md
  python lessons.py --offline  # don't fetch
"""
import datetime as dt, difflib, json, os, pathlib, re, sys, time, urllib.error, urllib.request
import xml.etree.ElementTree as ET

YT = pathlib.Path(__file__).resolve().parents[1]
HANDLE = os.environ.get("YT_HANDLE", "@HumanLimits-h4s")
VIEWS = YT / "lessons" / "views.json"
OUT = YT / "lessons.md"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}
NOW = dt.datetime.now(dt.timezone.utc)
UA = {"User-Agent": "Mozilla/5.0 (compatible; human-limits-lessons)", "Accept-Language": "en-US,en"}


def get(url, tries=3):
    """YouTube sometimes answers 503/429 to many quick feed reads from one machine: wait and try again"""
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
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


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def batches():
    out = []
    for d in sorted((YT / "batches").glob("*/story.json")):
        s = load(d, None)
        if s:
            out.append((d.parent.name, s, load(d.parent / "review.json", None)))
    return out


def fetch_views(db, stories):
    cid = os.environ.get("YT_CHANNEL_ID") or db.get("channel_id")
    if not cid:
        page = get(f"https://www.youtube.com/{HANDLE}")
        m = (re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', page)
             or re.search(r'"externalId":"(UC[\w-]{22})"', page) or re.search(r'"channelId":"(UC[\w-]{22})"', page))
        if not m:
            raise RuntimeError("could not find the channel id on the channel page")
        cid = db["channel_id"] = m.group(1)
    titles = {}  # uploaded title -> (date, part)
    for date, s, _ in stories:
        for p in s.get("parts", []):
            if p.get("titles"):
                titles[norm(p["titles"][0][:100])] = (date, p.get("part"))
    vids = db.setdefault("videos", {})

    def record(vid, title, views, published=None, likes=None):
        v = vids.setdefault(vid, {})
        v["title"] = title or v.get("title", "")
        if published: v["published"] = published
        if views is not None:
            v["views"] = views
            v.setdefault("history", []).append([NOW.isoformat(timespec="minutes"), views])
            v["history"] = v["history"][-60:]
        if likes is not None: v["likes"] = likes
        key = norm(v["title"])
        hit = titles.get(key)
        if not hit:  # the title was edited by hand: take the closest one, if it's close
            best = difflib.get_close_matches(key, list(titles), n=1, cutoff=0.75)
            hit = titles.get(best[0]) if best else None
        if hit:
            v["date"], v["part"] = hit
            if not v.get("published"):  # posts go up at 9:30, 10:30, 11:30 PM ET the day after the batch date
                d = dt.datetime.fromisoformat(hit[0]).replace(tzinfo=dt.timezone.utc) + dt.timedelta(days=1, hours=1 + (hit[1] or 1) + 0.5)
                v["published"] = d.isoformat()

    n, how = 0, "feed"
    try:
        root = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"))
        for e in root.findall("a:entry", NS):
            st = e.find("m:group/m:community/m:statistics", NS)
            star = e.find("m:group/m:community/m:starRating", NS)
            record(e.findtext("yt:videoId", "", NS), e.findtext("a:title", "", NS),
                   int(st.get("views", 0)) if st is not None else None, e.findtext("a:published", "", NS),
                   int(star.get("count", 0)) if star is not None else None)
            n += 1
    except Exception as e:  # noqa: BLE001  the feed is down: read the channel's Shorts tab instead
        print(f"feed failed ({type(e).__name__}: {e}); reading the Shorts tab")
        sys.path.insert(0, str(pathlib.Path(__file__).parent))
        import trends
        page = get(f"https://www.youtube.com/channel/{cid}/shorts")
        m = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S)
        if not m:
            raise RuntimeError("feed down and no data on the Shorts tab")
        for o in trends.walk(json.loads(m.group(1))):
            if "shortsLockupViewModel" in o:
                x = trends.lockup(o["shortsLockupViewModel"])
                if x["id"]:
                    record(x["id"], x["title"], x["views"] if x["views"] or "views" in json.dumps(o) else None)
                    n += 1
        how = "shorts tab"
    if not n:
        raise RuntimeError("no videos found")
    db["fetched"] = NOW.isoformat(timespec="minutes") + f" ({how})"
    return n


def age_days(v):
    """how old the video was when its view count was last read"""
    try:
        seen = dt.datetime.fromisoformat(v["history"][-1][0]) if v.get("history") else NOW
        return (seen - dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00"))).total_seconds() / 86400
    except Exception:  # noqa: BLE001
        return None


def views_1day(v):
    """views at the first fetch 20 to 40 hours after publishing: a fair way to compare nights"""
    try:
        pub = dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        return None
    for ts, n in v.get("history", []):
        h = (dt.datetime.fromisoformat(ts) - pub).total_seconds() / 3600
        if 20 <= h <= 40:
            return n
    return None


def views_by_part(db):
    out = {}
    for vid, v in db.get("videos", {}).items():
        if v.get("date") and "views" in v:
            out[(v["date"], v["part"])] = dict(v, id=vid, age=age_days(v), day1=views_1day(v))
    return out


def fmt_age(a):
    if a is None: return "?"
    return f"{a * 24:.0f}h" if a < 2 else f"{a:.0f}d"


def build(db, stories):
    vp = views_by_part(db)
    L = ["# Lessons from past nights",
         "",
         "Written by youtube/pipeline/lessons.py. Do not edit by hand; it is rebuilt every night. "
         "The nightly story task reads this before writing, and keeps its own notes in youtube/lessons_notes.md.",
         f"Updated {NOW:%Y-%m-%d %H:%M} UTC. Views last fetched: {db.get('fetched', 'never')}.",
         ""]

    # 1. last night's production review
    last = next(((d, s, r) for d, s, r in reversed(stories) if r), None)
    L += ["## Last night's production check", ""]
    if last:
        d, s, r = last
        L.append(f"{d}: {s.get('story', '')}")
        L += [f"- {x}" for x in (r.get("issues") or r.get("good") or ["No notes."])]
        if r.get("lessons_applied"):
            L.append("- That night tried: " + "; ".join(r["lessons_applied"]))
    else:
        L.append("No review yet. The first one is written after the next render.")
    L.append("")

    # 2. scoreboard
    L += ["## How each night did on YouTube", "",
          "Views are public counts from the channel feed. The age in brackets is how old the video was when its count was read. "
          "Compare videos of a similar age.", "",
          "| Night | Story | Part 1 | Part 2 | Part 3 | Tried that night |", "|---|---|---|---|---|---|"]
    for d, s, r in reversed(stories[-10:]):
        cells = []
        for n in (1, 2, 3):
            v = vp.get((d, n))
            cells.append(f"{v['views']:,} ({fmt_age(v['age'])})" if v else "–")
        tried = "; ".join(s.get("lessons_applied", []))[:140] or "–"
        L.append(f"| {d} | {s.get('story', '')[:60]} | " + " | ".join(cells) + f" | {tried} |")
    L.append("")

    # 3. what worked: compare mature videos only
    mature = [v for v in vp.values() if v["age"] is not None and v["age"] >= 1.5]
    info = {(d, p.get("part")): (p, s) for d, s, _ in stories for p in s.get("parts", [])}
    L += ["## What worked and what didn't", ""]
    if len(mature) >= 4:
        mature.sort(key=lambda v: v["views"], reverse=True)
        def line(v):
            p, s = info.get((v["date"], v["part"]), ({}, {}))
            hook = (p.get("beats") or [{}])[0].get("text", "")
            return f"- {v['views']:,} views, {v['date']} part {v['part']}: title \"{v['title']}\". Opens: \"{hook}\""
        k = min(3, len(mature) // 2)
        L += ["Most watched (at least 1.5 days old):"] + [line(v) for v in mature[:k]]
        L += ["", "Least watched:"] + [line(v) for v in mature[-k:]]
        drops = []
        for d, s, _ in stories:
            a, c = vp.get((d, 1)), vp.get((d, 3))
            if a and c and a["views"] > 0 and a["age"] and a["age"] >= 1.5:
                drops.append(c["views"] / a["views"])
        if drops:
            L += ["", f"Part 3 gets on average {100 * sum(drops) / len(drops):.0f}% of part 1's views "
                  f"({len(drops)} nights). Higher means the cliffhangers keep people coming back."]
        L += ["", "Under about 200 views the differences are mostly noise. Trust patterns that hold over 3 or more nights."]
    else:
        L.append("Not enough videos with views yet (need at least 4 that are 1.5 days old). "
                 "Until then, use the production checks above and the channel's best stories so far: "
                 "Bushman's Hole and Lincoln Hall.")
    L.append("")

    # 3b. experiments: one small change per night, scored on views at about one day
    exps = [(d, s) for d, s, _ in stories if s.get("experiment")]
    L += ["## Experiments (one small change per night)", ""]
    if exps:
        L += ["Score: part 1 views about one day after posting, against the average of the 3 nights before it. "
              "Keep a change that wins twice, drop one that loses twice.", "",
              "| Night | Change tested | Part 1 at ~1 day | Before (avg) | Result |", "|---|---|---|---|---|"]
        for d, s in exps[-10:]:
            e = s["experiment"]
            change = e.get("change", "") if isinstance(e, dict) else str(e)
            v = vp.get((d, 1)); now = v and v.get("day1")
            prev = [vp[(pd, 1)]["day1"] for pd, _, _ in stories if pd < d and vp.get((pd, 1)) and vp[(pd, 1)].get("day1") is not None][-3:]
            base = sum(prev) / len(prev) if prev else None
            if now is None or base is None:
                res = "waiting"
            else:
                res = "better" if now > base * 1.2 else "worse" if now < base * 0.8 else "about the same"
            L.append(f"| {d} | {change[:120]} | {now if now is not None else '–'} | {round(base) if base else '–'} | {res} |")
    else:
        L.append("No experiments logged yet. Each night sets \"experiment\" in story.json.")
    L.append("")

    # 3c. what's going viral elsewhere in the niche
    tr = load(YT / "lessons" / "trends.json", {})
    L += ["## Going viral in this niche right now", ""]
    if tr.get("rising") or tr.get("search_top"):
        L.append(f"From public YouTube search and channel feeds, fetched {tr.get('fetched', '?')}. "
                 "Borrow the format, the hook and title pattern, the pacing and the topic. "
                 "Never copy their script, footage, art or audio.")
        rising = [v for v in tr.get("rising", []) if v.get("short")][:8]
        if rising:
            L += ["", "Fastest growing Shorts from channels in this niche (last 30 days):"]
            L += [f"- {v['per_day']:,} views a day ({v['views']:,} in {v['days']}d), {v['channel']}: \"{v['title']}\"" for v in rising]
        def item(v):
            return (f"- {v['views']:,} views" + (f" in {v['age'].replace(' ago', '')}" if v.get("age") else "")
                    + (", Short" if v.get("short") else ", long video") + (f", {v['channel']}" if v.get("channel") else "")
                    + f": \"{v['title']}\"")
        st = tr.get("search_top", [])
        shorts = [v for v in st if v.get("short")][:8]
        longs = [v for v in st if not v.get("short")][:5]
        if shorts:
            L += ["", "Biggest Shorts for niche searches (last 12 months):"] + [item(v) for v in shorts]
        if longs:
            L += ["", "Biggest long videos (good for story ideas and title patterns):"] + [item(v) for v in longs]
        if tr.get("errors"):
            L += ["", f"({len(tr['errors'])} searches or feeds failed last time.)"]
    else:
        L.append("Nothing fetched yet." + (" Errors: " + "; ".join(tr.get("errors", [])[:2]) if tr.get("errors") else ""))
    L.append("")

    # 4. recurring production problems in the last 5 reviews
    recent = [r for _, _, r in stories[-5:] if r]
    if recent:
        kinds = {
            "Part 1 hook too long": lambda x: "opens with a" in x,
            "Words outside 120 to 190": lambda x: "words (aim" in x,
            "Cliffhanger not its own reveal beat": lambda x: "reveal beat" in x,
            "Too few data panel beats": lambda x: "data panel" in x,
            "Art missing or broken": lambda x: "no custom art" in x or "does not parse" in x or "could not use" in x,
            "Art without animation marks": lambda x: "no animation marks" in x,
            "Art with no gentle loop": lambda x: "no gentle loop" in x,
            "Rushed voice": lambda x: "rushed" in x,
            "Voice words off on lines without numbers": lambda x: "without numbers came out" in x,
            "Old slideshow renderer used": lambda x: "old slideshow" in x,
        }
        counts = {k: sum(any(f(x) for x in r.get("issues", [])) for r in recent) for k, f in kinds.items()}
        hits = [f"- {k}: {c} of the last {len(recent)} nights" for k, c in counts.items() if c]
        L += ["## Problems that keep coming back", ""] + (hits or ["- None in the last nights."]) + [""]
        L += ["Note: the voice checker often marks lines with spelled-out numbers as \"words off\" when they sound fine. "
              "Those are left out of the counts above.", ""]

    L += ["## How to use this tonight", "",
          "1. Pick 1 to 3 concrete changes based on the sections above (a hook or title pattern that is working here or "
          "going viral elsewhere, or a production problem to avoid). Never break the standing rules in the task.",
          "2. Put them in story.json as \"lessons_applied\": [\"...\"].",
          "3. Pick ONE of them as tonight's experiment: \"experiment\": {\"change\": \"...\", \"why\": \"...\"}. "
          "Keep everything else like the best recent nights, so the score above means something.",
          "4. Add a short dated entry to youtube/lessons_notes.md: what you changed and what to watch for.", ""]
    return "\n".join(L)


def main():
    db = load(VIEWS, {})
    stories = batches()
    if "--offline" not in sys.argv:
        try:
            print("youtube feed:", fetch_views(db, stories), "videos")
        except Exception as e:  # noqa: BLE001
            print(f"views not fetched ({type(e).__name__}: {e}); keeping the last counts")
    VIEWS.parent.mkdir(exist_ok=True)
    VIEWS.write_text(json.dumps(db, indent=1, ensure_ascii=False))
    OUT.write_text(build(db, stories))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
