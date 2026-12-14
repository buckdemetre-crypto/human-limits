"""Check tonight's story (written by the Claude scheduled task into youtube/batches/<date>/story.json)
and copy it into work/ with post_text.txt. Fails with a clear message if the story is missing or malformed."""
import json, os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATE = os.environ["BATCH_DATE"]
WORK = pathlib.Path(os.environ.get("WORK", "work")); WORK.mkdir(parents=True, exist_ok=True)
SETTINGS = ["mountain", "ocean", "jungle", "cave", "space", "arctic", "desert", "mine", "sky", "city"]
SUBJECTS = ["figure", "two_figures", "group", "raft", "boat", "plane", "capsule", "lamp_face", "gauge", "calendar", "map", "rope_hands", "radio", "cross_section"]

src = ROOT / "batches" / DATE / "story.json"
if not src.exists():
    sys.exit(f"No story.json for {DATE}: the Claude scheduled task didn't deliver tonight's story.")
s = json.loads(src.read_text())
assert len(s["parts"]) == 3, "story needs 3 parts"
for p in s["parts"]:
    assert p.get("beats"), f"part {p.get('part')} has no beats"
    p.setdefault("titles", [f"{s['story']} (Part {p['part']})"]); p.setdefault("description", ""); p.setdefault("hashtags", ["survival", "humanlimits", "truestory"])
    for b in p["beats"]:
        b.setdefault("spoken", b["text"])
        sc = b.setdefault("scene", {})
        if sc.get("setting") not in SETTINGS: sc["setting"] = "mountain"
        if sc.get("subject") not in SUBJECTS: sc["subject"] = "figure"
        h = b.get("hud")
        try:
            h["value"] = float(str(h["value"]).replace(",", "")); h["label"] = str(h.get("label", ""))[:14]
        except Exception:
            b.pop("hud", None)
        if b.get("tag"): b["tag"] = str(b["tag"])[:30]
(WORK / "story.json").write_text(json.dumps(s, indent=1, ensure_ascii=False))
# custom art: copy the story's per-beat SVGs (batches/<date>/art/P<part>_B<beat>.svg) into work/art for hf.py
import shutil
art_src = ROOT / "batches" / DATE / "art"
if art_src.is_dir():
    (WORK / "art").mkdir(exist_ok=True)
    for f in sorted(art_src.glob("P*_B*.svg")):
        shutil.copyfile(f, WORK / "art" / f.name)
    print("custom art:", len(list((WORK / "art").glob("*.svg"))), "SVGs")

lines = [f"STORY: {s['story']}", ""]
for p in s["parts"]:
    lines += [f"PART {p['part']}", "Titles:"] + [f"- {t}" for t in p["titles"]] + \
             ["Description:", p["description"], "Hashtags: " + " ".join("#" + h.lstrip("#") for h in p["hashtags"]), ""]
lines += ["CHECK BEFORE POSTING:"] + [f"- {c}" for c in s.get("check", [])] + ["", "SOURCES:"] + [f"- {x}" for x in s.get("sources", [])]
(WORK / "post_text.txt").write_text("\n".join(lines))
print("story:", s["story"])
