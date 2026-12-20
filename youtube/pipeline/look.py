"""The painted look for the HyperFrames renderer (hf.py): painted background plates and rigged characters.

* Plates: youtube/assets/bg/<name>.webp, painted once with Stable Diffusion (Animagine XL 4.0, openrail++)
  on a home PC; prompts and seeds are in bg/<name>.json. pick_plate() chooses one per shot from the beat's
  scene (setting, time, weather, subject), or takes scene["bg"] when the story names one.
* Art over a plate: prepare_art() fades the custom art's own flat backdrop (sky / water rects) so the painting
  shows through, and hides the art's drawn people when the beat has a cast (the rig draws them instead).
* Cast: scene["cast"] = [{"role": "sailor", "action": "talk", "x": .5, "y": .8, "to": [.7, .8], "scale": 1,
  "facing": -1, "expression": "fear", "talk": true}], drawn by youtube/assets/rig.js (see youtube/rig/).
Everything here is optional: no plate or no cast leaves the shot exactly as before.
"""
import hashlib
import json
import pathlib
import re
import xml.etree.ElementTree as ET

import motion as M

ROOT = pathlib.Path(__file__).resolve().parents[1]
BG = ROOT / "assets" / "bg"
RIG = ROOT / "assets" / "rig.js"
ROLES = ("sailor", "officer", "diver", "climber", "miner", "pilot", "rescuer", "explorer", "woman", "teen", "child", "astronaut")
CLOSE = ("lamp_face", "gauge", "calendar", "map", "rope_hands", "radio")

# setting -> time -> plates; subject overrides first
PLATES = {
    "ocean": {"day": ["ocean-open-day"], "dusk": ["ocean-open-dusk"], "night": ["ocean-calm-night", "ocean-storm-night"]},
    "arctic": {"day": ["arctic-ice-day", "arctic-tundra"], "dusk": ["arctic-ice-dusk", "arctic-ship-in-ice"],
               "night": ["arctic-ice-night", "arctic-camp-night"]},
    "mountain": {"day": ["mountain-slope-day"], "dusk": ["mountain-summit-dusk"], "night": ["mountain-storm-night"]},
    "sky": {"day": ["sky-clouds-day", "sky-jungle-canopy"], "dusk": ["sky-sunset"], "night": ["sky-storm-night"]},
    "mine": {"day": ["mine-tunnel"], "dusk": ["mine-rescue-site"], "night": ["mine-tunnel", "mine-flooded"]},
    "cave": {"day": ["cave-flooded"], "dusk": ["cave-flooded"], "night": ["cave-flooded"]},
    "city": {"day": ["city-newsroom", "city-harbor-day", "city-hospital"], "dusk": ["city-harbor-day", "city-street-night"],
             "night": ["city-street-night", "city-control-room"]},
    "desert": {"day": ["desert-dunes-dusk"], "dusk": ["desert-dunes-dusk"], "night": ["desert-dunes-dusk"]},
    "jungle": {"day": ["jungle-floor"], "dusk": ["jungle-floor"], "night": ["jungle-floor"]},
}
SUBJECT = {  # (setting, subject[, time]) -> plates that fit better than the setting default
    # people at sea: inside the boat or sub at night, on deck by day
    ("ocean", "figure", "night"): ["ocean-sub-interior"], ("ocean", "two_figures", "night"): ["ocean-sub-interior"],
    ("ocean", "group", "night"): ["ocean-sub-interior"], ("ocean", "figure", "day"): ["ocean-open-day"],
    ("ocean", "two_figures", "day"): ["ocean-open-day"], ("ocean", "group", "day"): ["ocean-open-day"],
    ("ocean", "group", "dusk"): ["ocean-open-dusk"], ("ocean", "figure", "dusk"): ["ocean-open-dusk"],
    ("ocean", "cross_section"): ["ocean-deep"], ("ocean", "capsule"): ["ocean-deep"],
    ("ocean", "lamp_face"): ["ocean-sub-interior"], ("ocean", "gauge"): ["ocean-sub-interior"],
    ("ocean", "radio"): ["ocean-sub-interior", "ocean-ship-deck-night"],
    ("mountain", "cross_section"): ["mountain-crevasse"], ("mountain", "rope_hands"): ["mountain-crevasse", "mountain-storm-night"],
    ("mine", "group"): ["mine-rescue-site"], ("mine", "map"): ["mine-rescue-site"], ("mine", "cross_section"): ["mine-flooded", "mine-tunnel"],
    ("city", "radio"): ["city-control-room"], ("city", "gauge"): ["city-control-room"], ("city", "map"): ["city-control-room", "city-newsroom"],
    ("city", "calendar"): ["city-newsroom"], ("sky", "capsule"): ["sky-clouds-day", "sky-storm-night"],
    ("arctic", "group"): ["arctic-camp-night", "arctic-ship-in-ice"],
}
WEATHER = {"storm": ["ocean-storm-night", "sky-storm-night", "mountain-storm-night"], "snow": ["arctic-camp-night", "mountain-storm-night"]}


def available():
    return {p.stem for p in BG.glob("*.webp")}


