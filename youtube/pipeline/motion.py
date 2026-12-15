"""Motion for the HyperFrames renderer, so the Shorts move like video instead of a slideshow.

* split_art: cuts one custom-art SVG into depth layers (backdrop, floating particles, scene, front overlay)
  using only its draw order, so the camera can move the layers at different speeds (parallax) and the
  particles can drift on their own. Art that can't be split safely is used whole.
* camera(): a different camera move per shot (push in, pull out, pan, tilt, dutch push); the second shot
  inside a beat is a hard cut to a tighter punch-in, like an editor cutting to a close-up.
* transition(): varied joins between beats (crossfade, zoom-through, whip pan, hard cut on reveals).
* The page also gets a handheld camera drift with a shake on reveals, drifting haze and a slow light sweep
  (see hf.py TEMPLATE). Everything is a pure function of timeline time, so renders are repeatable.
Free and local: plain Python stdlib + the GSAP timeline HyperFrames already uses.
"""
import hashlib, re
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
NONDRAW = {"defs", "style", "title", "desc", "metadata", "linearGradient", "radialGradient", "filter", "clipPath",
           "mask", "pattern", "symbol", "marker"}
VW, VH = 1080, 1920


def _tag(e):
    return e.tag.split("}")[-1]


def _num(e, k, d=0.0):
    try:
        return float(re.sub(r"[a-z%]+$", "", str(e.get(k, d))))
    except ValueError:
        return d


def _opacity(e):
    try:
        return float(e.get("opacity", 1))
    except ValueError:
        return 1.0


def _is_particle(e):
    """a small dot with no outline (dust, bubbles, stars)"""
    return _tag(e) == "circle" and _num(e, "r", 99) <= 8 and not e.get("stroke") and not e.get("transform")


def _is_backdrop(e):
    """sky / water / glow / light-ray pieces that sit behind everything"""
    t = _tag(e)
    if e.get("transform") and t != "g":
        return False
    if t == "rect":
        return _num(e, "width") >= VW * .9 and _num(e, "height") >= VH * .3
    if t == "ellipse":
        return min(_num(e, "rx"), _num(e, "ry")) >= 200 or _opacity(e) <= .45
    if t == "circle":
        return _num(e, "r") >= 200 or _is_particle(e)
    if t == "path":
        return _opacity(e) <= .3 and not e.findall(".//*")
    if t == "g":
        kids = [k for k in e if _tag(k) not in NONDRAW]
        return bool(kids) and all(_is_backdrop(k) for k in kids)
    return False


def _is_overlay(e):
    """a darkening gradient laid over the whole width (for caption contrast); it should not move"""
    return (_tag(e) == "rect" and not e.get("transform") and _num(e, "width") >= VW * .9 and _num(e, "height") >= VH * .25
            and str(e.get("fill", "")).startswith("url("))


def split_art(src):
    """Return {"back","dots","scene","front"} -> SVG text (missing keys = empty layer), or None to use the art whole."""
    try:
        root = ET.parse(str(src)).getroot()
    except ET.ParseError:
        return None
    vb = (root.get("viewBox") or "").replace(",", " ").split()
    if vb and [float(v) for v in vb] != [0, 0, VW, VH]:
        return None
    keep = [e for e in root if _tag(e) in NONDRAW]
    draw = [e for e in root if _tag(e) not in NONDRAW]
    i = 0
    while i < len(draw) and _is_backdrop(draw[i]):
        i += 1
    j = len(draw)
    while j > i and _is_overlay(draw[j - 1]):
        j -= 1
    lead, scene, front = draw[:i], draw[i:j], draw[j:]
    back = [e for e in lead if not _is_particle(e)]
    dots = [e for e in lead if _is_particle(e)]
    if not back or not scene:
        return None  # nothing to separate: keep the picture whole

    def svg(elems):
        r = ET.Element(root.tag, {k: v for k, v in root.attrib.items()})
        r.set("viewBox", f"0 0 {VW} {VH}"); r.set("width", str(VW)); r.set("height", str(VH))
        for e in keep + elems:
            r.append(e)
        return ET.tostring(r, encoding="unicode")

    out = {"back": svg(back), "scene": svg(scene)}
    if dots: out["dots"] = svg(dots)
    if front: out["front"] = svg(front)
    return out


