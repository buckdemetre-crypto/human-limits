"""Pick a new true survival story and write the 3-part Human Limits script with Gemini (free tier).

Step 1: gemini-2.5-flash with Google Search grounding (free up to 500 searches a day) picks the story and
gathers verified facts with sources. Step 2: a Gemini Flash model writes the 3 parts as JSON from those notes.
Writes work/story.json (also copied to youtube/batches/<date>/story.json so a retry reuses it).
Needs GEMINI_API_KEY (free key from aistudio.google.com, no billing).
"""
import json, os, re, sys, time, pathlib
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATE = os.environ["BATCH_DATE"]
BATCH = ROOT / "batches" / DATE
WORK = pathlib.Path(os.environ.get("WORK", "work"))
WORK.mkdir(parents=True, exist_ok=True)

if (BATCH / "story.json").exists():  # retry of the same night: keep the same story
    (WORK / "story.json").write_text((BATCH / "story.json").read_text())
    print("reusing", BATCH / "story.json")
    sys.exit(0)

covered = [c["story"] for c in json.loads((ROOT / "stories.json").read_text())["covered"]]

SETTINGS = ["mountain", "ocean", "jungle", "cave", "space", "arctic", "desert", "mine", "sky", "city"]
SUBJECTS = ["figure", "two_figures", "group", "raft", "boat", "plane", "capsule", "lamp_face", "gauge", "calendar", "map", "rope_hands", "radio"]

SYSTEM = f"""You write the nightly batch for the YouTube Shorts channel "Human Limits": true survival and extreme-limits stories told in 3 one-minute parts.

STORY CHOICE (this matters most): choose a story people will want to watch to the end. It must have a real turning point in every part, a clear human goal, rising danger and a surprising or emotional ending. Reject stories that are only a list of events, have thin sources, or need graphic injuries to work. Never repeat a story already made.

FACTS: use only the research notes you are given; they were checked against at least 3 sources. Do not invent dialogue, events, feelings or quotes. At most one short real quote (under 15 words), only if a source confirms it.

WRITING:
- Part 1 opens with the most gripping true fact in the first sentence (the hook), no greeting or setup. Parts 1 and 2 end on an open question or cliffhanger. Part 3 pays off every question raised and ends on one strong final line, then a brief "Follow Human Limits."
- Concrete specifics: exact numbers, times, temperatures, distances, names of people and places. Vary sentence length, short punchy lines at tense moments. Conversational but serious storyteller tone, like telling a friend an unbelievable true story; no hype words, no filler.
- Each part about 150 to 165 words (about 60 seconds). Write numbers as words.
- Split each part into beats of 1 to 3 sentences. Put reveal lines ("But...", "So...", "Nobody...", "Then...", the last line before a cliffhanger) in their own beat and mark them reveal=true.
- "text" is the caption text with real spelling. "spoken" is the same words for the voice: write hard names phonetically, and you may add commas or "..." to slow a dramatic line. Never add or drop words in "spoken".
- Reread all three parts once and fix anything dull, repetitive, unclear or unverified before answering.

SCENES: for every beat give one scene the animator can draw: setting (one of {SETTINGS}), time (day, dusk, night), weather (clear, snow, rain, dust, bubbles, stars), subject (one of {SUBJECTS}), shot (wide, medium, close), and optional stamp: a short place or date label (for example "Andes, Oct 1972") only where it helps. Mix wide, medium and close shots; at least 3 close shots per part (lamp_face, gauge, calendar, rope_hands, radio, or a close figure). Use map when a route or location helps.

POST TEXT: for each part, 3 title options (under 90 characters, curiosity without clickbait, Part number in the title), a short description (2 sentences), and about 10 hashtags without the # sign, broad ones first (survival, humanlimits, truestory...).

Answer with ONLY one JSON object, no markdown fences:
{{"story": "short name with year", "summary": "one line", "sources": ["url", ...], "check": ["facts sources disagree on"],
  "parts": [{{"part": 1, "summary": "one line", "titles": ["", "", ""], "description": "", "hashtags": ["", ...],
     "beats": [{{"text": "", "spoken": "", "reveal": false, "scene": {{"setting": "", "time": "", "weather": "", "subject": "", "shot": "", "stamp": ""}}}}]}}, ... 3 parts]}}"""

USER = "Stories already made (never repeat these or close variants):\n- " + "\n- ".join(covered) + \
       f"\n\nToday is {DATE}. Choose tonight's story, research it, and write the batch."

