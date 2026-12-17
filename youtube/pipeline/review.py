"""Review one night's batch so the next night can learn from it.

Runs in the GitHub Action right after the render (even if the render failed) and writes
youtube/batches/<date>/review.json: what was made and what went wrong, from free signals only
(the story itself, the voice report, the render log, the art files). lessons.py then turns every
night's review plus YouTube view counts into youtube/lessons.md, which the nightly story task reads.

  BATCH_DATE=2026-12-17 WORK=work python review.py
"""
import datetime as dt, json, os, pathlib, re, sys

YT = pathlib.Path(__file__).resolve().parents[1]
DATE = os.environ.get("BATCH_DATE") or (sys.argv[1] if len(sys.argv) > 1 else "")
BATCH = YT / "batches" / DATE
WORK = pathlib.Path(os.environ.get("WORK", "work"))
NUMWORDS = re.compile(r"\b(hundred|thousand|million|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|"
                      r"nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b", re.I)


def words(t):
    return len(re.findall(r"[A-Za-z0-9'’-]+", t or ""))


def first_sentence(t):
    m = re.match(r"(.+?[.!?])(\s|$)", (t or "").strip())
    return m.group(1) if m else (t or "").strip()


def load(p, default=None):
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return default


def review():
    story = load(BATCH / "story.json")
    if not story:
        return {"date": DATE, "issues": ["No readable story.json, so nothing was made."]}
    issues, good = [], []
    parts = []
    voice = load(BATCH / "voice_report.json", {}) or {}
    vprobs = voice.get("problems", [])
    log = ""
    for f in (WORK / "render.log", BATCH / "render.log"):
        if f.exists():
            log = f.read_text(errors="replace"); break

    for p in story.get("parts", []):
        n, beats = p.get("part"), p.get("beats", [])
        text = " ".join(b.get("text", "") for b in beats)
        info = {"part": n, "title": (p.get("titles") or [""])[0][:100], "words": words(text),
                "beats": len(beats), "hook": first_sentence(beats[0]["text"]) if beats else "",
                "last_line": beats[-1]["text"] if beats else ""}
        info["hook_words"] = words(info["hook"])
        info["hud_beats"] = sum(1 for b in beats if b.get("hud"))
        info["tags"] = sum(1 for b in beats if b.get("tag"))
        if not 120 <= info["words"] <= 190:
            issues.append(f"Part {n} has {info['words']} words (aim for 145 to 160).")
        if n == 1 and info["hook_words"] > 12:
            issues.append(f"Part 1 opens with a {info['hook_words']}-word sentence (aim for under 12): \"{info['hook']}\"")
        if n in (1, 2) and beats and not beats[-1].get("reveal"):
            issues.append(f"Part {n} does not end on a reveal beat (the cliffhanger should be its own beat).")
        if info["hud_beats"] < 4:
            issues.append(f"Part {n} has the data panel on only {info['hud_beats']} beats (aim for at least 4).")
        subs = [b.get("scene", {}).get("subject") for b in beats]
        rep = sum(1 for a, b in zip(subs, subs[1:]) if a and a == b)
        if rep:
            issues.append(f"Part {n} repeats the same fallback subject in a row {rep} time(s).")

        # art: present, valid, small, and marked so it moves like video
        art = {"missing": [], "unmarked": [], "broken": [], "too_big": [], "no_loop": []}
        for i in range(1, len(beats) + 1):
            f = BATCH / "art" / f"P{n}_B{i}.svg"
            if not f.exists():
                art["missing"].append(i); continue
            t = f.read_text(errors="replace")
            try:
                import xml.dom.minidom
                xml.dom.minidom.parseString(t.encode())
            except Exception:  # noqa: BLE001
                art["broken"].append(i); continue
            if f.stat().st_size > 150_000: art["too_big"].append(i)
            if not any(k in t for k in ("data-from=", "data-to=", "data-move=")): art["unmarked"].append(i)
            elif "data-loop=" not in t: art["no_loop"].append(i)
        info["art"] = {k: v for k, v in art.items() if v}
        for k, msg in (("missing", "has no custom art (kit art was used)"), ("broken", "has art that does not parse"),
                       ("unmarked", "has art with no animation marks (motion was guessed)"),
                       ("too_big", "has art over 150 KB"), ("no_loop", "has art with no gentle loop, so it may freeze")):
            if art[k]:
                issues.append(f"Part {n} beats {', '.join(map(str, art[k]))} {msg}.")

        # voice: count problem takes; 'words off' on lines with spelled-out numbers is often a checker false alarm
        mine = [x for x in vprobs if x.startswith(f"Part {n},")]
        rushed = sum("rushed" in x for x in mine)
        off = [x for x in mine if "words off" in x]
        off_num = sum(bool(NUMWORDS.search(x)) for x in off)
        info["voice"] = {"problems": len(mine), "rushed": rushed, "words_off": len(off), "words_off_with_numbers": off_num}
        if rushed:
            issues.append(f"Part {n}: {rushed} beat(s) sounded rushed. Add commas or \"...\" in \"spoken\", or split long beats.")
        if len(off) - off_num >= 2:
            issues.append(f"Part {n}: {len(off) - off_num} beat(s) without numbers came out with words off. "
                          "Spell hard names more phonetically in \"spoken\" (the checker can be wrong, so only if it keeps happening).")
        m = re.search(rf"Part{n}\.mp4 ([\d.]+)s", log)
        if m:
            info["seconds"] = float(m.group(1))
            if info["seconds"] > 62:
                issues.append(f"Part {n} ran {info['seconds']:.0f} seconds (aim for 55 to 60).")
        parts.append(info)

    render = {"log_found": bool(log)}
    if log:
        render["fell_back_to_old_renderer"] = "HyperFrames render failed" in log
        render["unusable_art"] = re.findall(r"custom art (\S+) unusable", log)
        render["still_scenes"] = len(re.findall(r"scene stays still", log))
        if render["fell_back_to_old_renderer"]:
            issues.append("HyperFrames failed, so the old slideshow renderer was used. Check the run log.")
        if render["unusable_art"]:
            issues.append("The renderer could not use: " + ", ".join(render["unusable_art"]) + ".")
        if render["still_scenes"]:
            issues.append(f"{render['still_scenes']} shot(s) could not animate their people and stayed still.")
        for e in re.findall(r"^.*(?:Error|Traceback).*$", log, re.M)[:3]:
            issues.append("Render log: " + e.strip()[:160])
    if not issues:
        good.append("No production problems found.")
    return {"date": DATE, "story": story.get("story", ""), "made": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "voice_engine": voice.get("engine", ""), "lessons_applied": story.get("lessons_applied", []),
            "parts": parts, "render": render, "issues": issues, "good": good}


if __name__ == "__main__":
    if not DATE:
        sys.exit("set BATCH_DATE")
    r = review()
    if BATCH.is_dir():
        (BATCH / "review.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
    print(f"review {DATE}: {len(r['issues'])} issue(s)")
    for x in r["issues"]:
        print(" -", x)