FIG_REF = re.compile(r"url\(#[^)]*(skin|face|flesh)", re.I)
FIG_NAME = re.compile(r"person|figure|people|man\b|men\b|woman|diver|pilot|climber|miner|crew|sailor|hand", re.I)


def _is_figure(e):
    """a person drawn as one group: it uses a skin gradient, or is tagged data-move="person" / an id like "diver"."""
    if _tag(e) != "g":
        return False
    if e.get("data-move") or FIG_NAME.search(e.get("id", "")):
        return True
    return bool(FIG_REF.search(ET.tostring(e, encoding="unicode")))


def inline_scene(svg_text, sid):
    """Make one SVG safe to inline in the page (ids prefixed per shot) and tag what in it can act out the
    line, like the first Human Limits videos (the diver sinks, the climber climbs, the beam sweeps):
    people, the main subject, glows, light beams, drawn routes and labels. Each is wrapped in a new <g>
    so its own transform (its place in the picture) stays and only the wrapper moves.
    Returns (svg markup, {kind: [element ids]})."""
    pre = f"{sid}-"
    t = re.sub(r'\bid="([^"]+)"', lambda m: f'id="{pre}{m.group(1)}"', svg_text)
    t = re.sub(r"url\(#([^)]+)\)", lambda m: f"url(#{pre}{m.group(1)})", t)
    t = re.sub(r'((?:xlink:)?href)="#([^"]+)"', lambda m: f'{m.group(1)}="#{pre}{m.group(2)}"', t)
    root = ET.fromstring(t)
    drawn = [e for e in root if _tag(e) not in NONDRAW]
    total = sum(len(ET.tostring(e)) for e in drawn) or 1
    # main subject: the biggest group that is not a person and not the whole picture
    groups = [e for e in drawn if _tag(e) == "g" and not _is_figure(e) and not _has_full_rect(e)]
    subj = max(groups, key=lambda e: len(ET.tostring(e)), default=None)
    if subj is not None and not (.04 < len(ET.tostring(subj)) / total < .6):
        subj = None
    found = {"fig": [], "subj": [], "glow": [], "beam": [], "draw": [], "label": []}
    if any(k in t for k in ("data-from=", "data-to=", "data-move=")):  # marked art: the drawing says what moves and when
        marks = []; parent = {c: p for p in root.iter() for c in p}
        for e in list(root.iter()):
            if e.get("data-from") or e.get("data-to") or e.get("data-move"):
                mid = f"{sid}-m{len(marks)}"; attrs = dict(e.attrib)
                if e.get("data-move") == "draw":
                    e.set("id", mid)
                else:  # two wrappers: the outer slides (x, y, opacity), the inner turns and scales around its point.
                    # GSAP mixes up svgOrigin when one element both slides and turns; its own transform stays put.
                    p = parent[e]; i = list(p).index(e)
                    w = ET.Element(f"{{{SVG_NS}}}g", {"id": mid}); r = ET.SubElement(w, f"{{{SVG_NS}}}g", {"id": mid + "r"})
                    p.remove(e); r.append(e); p.insert(i, w)
                marks.append((mid, attrs))
        root.set("class", "full art"); root.set("id", f"{sid}-scene")
        return ET.tostring(root, encoding="unicode"), {"marks": marks}
    for e in list(root):
        if _tag(e) in NONDRAW:
            continue
        kind = None
        if _is_figure(e): kind = "fig"
        elif e is subj: kind = "subj"
        elif _tag(e) == "text": kind = "label"
        elif BEAM.search(str(e.get("fill", ""))): kind = "beam"
        elif _tag(e) in ("ellipse", "circle") and GLOW.search(str(e.get("fill", ""))) and _opacity(e) > .2: kind = "glow"
        elif _is_route(e): kind = "draw"
        if not kind or len(found[kind]) >= 8:
            continue
        i = list(root).index(e)
        fid = f"{sid}-{kind}{len(found[kind])}"; w = ET.Element(f"{{{SVG_NS}}}g", {"id": fid})
        root.remove(e); w.append(e); root.insert(i, w); found[kind].append(fid)
    root.set("class", "full art"); root.set("id", f"{sid}-scene")
    root.set("preserveAspectRatio", "xMidYMid slice")
    return ET.tostring(root, encoding="unicode"), found


