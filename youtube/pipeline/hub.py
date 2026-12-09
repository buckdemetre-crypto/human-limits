"""Write youtube/status.json, the pipeline's report for the hub.

The private project-hub repo's hourly sync (scripts/youtube_sync.py) reads this file from the public pipeline
repo and merges it into hub/data.json, so the public repo never needs access to the hub.

  python hub.py ok                         -> after a successful upload; also adds the story to stories.json
  python hub.py released                   -> videos published as a release for human-limits-uploader to post
  python hub.py fail "<step>" "<run url>"  -> sets a red alert (shown under Needs attention in the hub)
"""
import datetime as dt, json, os, pathlib, sys
from zoneinfo import ZoneInfo

YT = pathlib.Path(__file__).resolve().parents[1]
DATE = os.environ["BATCH_DATE"]
BATCH = YT / "batches" / DATE
ET = ZoneInfo("America/New_York")
now = dt.datetime.now(dt.timezone.utc)
ms = lambda d: int(d.timestamp() * 1000)
d = dt.date.fromisoformat(DATE)
nice = f"{d:%b} {d.day}"

sp = YT / "status.json"
st = json.loads(sp.read_text()) if sp.exists() else {}
events = st.get("events", [])

if sys.argv[1] == "fail":
    step, url = sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "")
    again = os.environ.get("ATTEMPT", "1") == "1"
    text = f"{nice} batch failed at {step}." + (" Retrying automatically at 4:47 AM ET." if again else " Both tries failed; open the run to see why.")
    st["alert"] = {"t": ms(now), "text": text, "link": url}
    st["status"] = "Pipeline failed"
    events.append({"t": ms(now), "text": f"⚠ {text} {url}".strip()})
else:
    story = json.loads((BATCH / "story.json").read_text())
    ready = sys.argv[1] == "released"
    state = {"parts": {}} if ready else json.loads((BATCH / "state.json").read_text())
    voice = {}
    try: voice = json.loads((BATCH / "voice_report.json").read_text())
    except Exception: pass
    st["alert"] = None
    locked = state.get("locked_private") or []
    st["status"] = "Batch ready" if ready else "Scheduled" if not locked else "Uploaded, private"
    parts = sorted(state["parts"].items())
    times = [dt.datetime.fromisoformat(v["publish_at"].replace("Z", "+00:00")).astimezone(ET) for _, v in parts]
    st["summary"] = [
        "Human Limits: true survival stories in 3 one-minute Shorts, made and posted every night by GitHub.",
        f"Latest batch ({nice}): {story['story']}.",
        ("Handed to the uploader; posts at 9:30, 10:30 and 11:30 PM ET." if ready else
         f"Posts at {', '.join(f'{t:%-I:%M}' for t in times)} PM ET." if not locked else
         "YouTube kept the uploads private (API audit pending). Make them public in YouTube Studio."),
    ]
    st["latest"] = {
        "status": nice, "desc": f"{story['story']}, 3 parts",
        "link": f"https://www.youtube.com/watch?v={parts[0][1]['video_id']}" if parts else f"https://github.com/buckdemetre-crypto/human-limits/releases/tag/batch-{DATE}",
        "details": [f"Part {p['part']}: {p.get('summary', '')}" for p in story["parts"]] +
                   [f"{v['title']}: https://youtu.be/{v['video_id']} ({t:%-I:%M %p} ET)" for (k, v), t in zip(parts, times)] +
                   [f"Check: {c}" for c in story.get("check", [])[:3]] +
                   ([f"Voice: {voice.get('engine')}"] if voice.get("engine") else []) +
                   [f"Voice note: {x}" for x in voice.get("problems", [])[:3]]}
    stories = YT / "stories.json"; s = json.loads(stories.read_text())
    if not any(c["story"] == story["story"] for c in s["covered"]):
        s["covered"].append({"story": story["story"], "date": DATE})
        stories.write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n")
    st["story_log"] = [f"{dt.date.fromisoformat(c['date']):%b} {dt.date.fromisoformat(c['date']).day}: {c['story']}" for c in reversed(s["covered"])]
    msg = f"New batch: {story['story']}. " + ("Videos made; the uploader posts them at 9:30, 10:30 and 11:30 PM ET." if ready else "Scheduled for 9:30, 10:30 and 11:30 PM ET." if not locked else "Uploaded but locked private by YouTube; publish by hand.")
    if not any(e["text"] == msg for e in events):
        events.append({"t": ms(now), "text": msg})
    tomorrow = dt.datetime(d.year, d.month, d.day, 1, 17, tzinfo=ET) + dt.timedelta(days=1)
    st["next"] = ([{"t": ms(dt.datetime(d.year, d.month, d.day, h, 30, tzinfo=ET)), "text": f"Part {k} posts"} for k, h in ((1, 21), (2, 22), (3, 23))] if ready else [{"t": ms(t), "text": f"Part {k} posts"} for (k, _), t in zip(parts, times)]) + [{"t": ms(tomorrow), "text": "Next nightly batch"}]

st["events"] = events[-30:]
st["run_link"] = os.environ.get("WORKFLOW_URL", "")
st["updatedAt"] = now.isoformat(timespec="seconds").replace("+00:00", "Z")
sp.write_text(json.dumps(st, indent=1, ensure_ascii=False) + "\n")
print("status:", st["status"])