KEY = os.environ["GEMINI_API_KEY"]
WRITERS = ["gemini-3.5-flash", "gemini-2.5-flash"]   # free-tier models; the second is the backup


def gemini(model, prompt, system, search=False, json_out=False):
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": system}]},
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 32000}}
    if search:
        body["tools"] = [{"google_search": {}}]
    if json_out:
        body["generationConfig"]["responseMimeType"] = "application/json"
    for i in range(5):
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                          headers={"x-goog-api-key": KEY}, json=body, timeout=300)
        if r.status_code in (429, 500, 503) and i < 4:
            time.sleep(30 * (i + 1)); continue
        r.raise_for_status()
        c = r.json()["candidates"][0]
        txt = "".join(p.get("text", "") for p in c.get("content", {}).get("parts", []))
        srcs = [ch["web"]["uri"] for ch in c.get("groundingMetadata", {}).get("groundingChunks", []) if "web" in ch]
        return txt, srcs


RESEARCH = """You research true survival and extreme-limits stories for the YouTube Shorts channel Human Limits.
Choose ONE story people will want to watch to the end: a real turning point for each of 3 parts, a clear human goal,
rising danger, and a surprising or emotional ending. Reject stories that are only a list of events, have thin sources,
or need graphic injuries to work. Use Google Search and check at least 3 independent sources (books, museums, major news,
official reports). Return plain notes: the story name with year, then a timeline of verified facts (dates, numbers, names,
places, distances, temperatures), at most one short real quote under 15 words that a source confirms, and a list of any
facts the sources disagree on."""

notes, sources = None, []
for model in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
    try:
        notes, sources = gemini(model, USER + "\n\nResearch tonight's story and return your notes.", RESEARCH, search=True)
        break
    except Exception as e:  # noqa: BLE001
        print("research failed on", model, e)
if not notes:
    raise SystemExit("research step failed")
print(notes[:400])

WRITE_PROMPT = ("Research notes (verified with Google Search):\n" + notes + "\n\nSources found: " + json.dumps(sources[:12]) +
                "\n\nWrite tonight's batch from these notes only. Use only facts in the notes.")


def ask(extra=""):
    last_err = None
    for model in WRITERS:
        try:
            txt, _ = gemini(model, WRITE_PROMPT + extra, SYSTEM, json_out=True)
            return txt
        except Exception as e:  # noqa: BLE001
            last_err = e; print("writer failed on", model, e)
    raise last_err


def parse(txt):
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        raise ValueError("no JSON in answer")
    return json.loads(m.group(0))

def check(s):
    assert len(s["parts"]) == 3, "need 3 parts"
    for p in s["parts"]:
        words = sum(len(b["text"].split()) for b in p["beats"])
        assert 120 <= words <= 200, f"part {p['part']} has {words} words"
        for b in p["beats"]:
            sc = b.setdefault("scene", {})
            if sc.get("setting") not in SETTINGS: sc["setting"] = "mountain"
            if sc.get("subject") not in SUBJECTS: sc["subject"] = "figure"
            b.setdefault("spoken", b["text"])
    low = s["story"].lower()
    for c in covered:
        key = c.split(",")[0].lower()
        assert key not in low, f"repeat of {c}"



err = ""
for attempt in range(3):
    try:
        story = parse(ask(f"\n\nYour last answer failed a check ({err}). Fix it." if err else ""))
        check(story)
        break
    except Exception as e:  # noqa: BLE001
        err = str(e)[:200]; print("attempt", attempt + 1, "failed:", err)
else:
    raise SystemExit("could not write a valid story")
if not story.get("sources"):
    story["sources"] = sources[:8]

story["date"] = DATE
BATCH.mkdir(parents=True, exist_ok=True)
for f in (WORK / "story.json", BATCH / "story.json"):
    f.write_text(json.dumps(story, indent=1, ensure_ascii=False))
print("story:", story["story"])

# post text, same shape the old batches had (also saved with the run's files)
lines = [f"STORY: {story['story']}", ""]
for p in story["parts"]:
    lines += [f"PART {p['part']}", "Titles:"] + [f"- {t}" for t in p["titles"]] + \
             ["Description:", p["description"], "Hashtags: " + " ".join("#" + h.lstrip("#") for h in p["hashtags"]), ""]
lines += ["CHECK BEFORE POSTING:"] + [f"- {c}" for c in story.get("check", [])] + ["", "SOURCES:"] + [f"- {s}" for s in story.get("sources", [])]
(WORK / "post_text.txt").write_text("\n".join(lines))