GLOW = re.compile(r"glow|port|lamp|light|pulse|flare", re.I)
BEAM = re.compile(r"cone|beam|ray|torch|spot", re.I)
DOWN = re.compile(r"\b(sank|sink|sinks|sinking|fell|fall|falls|falling|drop|drops|dropped|dropping|descend\w*|dive[sd]?|diving|dove|plung\w*|"
                  r"crash\w*|hit the|slid|slide|down|lowered|lowering|deeper|plummet\w*)\b", re.I)
UP = re.compile(r"\b(ros[e]|rise[sn]?|rising|lift\w*|pull\w*|haul\w*|surface[sd]?|surfacing|climb\w*|up|ascen\w*|sucked|raised?|hoist\w*)\b", re.I)


def _has_full_rect(e):
    return any(_tag(k) == "rect" and _num(k, "width") >= VW * .9 and _num(k, "height") >= VH * .3 for k in e.iter())


def _is_route(e):
    """a drawn line worth animating on: a clear stroke, no fill, long enough (routes, ropes, depth lines)"""
    if _tag(e) not in ("path", "polyline", "line") or e.get("fill", "none") != "none" or not e.get("stroke"):
        return False
    if _opacity(e) < .6 or _num(e, "stroke-width", 1) < 2.5 or e.get("stroke-dasharray"):
        return False
    return len(e.get("d", e.get("points", ""))) > 25 or _tag(e) == "line"


def act(found, text, start, dur, seed, entering):
    """GSAP lines that make the scene act out the narration line `text`."""
    js = []; ir = "immediateRender:false"
    way = "down" if DOWN.search(text or "") else ("up" if UP.search(text or "") else "drift")
    movers = found["subj"] or found["fig"][:1]
    for k, mid in enumerate(movers):
        if entering and way != "drift":  # travel into its drawn place while the line is spoken
            dy = -280 if way == "down" else 260
            js.append(f'tl.fromTo("#{mid}",{{y:{dy},rotation:{-3 if way == "down" else 3}}},'
                      f'{{y:0,rotation:0,duration:{min(dur * .85, 3.0):.2f},ease:"power2.out"}},{start:.3f});')
        else:  # drifts and rocks in place, like it's in water or wind
            d = pick(seed + k, [1, -1])
            js.append(f'tl.fromTo("#{mid}",{{x:{-55 * d}}},{{x:{55 * d},duration:{dur:.2f},ease:"sine.inOut"}},{start:.3f});')
        js.append(f'tl.fromTo("#{mid}",{{rotation:-1.8}},{{rotation:1.8,duration:1.6,ease:"sine.inOut",yoyo:true,'
                  f'repeat:{max(1, int(dur / 1.6))},transformOrigin:"50% 50%",{ir}}},{start + (min(dur * .85, 3.0) if entering and way != "drift" else 0):.3f});')
    for k, gid in enumerate(found["glow"]):
        js.append(f'tl.fromTo("#{gid}",{{opacity:.45,scale:.94}},{{opacity:1,scale:1.06,duration:{.7 + .2 * k:.2f},ease:"sine.inOut",yoyo:true,'
                  f'repeat:{max(1, int(dur / .7))},transformOrigin:"50% 50%"}},{start:.3f});')
    for k, bid in enumerate(found["beam"]):
        js.append(f'tl.fromTo("#{bid}",{{rotation:-7,opacity:.65}},{{rotation:7,opacity:1,duration:1.8,ease:"sine.inOut",yoyo:true,'
                  f'repeat:{max(1, int(dur / 1.8))},transformOrigin:"50% 0%"}},{start:.3f});')
    if entering:
        for k, rid in enumerate(found["draw"]):  # the line draws itself on
            js.append(f'drawOn("#{rid}",{start + .2 + .25 * k:.3f},{min(1.6, dur * .6):.2f});')
        for k, lid in enumerate(found["label"]):  # labels pop in one after another
            t = start + .5 + .45 * k
            if t > start + dur - .4: t = start + dur - .4
            js.append(f'tl.fromTo("#{lid}",{{opacity:0,y:16}},{{opacity:1,y:0,duration:.35,ease:"back.out(2)"}},{t:.3f});')
    return js


