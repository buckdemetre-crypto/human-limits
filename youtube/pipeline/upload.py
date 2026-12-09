"""Upload the three parts to YouTube and schedule them for 9:30, 10:30 and 11:30 PM Eastern on the batch date.

Needs YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (scopes youtube.upload + youtube.force-ssl).
Skips parts already uploaded (recorded in youtube/batches/<date>/state.json), so a retry never double-posts.
"""
import datetime as dt, json, os, pathlib, time
from zoneinfo import ZoneInfo
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = pathlib.Path(os.environ.get("WORK", "work"))
DATE = os.environ["BATCH_DATE"]
BATCH = ROOT / "batches" / DATE
STATE = BATCH / "state.json"
ET = ZoneInfo("America/New_York")
SLOTS = {1: (21, 30), 2: (22, 30), 3: (23, 30)}

story = json.loads((WORK / "story.json").read_text())
state = json.loads(STATE.read_text()) if STATE.exists() else {"story": story["story"], "parts": {}}

creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token",
                    client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                    scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"])
yt = build("youtube", "v3", credentials=creds, cache_discovery=False)


def retry(fn, tries=4):
    for i in range(tries):
        try:
            return fn()
        except HttpError as e:
            if e.resp.status in (400, 401, 403) or i == tries - 1:
                raise
            time.sleep(15 * 2 ** i)
        except (ConnectionError, TimeoutError, OSError):
            if i == tries - 1:
                raise
            time.sleep(15 * 2 ** i)


def save():
    BATCH.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))


now = dt.datetime.now(dt.timezone.utc)
for part in story["parts"]:
    n = part["part"]
    if str(n) in state["parts"] and state["parts"][str(n)].get("video_id"):
        print(f"part {n} already uploaded"); continue
    d = dt.date.fromisoformat(DATE)
    when = dt.datetime(d.year, d.month, d.day, *SLOTS[n], tzinfo=ET).astimezone(dt.timezone.utc)
    if when < now + dt.timedelta(minutes=20):  # a late retry: post soon instead of in the past
        when = now + dt.timedelta(minutes=20 + 60 * (n - 1))
    tags = [t.lstrip("#") for t in part.get("hashtags", [])][:15]
    title = part["titles"][0][:100]
    desc = part["description"] + "\n\n" + " ".join("#" + t for t in tags)
    body = {"snippet": {"title": title, "description": desc[:4900], "tags": tags, "categoryId": "27", "defaultLanguage": "en"},
            "status": {"privacyStatus": "private", "publishAt": when.isoformat().replace("+00:00", "Z"),
                       "selfDeclaredMadeForKids": False}}
    media = MediaFileUpload(str(WORK / f"Part{n}.mp4"), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)

    def go():
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        return resp
    vid = retry(go)["id"]
    state["parts"][str(n)] = {"video_id": vid, "title": title, "publish_at": body["status"]["publishAt"]}
    save()
    print(f"part {n} uploaded: https://youtu.be/{vid} -> {body['status']['publishAt']}")
    try:  # captions are a bonus; a failure here doesn't fail the batch
        retry(lambda: yt.captions().insert(part="snippet", body={"snippet": {"videoId": vid, "language": "en", "name": "English", "isDraft": False}},
                                           media_body=MediaFileUpload(str(WORK / f"Part{n}.srt"), mimetype="application/octet-stream")).execute())
        state["parts"][str(n)]["captions"] = True
    except Exception as e:  # noqa: BLE001
        print("captions failed:", e)
        state["parts"][str(n)]["captions"] = False
    save()

# YouTube keeps API uploads from unaudited Google projects locked private. Detect it so the hub can say so.
ids = [p["video_id"] for p in state["parts"].values()]
info = retry(lambda: yt.videos().list(part="status", id=",".join(ids)).execute())
locked = [i["id"] for i in info.get("items", []) if i["status"].get("privacyStatus") == "private" and not i["status"].get("publishAt")]
state["locked_private"] = locked
state["uploaded"] = True
save()
print("done", state)