def _pick(seed, options):
    return options[int(hashlib.md5(str(seed).encode()).hexdigest()[:8], 16) % len(options)]


def pick_plate(scene, seed):
    """plate name for a shot, or None (then the shot looks exactly as before)."""
    have = available()
    if not have:
        return None
    if scene.get("bg") in have:
        return scene["bg"]
    st, tod, subj = scene.get("setting", ""), scene.get("time", "night"), scene.get("subject", "")
    if st in ("cave", "mine") and tod == "day":
        tod = "night"
    tries = []
    if scene.get("weather") in WEATHER:
        tries.append([p for p in WEATHER[scene["weather"]] if p.startswith(st)])
    tries.append(SUBJECT.get((st, subj, tod), []))
    tries.append(SUBJECT.get((st, subj), []))
    tries.append((PLATES.get(st) or {}).get(tod, []))
    tries.append([p for t in (PLATES.get(st) or {}).values() for p in t])
    global _LAST
    for opts in tries:
        opts = [p for p in opts if p in have]
        if opts:
            # keep the same painting while the story stays in the same place, so the background doesn't jump around
            _LAST = _LAST if _LAST in opts else _pick(seed, opts)
            return _LAST
    return None


_LAST = None
# busy painted places: softened so the story art and the people in front stay the clear subject
BUSY = {"ocean-sub-interior", "city-control-room", "city-newsroom", "city-hospital", "mine-tunnel", "mine-flooded",
        "ocean-ship-deck-day", "ocean-ship-deck-night", "city-harbor-day", "city-street-night", "jungle-floor"}


def plate_css(scene, plate=None):
    """the painting sits back as scenery: darker and calmer, more so for close-ups (lens depth of field)."""
    if scene.get("subject") in CLOSE:
        return "filter:blur(9px) brightness(.5) saturate(.8)"
    if plate in BUSY:
        return "filter:blur(3px) brightness(.58) saturate(.75)"
    return "filter:blur(1px) brightness(.72) saturate(.8)"


def cast_of(scene):
    """the beat's cast, cleaned: unknown roles become sailors, numbers are clamped onto the frame."""
    out = []
    for m in (scene.get("cast") or [])[:6]:
        if not isinstance(m, dict):
            continue
        c = {"role": m.get("role") if m.get("role") in ROLES else "sailor"}
        for k in ("action", "expression"):
            if isinstance(m.get(k), str): c[k] = m[k]
        for k, lo, hi in (("x", -.2, 1.2), ("y", .2, .66), ("scale", .3, 1.6)):
            if isinstance(m.get(k), (int, float)): c[k] = max(lo, min(hi, float(m[k])))
        if isinstance(m.get("to"), list) and len(m["to"]) == 2 and all(isinstance(v, (int, float)) for v in m["to"]):
            c["to"] = [max(-.2, min(1.2, float(m["to"][0]))), max(.2, min(.66, float(m["to"][1])))]
        if m.get("facing") in (1, -1): c["facing"] = m["facing"]
        if m.get("talk"): c["talk"] = True
        out.append(c)
    return out


def prepare_art(svg_text, fade=None, hide_people=False):
    """custom art adjusted for a plate: its leading flat backdrop is faded to `fade` opacity (None keeps it),
    and with hide_people its drawn people (motion.py's figure test) are hidden. Returns the new SVG text,
    or the original text if it can't be parsed."""
    if fade is None and not hide_people:
        return svg_text
    try:
        ET.register_namespace("", M.SVG_NS)
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return svg_text
    draw = [e for e in root if M._tag(e) not in M.NONDRAW]
    if fade is not None:
        i = 0
        while i < len(draw) and M._is_backdrop(draw[i]) and not M._is_particle(draw[i]):
            e = draw[i]
            e.set("opacity", f"{float(e.get('opacity', 1)) * fade:.3f}")
            i += 1
    if hide_people:
        for e in root.iter():
            if M._is_figure(e):
                e.set("display", "none")
    return ET.tostring(root, encoding="unicode")


def light_of(scene):
    tod = scene.get("time", "night")
    if scene.get("setting") in ("cave", "mine", ) or scene.get("subject") == "cross_section":
        return "night"
    return tod if tod in ("day", "dusk", "night") else "night"


def cast_js(sid, start, dur, members, scene):
    return f'CAST.push([{start:.3f},{dur:.3f},"{sid}-cast",{json.dumps(members)},"{light_of(scene)}"]);'


SNIPPET = """
// rigged characters (assets/rig.js): each shot's cast is redrawn from timeline time
const CAST = [];
function drawCast(t) {
  if (!window.HLRig) return;
  for (const c of CAST) {
    const el = document.getElementById(c[2]); if (!el) continue;
    const on = t >= c[0] - .05 && t <= c[0] + c[1] + .05;
    if (on) { try { HLRig.draw(el, c[3], t - c[0], {dur: c[1], uid: c[2], time: c[4]}); } catch (e) { el.innerHTML = ""; } el.dataset.on = "1"; }
    else if (el.dataset.on) { el.innerHTML = ""; delete el.dataset.on; }
  }
}
"""