def figure_motion(figs, start, dur, seed):
    """each person breathes, sways and shifts a little, out of step with the others"""
    js = []
    for k, fid in enumerate(figs):
        ph = (seed * 7 + k * 13) % 10 / 10
        br = 1.7 + ph * .8; sw = 2.6 + ph * 1.4
        rot = 1.6 + ph; dx = 6 + 6 * ph
        js.append(f'tl.fromTo("#{fid}",{{scaleY:1,y:0}},{{scaleY:1.022,y:-5,duration:{br / 2:.2f},ease:"sine.inOut",yoyo:true,'
                  f'repeat:{max(1, int(dur / (br / 2)))},transformOrigin:"50% 100%"}},{start + ph * .5:.3f});')
        js.append(f'tl.fromTo("#{fid}",{{rotation:{-rot:.2f},x:{-dx:.1f}}},{{rotation:{rot:.2f},x:{dx:.1f},duration:{sw / 2:.2f},ease:"sine.inOut",yoyo:true,'
                  f'repeat:{max(1, int(dur / (sw / 2)))},transformOrigin:"50% 100%"}},{start:.3f});')
    return js


def is_marked(path):
    try:
        t = path.read_text()
    except OSError:
        return False
    return any(k in t for k in ("data-from=", "data-to=", "data-move="))


TWEEN_KEYS = re.compile(r"^(x|y|rotation|scale|scaleX|scaleY|opacity|skewX)$")


def _props(spec, keys=None):
    """'y:-300, rotation:-20' -> GSAP object text (numbers only, known keys only, optionally only `keys`)"""
    out = []
    for part in (spec or "").split(","):
        if ":" not in part: continue
        k, v = (x.strip() for x in part.split(":", 1))
        if TWEEN_KEYS.match(k) and (keys is None or k in keys):
            out.append(f"{k}:{float(v):g}")
    return "{" + ",".join(out) + "}"


def marks(items, t_line):
    """Play animation marks written into the art (times are seconds after the narration line starts):
      data-from="y:-400,rotation:-30"  start like this, end where it is drawn
      data-to="y:10"                   end like this instead (with data-from, or alone from where it is drawn)
      data-at="1.2" data-dur="0.8"     when it starts and how long it takes
      data-ease="bounce.out"           any GSAP ease
      data-loop="yoyo" | "repeat"      keep going back and forth, or start over, until the shot ends
      data-origin="540 900"            point it turns or scales around, in picture coordinates
      data-move="draw"                 a stroke traces itself on
      data-move="pop"                  appears at data-at
      data-move="shake"                shakes for data-dur from data-at
    """
    js = []
    for mid, a in items:
        at = t_line + float(a.get("data-at", 0) or 0); d = float(a.get("data-dur", 1.2) or 1.2)
        ease = re.sub(r"[^a-zA-Z0-9.()]", "", a.get("data-ease", "power2.out")) or "power2.out"
        org = a.get("data-origin"); og = f',svgOrigin:"{" ".join(str(float(x)) for x in org.split()[:2])}"' if org else ""
        loop = a.get("data-loop"); rep = f",repeat:60{',yoyo:true' if loop == 'yoyo' else ''}" if loop else ""
        mv = a.get("data-move")
        if mv == "draw":
            js.append(f'drawOn("#{mid}",{at:.3f},{d:.2f},true);'); continue
        if mv == "pop":
            js.append(f'tl.fromTo("#{mid}",{{opacity:0,scale:.6}},{{opacity:1,scale:1,duration:.3,ease:"back.out(2.5)",transformOrigin:"50% 50%"}},{at:.3f});'); continue
        if mv == "shake":
            js.append(f'tl.fromTo("#{mid}",{{x:-9,y:4}},{{x:9,y:-4,duration:.05,ease:"none",yoyo:true,repeat:{max(1, int(d / .05))},immediateRender:false}},{at:.3f});')
            js.append(f'tl.to("#{mid}",{{x:0,y:0,duration:.05}},{at + d:.3f});'); continue
        for sel, keys, o in ((f"#{mid}", ("x", "y", "opacity"), ""), (f"#{mid}r", ("rotation", "scale", "scaleX", "scaleY", "skewX"), og)):
            fr, to = _props(a.get("data-from"), keys), _props(a.get("data-to"), keys)
            if fr == "{}" and to == "{}":
                continue
            if fr != "{}" and to != "{}":
                js.append(f'tl.fromTo("{sel}",{{...{fr}{o}}},{{...{to},duration:{d:.2f},ease:"{ease}"{o}{rep}}},{at:.3f});')
            elif fr != "{}":
                js.append(f'tl.from("{sel}",{{...{fr},duration:{d:.2f},ease:"{ease}"{o}{rep},immediateRender:true}},{at:.3f});')
            else:
                js.append(f'tl.to("{sel}",{{...{to},duration:{d:.2f},ease:"{ease}"{o}{rep}}},{at:.3f});')
    return js


