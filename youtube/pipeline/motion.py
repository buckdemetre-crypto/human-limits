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


def pick(seed, options):
    h = int(hashlib.md5(str(seed).encode()).hexdigest()[:8], 16)
    return options[h % len(options)]


# camera moves for a whole shot: (from, to) on the camera wrapper. Scale always covers the frame edges.
MOVES = {
    "push":   ({"scale": 1.03, "x": 0, "y": 10, "rotation": 0}, {"scale": 1.17, "x": 0, "y": -25, "rotation": 0}, "power1.inOut"),
    "pull":   ({"scale": 1.24, "x": 0, "y": -30, "rotation": 0}, {"scale": 1.05, "x": 0, "y": 0, "rotation": 0}, "power2.out"),
    "panL":   ({"scale": 1.15, "x": 60, "y": 0, "rotation": 0}, {"scale": 1.17, "x": -60, "y": -10, "rotation": 0}, "sine.inOut"),
    "panR":   ({"scale": 1.15, "x": -60, "y": -10, "rotation": 0}, {"scale": 1.17, "x": 60, "y": 0, "rotation": 0}, "sine.inOut"),
    "tiltUp": ({"scale": 1.16, "x": 0, "y": 95, "rotation": 0}, {"scale": 1.18, "x": 0, "y": -85, "rotation": 0}, "power1.inOut"),
    "tiltDn": ({"scale": 1.16, "x": 0, "y": -85, "rotation": 0}, {"scale": 1.18, "x": 0, "y": 95, "rotation": 0}, "power1.inOut"),
    "dutch":  ({"scale": 1.08, "x": -20, "y": 0, "rotation": -1.6}, {"scale": 1.22, "x": 20, "y": -20, "rotation": 1.2}, "sine.inOut"),
}
# punch-ins: hard cut to a tighter framing inside the same beat, slow drift so it still breathes
PUNCH = [
    ({"scale": 1.34, "x": 50, "y": 30, "rotation": 0}, {"scale": 1.28, "x": 30, "y": 10, "rotation": 0}, "sine.out"),
    ({"scale": 1.34, "x": -50, "y": 30, "rotation": 0}, {"scale": 1.28, "x": -30, "y": 10, "rotation": 0}, "sine.out"),
    ({"scale": 1.3, "x": 0, "y": -50, "rotation": .8}, {"scale": 1.37, "x": 0, "y": -30, "rotation": -.4}, "sine.inOut"),
]


def camera(sel, start, dur, seed, punch=False, prev=None):
    """GSAP line for the shot's camera wrapper. Avoids repeating the previous move."""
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