def pick(seed, options):
    h = int(hashlib.md5(str(seed).encode()).hexdigest()[:8], 16)
    return options[h % len(options)]


# camera moves for a whole shot: (from, to) on the camera wrapper. Scale always covers the frame edges.
MOVES = {  # kept gentle: the action is in the picture now, the camera just follows it
    "push":   ({"scale": 1.04, "x": 0, "y": 0, "rotation": 0}, {"scale": 1.11, "x": 0, "y": -12, "rotation": 0}, "sine.inOut"),
    "pull":   ({"scale": 1.12, "x": 0, "y": -12, "rotation": 0}, {"scale": 1.05, "x": 0, "y": 0, "rotation": 0}, "sine.out"),
    "panL":   ({"scale": 1.08, "x": 25, "y": 0, "rotation": 0}, {"scale": 1.09, "x": -25, "y": -6, "rotation": 0}, "sine.inOut"),
    "panR":   ({"scale": 1.08, "x": -25, "y": -6, "rotation": 0}, {"scale": 1.09, "x": 25, "y": 0, "rotation": 0}, "sine.inOut"),
    "tiltUp": ({"scale": 1.08, "x": 0, "y": 40, "rotation": 0}, {"scale": 1.09, "x": 0, "y": -35, "rotation": 0}, "sine.inOut"),
    "tiltDn": ({"scale": 1.08, "x": 0, "y": -35, "rotation": 0}, {"scale": 1.09, "x": 0, "y": 40, "rotation": 0}, "sine.inOut"),
}
# punch-ins: hard cut to a tighter framing inside the same beat, slow drift so it still breathes
PUNCH = [
    ({"scale": 1.26, "x": 40, "y": 25, "rotation": 0}, {"scale": 1.22, "x": 25, "y": 10, "rotation": 0}, "sine.out"),
    ({"scale": 1.26, "x": -40, "y": 25, "rotation": 0}, {"scale": 1.22, "x": -25, "y": 10, "rotation": 0}, "sine.out"),
    ({"scale": 1.22, "x": 0, "y": -40, "rotation": 0}, {"scale": 1.27, "x": 0, "y": -25, "rotation": 0}, "sine.inOut"),
]


def camera(sel, start, dur, seed, punch=False, prev=None, still=False):
    """GSAP line for the shot's camera wrapper. Avoids repeating the previous move."""
    if still:  # the picture carries the action: barely-there push so it never feels frozen
        return f'tl.fromTo("{sel}",{{scale:1.02}},{{scale:1.06,duration:{dur:.3f},ease:"none"}},{start:.3f});', None
    if punch:
        a, b, ease = pick(seed, PUNCH); name = "punch"
    else:
        names = [k for k in MOVES if k != prev]
        name = pick(seed, names); a, b, ease = MOVES[name]
    js = (f'tl.fromTo("{sel}",{_o(a)},{{...{_o(b)},duration:{dur:.3f},ease:"{ease}"}},{start:.3f});')
    return js, name


def _o(d):
    return "{" + ",".join(f"{k}:{v}" for k, v in d.items()) + "}"


def parallax(sid, start, dur, seed, has_dots, setting):
    """relative layer motion inside the camera: backdrop drifts one way, scene the other, dots float."""
    d = pick(seed + 7, [1, -1]); js = []
    js.append(f'tl.fromTo("#{sid}-back",{{scale:1.06,x:{-14 * d}}},{{scale:1.08,x:{14 * d},duration:{dur:.3f},ease:"none"}},{start:.3f});')
    js.append(f'tl.fromTo("#{sid}-scene",{{scale:1.07,x:{30 * d},y:4}},{{scale:1.12,x:{-30 * d},y:-4,duration:{dur:.3f},ease:"sine.inOut"}},{start:.3f});')
    if has_dots:
        rise = setting in ("ocean", "cave", "underwater", "lake", "river", "sea")
        fall = setting in ("snow", "mountain", "arctic", "antarctic", "ice")
        dy = -170 if rise else (150 if fall else -60)
        js.append(f'tl.fromTo("#{sid}-dots",{{scale:1.1,y:0,x:{-20 * d}}},{{scale:1.14,y:{dy},x:{20 * d},duration:{dur:.3f},ease:"none"}},{start:.3f});')
        js.append(f'tl.fromTo("#{sid}-dots",{{opacity:1}},{{opacity:.55,duration:1.3,ease:"sine.inOut",yoyo:true,repeat:{max(1, int(dur / 1.3))}}},{start:.3f});')
    return js


def transition(cur, prv, start, xf, seed, reveal):
    """join between the previous shot and this one. Returns GSAP lines. cur/prv are shot ids."""
    a = f"#{cur} .fade"; b = f"#{prv} .fade"; ir = "immediateRender:false"
    if reveal:  # hard cut on the beat boundary; the flash + shake in hf.py land on it
        return [f'tl.set("{a}",{{opacity:0}},{start:.3f});', f'tl.set("{a}",{{opacity:1}},{start + xf:.3f});']
    kind = pick(seed, ["fade", "zoom", "whip", "zoom", "whip"])
    if kind == "fade":
        return [f'tl.fromTo("{a}",{{opacity:0}},{{opacity:1,duration:{xf},ease:"power1.inOut"}},{start:.3f});']
    if kind == "zoom":  # zoom-through: old shot rushes toward us, new one settles from close
        return [f'tl.fromTo("{b}",{{scale:1,filter:"blur(0px)"}},{{scale:1.35,opacity:0,filter:"blur(14px)",duration:{xf},ease:"power2.in",{ir}}},{start:.3f});',
                f'tl.fromTo("{a}",{{opacity:0,scale:1.25,filter:"blur(14px)"}},{{opacity:1,scale:1,filter:"blur(0px)",duration:{xf + .15:.3f},ease:"power3.out"}},{start:.3f});',
                f'tl.set("{a}",{{filter:"none"}},{start + xf + .16:.3f});']
    d = pick(seed + 3, [1, -1])  # whip pan
    return [f'tl.fromTo("{b}",{{x:0,filter:"blur(0px)"}},{{x:{-760 * d},filter:"blur(18px)",duration:{xf},ease:"power3.in",{ir}}},{start:.3f});',
            f'tl.fromTo("{a}",{{x:{760 * d},opacity:1,filter:"blur(18px)"}},{{x:0,filter:"blur(0px)",duration:{xf + .1:.3f},ease:"power3.out"}},{start:.3f});',
            f'tl.set("{a}",{{filter:"none"}},{start + xf + .11:.3f});']
