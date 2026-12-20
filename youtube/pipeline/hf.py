"""HyperFrames renderer: builds an HTML/GSAP composition per part and renders it with the free, local
HyperFrames CLI (github.com/heygen-com/hyperframes, Apache 2.0; no HeyGen account or cloud render).

The scene art (parallax layers, people, boats, close-ups) still comes from render.py's painter, saved as
images; everything that moves is done in HTML: camera moves, crossfades, weather, word-by-word captions,
the live data panel, part badge, labels, place stamps, cross-section depth marker, reveal punches, grain
and the end card. Motion (depth layers, camera moves, punch-ins, transitions, handheld, haze) is in motion.py.
Audio uses render.py's approved mix. Outputs work/PartN.mp4 and PartN.srt.
Usage: WORK=work python3 hf.py [1 2 3]
"""
import json, math, os, pathlib, re, shutil, subprocess, sys
import numpy as np
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import render as R  # noqa: E402
import motion as M  # noqa: E402
import look as LK  # noqa: E402  painted plates + rigged characters

W, H, FPS, PAD, XF, END = R.W, R.H, R.FPS, R.PAD, R.XF, R.END
WORK = R.WORK
HF_VERSION = os.environ.get("HYPERFRAMES_VERSION", "0.10.25")
CLOSE = ("lamp_face", "gauge", "calendar", "map", "rope_hands", "radio", "cross_section")
KEY = re.compile(r"\d|^[A-Z][a-z]+$")
SHOT_LEN = 3.0  # seconds per shot; a longer beat is cut into a wide shot then punch-ins
PLATE_FADE = float(os.environ.get("HL_PLATE_FADE", "0.12"))  # how much of the art's flat backdrop stays over a painted plate


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def fmt(v):
    return f"{v:,.0f}" if abs(v) >= 10 or float(v).is_integer() else f"{v:.1f}"


def custom_art(n, beat, A, sid, fade=None, hide_people=False):
    """custom art: if WORK/art/P<n>_B<beat>.svg exists and parses, copy it into the project and return its
    file name; otherwise (missing or broken SVG) return None so the shot falls back to the kit painter.
    Also writes depth layers <sid>-back/-dots/-scene/-front.svg when the art can be split (see motion.py)."""
    src = WORK / "art" / f"P{n}_B{beat + 1}.svg"
    if not src.exists():
        return None
    try:
        import xml.dom.minidom
        doc = xml.dom.minidom.parse(str(src))
        if doc.documentElement.tagName.split(":")[-1] != "svg":
            raise ValueError("root is not <svg>")
        shutil.copyfile(src, A / f"{sid}.svg")
        if fade is not None or hide_people:  # painted plate behind it / rig draws its people
            txt = LK.prepare_art(src.read_text(), fade, hide_people)
            src = A / f"{sid}-src.svg"; src.write_text(txt)
        try:
            layers = {} if M.is_marked(src) else (M.split_art(src) or {})
        except Exception as e:  # noqa: BLE001
            print(f"custom art {src.name}: no depth layers ({type(e).__name__}: {e})"); layers = {}
        if not layers:  # can't split: the whole picture is the scene, so its people can still move
            layers = {"scene": src.read_text()}
        for k, txt in layers.items():
            (A / f"{sid}-{k}.svg").write_text(txt)
        return f"{sid}.svg", layers
    except Exception as e:  # noqa: BLE001
        print(f"custom art {src.name} unusable ({type(e).__name__}: {e}); using kit art")
        return None


def build(n):
    story = json.loads((WORK / "story.json").read_text())
    part = next(p for p in story["parts"] if p["part"] == n)
    timing = json.loads((WORK / f"Part{n}_beats.json").read_text())
    beats = timing["beats"]; voice_len = float(timing["duration"])
    vend = voice_len + 0.5; total = round(vend + END, 3)
    proj = WORK / f"hf{n}"
    if proj.exists(): shutil.rmtree(proj)
    (proj / "assets").mkdir(parents=True)
    A = proj / "assets"

    # ---------- shots (same cutting as render.py) ----------
    shots, seed, last = [], n * 1000, ""
    beat_of, nth = [], []  # custom art: beat index of each shot, and which shot of its beat it is
    for i, (b, bt) in enumerate(zip(part["beats"], beats)):
        sc = b.setdefault("scene", {})
        if sc.get("stamp"): last = sc["stamp"]
        t0 = 0 if i == 0 else bt["start"] - 0.2
        t1 = beats[i + 1]["start"] - 0.2 if i + 1 < len(beats) else vend
        k = max(1, round((t1 - t0) / SHOT_LEN))
        if M.is_marked(WORK / "art" / f"P{n}_B{i + 1}.svg"):
            k = 1  # art with its own animation plays as one continuous shot
        for j in range(k):
            seed += 1
            shots.append((R.Shot(sc, t0 + (t1 - t0) * j / k, t0 + (t1 - t0) * (j + 1) / k, seed, j % 2 == 1), seed))
            beat_of.append(i); nth.append(j)

    html, js, weather = [], [], []
    prev_move = None
    LW, LH = int(W * PAD), int(H * PAD)
    for si, (sh, sd) in enumerate(shots):
        start = 0 if si == 0 else sh.t0 - XF
        end = sh.t1 if si + 1 < len(shots) else vend
        dur = end - start
        sid = f"s{si}"
        inner = []
        kind = sh.scene.get("subject")
        plate = LK.pick_plate(sh.scene, sd)  # painted background for this shot, if the library has one
        cast = LK.cast_of(sh.scene)
        art = custom_art(n, beat_of[si], A, sid, fade=PLATE_FADE if plate else None, hide_people=bool(cast))
        if art:
            art, layers = art
            # camera wrapper (one move per shot) around depth layers that drift against each other
            marked = M.is_marked(WORK / "art" / f"P{n}_B{beat_of[si] + 1}.svg")
            cam, prev_move = M.camera(f"#{sid}-cam", start, dur, sd, punch=nth[si] > 0, prev=prev_move, still=marked)
            try:  # the scene is inlined so the people in it can move; ids are prefixed per shot
                scene, found = M.inline_scene(layers["scene"], sid)
            except Exception as e:  # noqa: BLE001
                print(f"{sid}: scene stays still ({type(e).__name__}: {e})")
                scene, found = f'<img id="{sid}-scene" class="full art" src="assets/{sid}-scene.svg">', {"fig": []}
            imgs = "".join(f'<img id="{sid}-{k}" class="full art" src="assets/{sid}-{k}.svg">' for k in ("back", "dots") if k in layers)
            pl, people = "", ""
            if plate:
                (A / "bg").mkdir(exist_ok=True); shutil.copyfile(LK.BG / f"{plate}.webp", A / "bg" / f"{plate}.webp")
                pl = f'<img id="{sid}-plate" class="full plate" src="assets/bg/{plate}.webp" style="{LK.plate_css(sh.scene, plate)}">'
                d = M.pick(sd + 11, [1, -1])
                js.append(f'tl.fromTo("#{sid}-plate",{{scale:1.06,x:{-18 * d}}},{{scale:1.1,x:{18 * d},duration:{dur:.3f},ease:"none"}},{start:.3f});')
            if cast:
                people = f'<div id="{sid}-cast" class="full cast"></div>'
                js.append(LK.cast_js(sid, start, dur, cast, sh.scene))
            inner.append(f'<div id="{sid}-cam" class="cam">{pl}{imgs}{scene}{people}</div>')
            if "front" in layers:
                inner.append(f'<img id="{sid}-front" class="full" src="assets/{sid}-front.svg">')
            if "back" in layers:
                js.extend(M.parallax(sid, start, dur, sd, "dots" in layers, sh.scene.get("setting")))
            js.extend(M.figure_motion(found.get("fig", []), start, dur, sd))
            if found.get("marks"):  # the artist animated this picture: play its marks from when the line starts
                js.extend(M.marks(found["marks"], beats[beat_of[si]]["start"]))
            elif "subj" in found:  # the picture acts out the line being spoken
                js.extend(M.act(found, part["beats"][beat_of[si]].get("text", ""), start + (XF if si else 0), dur, sd, nth[si] == 0))
            js.append(cam)
        elif sh.close and kind == "cross_section":
            info = {}
            R.cross_section(sh.scene, 0, 0, sd, marker=False, info=info).convert("RGB").save(A / f"{sid}.jpg", quality=90)
            inner.append(f'<img id="{sid}-bg" class="full" src="assets/{sid}.jpg">')
            x, top, bot = info["x"], info["top"], info["bottom"]
            inner.append(f'<div id="{sid}-dash" class="dash" style="left:{x - 2:.0f}px;top:{top}px;height:{bot - top}px"></div>')
            inner.append(f'<div id="{sid}-mk" class="marker" style="left:{x - 70:.0f}px;top:{top - 70}px"><i></i></div>')
            js.append(f'tl.fromTo("#{sid}-bg",{{scale:1.04}},{{scale:1.12,duration:{dur:.3f},ease:"none"}},{start:.3f});')
            js.append(f'tl.fromTo("#{sid}-dash",{{scaleY:0}},{{scaleY:1,duration:{min(1.6, dur):.3f},ease:"power2.out"}},{start + .1:.3f});')
            js.append(f'tl.fromTo("#{sid}-mk",{{y:0}},{{y:{(bot - top) * .92:.0f},duration:{dur:.3f},ease:"power1.inOut"}},{start:.3f});')
            js.append(f'tl.fromTo("#{sid}-mk i",{{scale:.85}},{{scale:1.15,duration:.5,ease:"sine.inOut",yoyo:true,repeat:{max(1, int(dur / .5))}}},{start:.3f});')
        elif sh.close:
            fr = sh.frame((sh.t0 + sh.t1) / 2).convert("RGB")
            fr.save(A / f"{sid}.jpg", quality=90)
            inner.append(f'<img id="{sid}-bg" class="full" src="assets/{sid}.jpg">')
            z0, z1 = (1.0, 1.08) if si % 2 else (1.08, 1.0)
            js.append(f'tl.fromTo("#{sid}-bg",{{scale:{z0}}},{{scale:{z1},duration:{dur:.3f},ease:"sine.inOut"}},{start:.3f});')
        else:
            z0, z1 = sh.zoom
            for li, (L, dpt) in enumerate(sh.layers):
                L.resize((LW, LH), Image.LANCZOS).save(A / f"{sid}-l{li}.webp", quality=88)
                a0, a1 = 1 + (z0 - 1) * dpt, 1 + (z1 - 1) * dpt
                x0, x1 = sh.pan[0] * .5 * dpt * W * PAD, -sh.pan[0] * .5 * dpt * W * PAD
                y0, y1 = sh.pan[1] * .25 * dpt * H * PAD, -sh.pan[1] * .25 * dpt * H * PAD
                inner.append(f'<img id="{sid}-l{li}" class="layer" src="assets/{sid}-l{li}.webp">')
                js.append(f'tl.fromTo("#{sid}-l{li}",{{scale:{a0:.4f},x:{x0:.1f},y:{y0:.1f}}},'
                          f'{{scale:{a1:.4f},x:{x1:.1f},y:{y1:.1f},duration:{sh.t1 - start:.3f},ease:"sine.inOut"}},{start:.3f});')
            for k, (spr, x, y, ph) in enumerate(sh.sprites):
                spr.save(A / f"{sid}-p{k}.webp", quality=92)
                px = W * x - spr.width / 2; py = H * y - spr.height
                inner.append(f'<div id="{sid}-sh{k}" class="shadow" style="left:{px + 10:.0f}px;top:{py + spr.height - 30:.0f}px;width:{spr.width - 20}px"></div>')
                lamp = sh.scene.get("setting") in ("cave", "mine") and spr.height > 200
                if lamp:
                    inner.append(f'<div id="{sid}-g{k}" class="lamp" style="left:{px + spr.width / 2 - 130:.0f}px;top:{py - 90:.0f}px"></div>')
                inner.append(f'<img id="{sid}-p{k}" class="sprite" src="assets/{sid}-p{k}.webp" style="left:{px:.0f}px;top:{py:.0f}px">')
                dx0, dx1 = -20 + sh.pan[0] * .5 * W, 20 - sh.pan[0] * .5 * W
                for el in ([f"#{sid}-p{k}", f"#{sid}-sh{k}"] + ([f"#{sid}-g{k}"] if lamp else [])):
                    js.append(f'tl.fromTo("{el}",{{x:{dx0:.1f}}},{{x:{dx1:.1f},duration:{sh.t1 - start:.3f},ease:"sine.inOut"}},{start:.3f});')
                js.append(f'tl.fromTo("#{sid}-p{k}",{{y:-4}},{{y:4,duration:2,ease:"sine.inOut",yoyo:true,repeat:{max(1, int(dur / 2))}}},{start + ph % 1:.3f});')
        if si > 0 and nth[si] == 0:  # new beat: varied join; inside a beat it is a hard cut
            js.extend(M.transition(sid, f"s{si - 1}", start, XF, sd, bool(part["beats"][beat_of[si]].get("reveal"))))
        html.append(f'<div id="{sid}" class="clip shot" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="0" style="z-index:{10 + si}">'
                    f'<div class="fade">{"".join(inner)}</div></div>')
        wt = sh.weather if not (sh.close and kind == "cross_section") else ("bubbles" if sh.scene.get("setting") in ("ocean", "cave") else "clear")
        weather.append([round(start, 3), round(end, 3), wt, len(sh.parts), sd])

    # ---------- stamps ----------
    for si, (sh, sd) in enumerate(shots):
        if sh.stamp:
            st = sh.t0 if si else 0.15
            html.append(f'<div id="st{si}" class="clip stamp" data-start="{st:.3f}" data-duration="2.8" data-track-index="2"><b></b><span>{esc(sh.stamp.upper())}</span></div>')
            js.append(f'tl.fromTo("#st{si} b",{{scaleY:0}},{{scaleY:1,duration:.3,ease:"power3.out"}},{st:.3f});')
            js.append(f'tl.fromTo("#st{si} span",{{x:-30,opacity:0}},{{x:0,opacity:1,duration:.4,ease:"power3.out"}},{st + .1:.3f});')
            js.append(f'tl.to("#st{si}",{{opacity:0,duration:.3}},{st + 2.45:.3f});')

    # ---------- HUD panel, counting from the previous value ----------
    segs, prev = [], None
    for i, (b, bt) in enumerate(zip(part["beats"], beats)):
        h = b.get("hud")
        if h and isinstance(h.get("value"), (int, float)):
            if prev and prev["h"].get("label") == h.get("label") and prev["h"]["value"] == h["value"] and prev["h"].get("sub") == h.get("sub"):
                prev["end"] = vend; continue
            frm = prev["h"]["value"] if prev and prev["h"].get("label") == h.get("label") else 0
            if prev: prev["end"] = bt["start"]
            prev = {"h": h, "from": frm, "start": bt["start"] if segs else min(bt["start"], .3), "end": vend}
            segs.append(prev)
    vmax = {}
    for s in segs: vmax[s["h"].get("label")] = max(vmax.get(s["h"].get("label"), 0), abs(s["h"]["value"]))
    for k, s in enumerate(segs):
        h = s["h"]; hid = f"hud{k}"; d = s["end"] - s["start"]
        frac = abs(h["value"]) / (vmax[h.get("label")] or 1); f0 = abs(s["from"]) / (vmax[h.get("label")] or 1)
        html.append(f'<div id="{hid}" class="clip hud" data-start="{s["start"]:.3f}" data-duration="{d:.3f}" data-track-index="3">'
                    f'<div class="lab"><i class="dot"></i>{esc(str(h.get("label", "")).upper())}</div>'
                    f'<div class="val"><span id="{hid}-n">{fmt(s["from"])}</span><small>{esc(h.get("unit", ""))}</small></div>'
                    f'<div class="bar"><u id="{hid}-b"></u></div>'
                    + (f'<div class="sub">{esc(h.get("sub", ""))}</div>' if h.get("sub") else "") + '</div>')
        if k == 0:
            js.append(f'tl.fromTo("#{hid}",{{x:-60,opacity:0}},{{x:0,opacity:1,duration:.5,ease:"power3.out"}},{s["start"]:.3f});')
        js.append(f'count("#{hid}-n",{s["from"]},{h["value"]},{s["start"]:.3f},1.4);')
        js.append(f'tl.fromTo("#{hid}-b",{{scaleX:{f0:.3f}}},{{scaleX:{frac:.3f},duration:1.4,ease:"power2.out"}},{s["start"]:.3f});')
        js.append(f'tl.fromTo("#{hid} .dot",{{opacity:1}},{{opacity:.2,duration:.6,ease:"none",yoyo:true,repeat:{max(1, int(d / .6))}}},{s["start"]:.3f});')
        if k:
            js.append(f'tl.fromTo("#{hid} .val",{{color:"#ffd640"}},{{color:"#ffffff",duration:1.6,ease:"power1.in"}},{s["start"]:.3f});')

    # ---------- labels (tags) ----------
    for i, (b, bt) in enumerate(zip(part["beats"], beats)):
        if b.get("tag"):
            t = bt["start"]
            html.append(f'<div id="tag{i}" class="clip tag" data-start="{t:.3f}" data-duration="3.5" data-track-index="4">{esc(b["tag"].upper())}</div>')
            js.append(f'tl.fromTo("#tag{i}",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.45,ease:"power3.out"}},{t:.3f});')
            js.append(f'tl.to("#tag{i}",{{opacity:0,duration:.3}},{t + 3.15:.3f});')

    # ---------- reveal punches ----------
    reveals = []  # handheld camera shakes harder right after these times
    for i, (b, bt) in enumerate(zip(part["beats"], beats)):
        if b.get("reveal") and i > 0:
            t = bt["start"]; reveals.append(round(t, 3))
            js.append(f'tl.fromTo("#flash",{{opacity:.28}},{{opacity:0,duration:.35,ease:"power2.out",immediateRender:false}},{t:.3f});')
            js.append(f'tl.fromTo("#stage",{{scale:1.045}},{{scale:1,duration:.6,ease:"power3.out",immediateRender:false}},{t:.3f});')

    # ---------- captions, word by word ----------
    chs = R.chunks(beats); R.srt(chs, WORK / f"Part{n}.srt")
    for ci, c in enumerate(chs):
        ws = c["words"]
        hi = [bool(KEY.search(w.strip(".,!?;:\"'"))) and i > 0 or bool(re.search(r"\d", w)) for i, w in enumerate(ws)]
        if not any(hi): hi[max(range(len(ws)), key=lambda i: len(ws[i]))] = True
        d = min(c["end"] + .05, vend) - c["start"]
        spans = "".join(f'<span id="c{ci}w{k}"{" class=hi" if h else ""}>{esc(w.upper())}</span> ' for k, (w, h) in enumerate(zip(ws, hi)))
        html.append(f'<div id="c{ci}" class="clip cap" data-start="{c["start"]:.3f}" data-duration="{d:.3f}" data-track-index="5">{spans}</div>')
        tot = sum(len(w) + 1 for w in ws); t = c["start"]
        for k, w in enumerate(ws):
            js.append(f'tl.fromTo("#c{ci}w{k}",{{opacity:0,scale:.7,y:24}},{{opacity:1,scale:1,y:0,duration:.16,ease:"back.out(2.5)"}},{t:.3f});')
            t += (c["end"] - c["start"]) * (len(w) + 1) / tot * .8

    # ---------- end card ----------
    endc = (f'<div id="endc" class="clip endc" data-start="{vend:.3f}" data-duration="{END:.3f}" data-track-index="6">'
                '<h1>HUMAN LIMITS</h1><b></b><p>True stories. Follow for more.</p></div>')
    js.append(f'tl.fromTo("#endc",{{opacity:0}},{{opacity:1,duration:.3}},{vend:.3f});')
    js.append(f'tl.fromTo("#endc h1",{{scale:1.25,opacity:0}},{{scale:1,opacity:1,duration:.9,ease:"power3.out"}},{vend:.3f});')
    js.append(f'tl.fromTo("#endc b",{{scaleX:0}},{{scaleX:1,duration:.7,ease:"power3.out"}},{vend + .3:.3f});')
    js.append(f'tl.fromTo("#endc p",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.5}},{vend + .5:.3f});')

    # badge
    js.append('tl.fromTo("#badge",{x:-40,opacity:0},{x:0,opacity:1,duration:.45,ease:"power3.out"},0.1);')
    # grain jitter (stepped, deterministic)
    steps = int(total * 12)
    js.append(f'tl.fromTo("#grain",{{x:0,y:0}},{{x:-271,y:-487,duration:{total},ease:"steps({steps})"}},0);')

    shutil.copyfile(LK.RIG, A / "rig.js")
    R.vignette().save(A / "vignette.png")
    haze().save(A / "haze.png")
    g = np.random.default_rng(3).normal(0, 1, (H // 2 + 300, W // 2 + 200))
    a = np.zeros(g.shape + (4,), np.uint8); a[..., :3] = np.where(g[..., None] > 0, 255, 0); a[..., 3] = np.clip(np.abs(g) * 9, 0, 22).astype(np.uint8)
    Image.fromarray(a).save(A / "grain.png")

    page = TEMPLATE.replace("%TOTAL%", f"{total}").replace("%W%", str(W)).replace("%H%", str(H)) \
        .replace("%PART%", str(n)).replace("%SHOTS%", "\n".join(h for h in html if 'class="clip shot"' in h)) \
        .replace("%BODY%", "\n".join(h for h in html if 'class="clip shot"' not in h)).replace("%JS%", "\n".join(js)) \
        .replace("%WEATHER%", json.dumps(weather)).replace("%ENDCARD%", endc) \
        .replace("%REVEALS%", json.dumps(reveals)).replace("%CASTJS%", LK.SNIPPET)
    (proj / "index.html").write_text(page)
    (proj / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}}))
    return proj, total


def haze():
    """soft drifting murk: smooth noise made at quarter size, 1.6 frames wide so it can slide across"""
    rng = np.random.default_rng(11); h, w = H // 8, int(W * 1.6) // 8
    a = np.zeros((h, w), np.float32)
    for s, amp in ((16, 1.0), (34, .5), (70, .3)):
        g = rng.random((h // s + 2, w // s + 2)).astype(np.float32)
        a += amp * np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    a = np.clip((a / 1.75 - .35) * 1.9, 0, 1) ** 1.6
    rgba = np.zeros((h, w, 4), np.uint8); rgba[..., :3] = (205, 215, 228); rgba[..., 3] = (a * 120).astype(np.uint8)
    return Image.fromarray(rgba).resize((int(W * 1.6), H), Image.BICUBIC)


def render_part(n):
    proj, total = build(n)
    out = WORK / f"Part{n}.video.tmp.mp4"
    env = dict(os.environ, HYPERFRAMES_NO_TELEMETRY="1")
    subprocess.run(["npx", "--yes", f"hyperframes@{HF_VERSION}", "render", str(proj), "--fps", str(FPS), "--quality",
                    os.environ.get("HF_QUALITY", "looks"), "--crf", os.environ.get("HF_CRF", "22"), "--quiet", "-o", str(out.resolve())], check=True, env=env)
    out_tmp = R.mix_audio(n, out, total)
    final = WORK / f"Part{n}.mp4"; out_tmp.rename(final); out.unlink()
    print(f"Part{n}.mp4 {total:.1f}s {final.stat().st_size / 1e6:.1f} MB")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=%W%, height=%H%" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<script src="assets/rig.js"></script>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { width: %W%px; height: %H%px; overflow: hidden; background: #05070c; }
#root { position: relative; width: 100%; height: 100%; overflow: hidden; font-family: Montserrat, sans-serif; }
#stage { position: absolute; inset: 0; }
#hand { position: absolute; inset: 0; transform-origin: 50% 50%; }
.cam { position: absolute; inset: 0; transform-origin: 50% 48%; }
#haze { position: absolute; left: 0; top: 0; width: calc(%W%px * 1.6); height: %H%px; z-index: 190; opacity: .3; mix-blend-mode: screen; pointer-events: none; }
#sweep { position: absolute; left: 0; top: 0; width: 1500px; height: 1500px; z-index: 195; border-radius: 50%; pointer-events: none;
  background: radial-gradient(closest-side, rgba(255,244,222,.16), rgba(255,244,222,.06) 45%, rgba(255,244,222,0)); mix-blend-mode: screen; }
.shot { position: absolute; inset: 0; overflow: hidden; }
.fade { position: absolute; inset: 0; }
.full { position: absolute; left: 0; top: 0; width: %W%px; height: %H%px; }
.plate { object-fit: cover; }
.cast { pointer-events: none; }
.art { object-fit: cover; transform-origin: 50% 45%; }
.layer { position: absolute; left: calc((100% - %W%px * 1.22) / 2); top: calc((100% - %H%px * 1.22) / 2); width: calc(%W%px * 1.22); height: calc(%H%px * 1.22); }
.sprite { position: absolute; }
.shadow { position: absolute; height: 40px; border-radius: 50%; background: radial-gradient(closest-side, rgba(0,0,0,.55), rgba(0,0,0,0)); }
.lamp { position: absolute; width: 260px; height: 260px; border-radius: 50%; background: radial-gradient(closest-side, rgba(255,236,190,.55), rgba(255,236,190,0)); }
.dash { position: absolute; width: 4px; transform-origin: 50% 0%; background: repeating-linear-gradient(to bottom, rgba(255,255,255,.85) 0 18px, transparent 18px 36px); }
.marker { position: absolute; width: 140px; height: 140px; }
.marker i { position: absolute; inset: 0; border-radius: 50%; background: radial-gradient(closest-side, #fff7dc 0 16%, rgba(255,226,140,.8) 24%, rgba(255,210,110,0) 100%); }
#wx, #vig, #grain, #flash { position: absolute; pointer-events: none; }
#wx { left: 0; top: 0; z-index: 200; }
#vig { left: 0; top: 0; width: %W%px; height: %H%px; z-index: 210; }
#grain { left: 0; top: 0; width: calc(%W%px + 400px); height: calc(%H%px + 600px); image-rendering: pixelated; z-index: 215; opacity: .9; }
#flash { inset: 0; background: #fff; opacity: 0; z-index: 220; }
#badge { position: absolute; left: 56px; top: 120px; z-index: 300; font: 700 30px "JetBrains Mono", monospace; color: #ffdc6e; letter-spacing: .06em;
  padding: 8px 18px; border: 3px solid #ffcd40; border-radius: 10px; background: rgba(8,10,16,.66); }
.hud { position: absolute; left: 56px; top: 196px; z-index: 300; min-width: 300px; padding: 14px 26px 16px; border-radius: 14px;
  background: rgba(10,16,28,.68); border: 2px solid rgba(140,190,255,.45); box-shadow: 0 10px 40px rgba(0,0,0,.35); }
.hud .lab { font: 700 26px "JetBrains Mono", monospace; color: #96c4ff; letter-spacing: .08em; display: flex; align-items: center; gap: 12px; }
.hud .dot { width: 12px; height: 12px; border-radius: 50%; background: #ff4b4b; display: inline-block; }
.hud .val { font: 800 92px/1.05 Montserrat, sans-serif; color: #fff; font-variant-numeric: tabular-nums; }
.hud .val small { font-size: 46px; margin-left: 10px; }
.hud .bar { height: 6px; margin: 6px 0 8px; background: rgba(255,255,255,.12); border-radius: 3px; overflow: hidden; }
.hud .bar u { display: block; height: 100%; background: #ffcd40; transform-origin: 0% 50%; }
.hud .sub { font: 500 26px "JetBrains Mono", monospace; color: #bec8d7; }
.tag { position: absolute; left: 56px; top: 440px; z-index: 300; font: 700 30px "JetBrains Mono", monospace; color: #0e0e12;
  background: #ffc428; padding: 10px 18px; border-radius: 6px; letter-spacing: .04em; }
.stamp { position: absolute; left: 60px; top: 1560px; z-index: 300; display: flex; align-items: center; gap: 16px; }
.stamp b { width: 6px; height: 48px; background: #ffcd40; transform-origin: 50% 100%; }
.stamp span { font: 700 36px Montserrat, sans-serif; color: #ecf0f8; letter-spacing: .04em; text-shadow: 0 3px 12px rgba(0,0,0,.7); }
.cap { position: absolute; left: 90px; width: 900px; top: 1190px; z-index: 310; text-align: center;
  font: 900 92px/1.12 Montserrat, sans-serif; color: #fff; -webkit-text-stroke: 3px #0a0a0e; paint-order: stroke fill;
  text-shadow: 0 8px 24px rgba(0,0,0,.85); }
.cap span { display: inline-block; }
.cap .hi { color: #ffd640; }
.endc { position: absolute; inset: 0; z-index: 400; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 26px;
  background: radial-gradient(ellipse at 50% 40%, #1c2a4a 0%, #070b18 70%); padding-bottom: 300px; }
.endc h1 { font: 900 110px Montserrat, sans-serif; color: #fff; letter-spacing: .08em; }
.endc b { width: 420px; height: 6px; background: #ffcd40; border-radius: 3px; }
.endc p { font: 600 46px Montserrat, sans-serif; color: #c8d2e4; }
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="%TOTAL%" data-width="%W%" data-height="%H%">
<div id="stage"><div id="hand">
%SHOTS%
<img id="haze" src="assets/haze.png">
<div id="sweep"></div>
</div>
%BODY%
</div>
<canvas id="wx" width="%W%" height="%H%"></canvas>
<img id="vig" src="assets/vignette.png">
<img id="grain" src="assets/grain.png">
<div id="flash"></div>
<div id="badge">PART %PART% / 3</div>
%ENDCARD%
</div>
<script>
const tl = gsap.timeline({ paused: true });
%CASTJS%
function drawOn(sel, at, d, self) {  // a drawn line traces itself on
  const g = document.querySelector(sel); if (!g) return; const el = self ? g : g.firstElementChild; if (!el || !el.getTotalLength) return;
  const L = Math.ceil(el.getTotalLength()) + 2; el.style.strokeDasharray = L;
  tl.fromTo(el, { strokeDashoffset: L }, { strokeDashoffset: 0, duration: d, ease: "power1.inOut" }, at);
}
function count(sel, a, b, at, d) {
  const o = { v: a }, el = document.querySelector(sel);
  const f = v => (Math.abs(b) >= 10 || Number.isInteger(b)) ? Math.round(v).toLocaleString("en-US") : v.toFixed(1);
  tl.fromTo(o, { v: a }, { v: b, duration: d, ease: "power2.out", immediateRender: false, onUpdate: () => { el.textContent = f(o.v); } }, at);
}
%JS%
// weather particles: a pure function of timeline time, seeded per shot
const WX = %WEATHER%, cv = document.getElementById("wx"), cx = cv.getContext("2d"), Wd = cv.width, Hd = cv.height;
function rng(s) { return () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const PS = WX.map(w => { const r = rng(w[4]); return Array.from({ length: w[3] }, () => [r(), r(), r(), r()]); });
function drawWx(t) {
  cx.clearRect(0, 0, Wd, Hd);
  let i = -1; for (let k = 0; k < WX.length; k++) if (WX[k][0] <= t) i = k;
  if (i < 0) return; const kind = WX[i][2];
  for (const [x, y, s, v] of PS[i]) {
    if (kind === "snow") { const yy = (y + t * (.04 + v * .05)) % 1, xx = ((x + .02 * Math.sin(t + v * 9)) % 1 + 1) % 1, r = 2 + s * 5;
      cx.fillStyle = `rgba(240,244,250,${(120 + 120 * s) / 255})`; cx.beginPath(); cx.arc(xx * Wd, yy * Hd, r, 0, 7); cx.fill(); }
    else if (kind === "rain") { const yy = (y + t * (.9 + v * .5)) % 1, xx = x * Wd; cx.strokeStyle = "rgba(190,205,225,.43)"; cx.lineWidth = 2;
      cx.beginPath(); cx.moveTo(xx, yy * Hd); cx.lineTo(xx - 8, yy * Hd + 50 + 30 * s); cx.stroke(); }
    else if (kind === "bubbles") { const yy = ((y - t * (.05 + v * .05)) % 1 + 1) % 1, r = 4 + s * 12; cx.strokeStyle = "rgba(200,230,255,.55)"; cx.lineWidth = 2;
      cx.beginPath(); cx.arc(x * Wd + 10 * Math.sin(t * 2 + v * 9), yy * Hd, r, 0, 7); cx.stroke(); }
    else if (kind !== "stars") { const yy = ((y + t * .01 * (v - .5)) % 1 + 1) % 1, xx = (x + t * .012 * (s + .2)) % 1, r = 1.5 + s * 2.5;
      cx.fillStyle = `rgba(230,230,240,${(30 + 50 * v) / 255})`; cx.beginPath(); cx.arc(xx * Wd, yy * Hd, r, 0, 7); cx.fill(); }
  }
}
// handheld camera, drifting haze and a slow light sweep: pure functions of time
const REV = %REVEALS%, hand = document.getElementById("hand"), hz = document.getElementById("haze"), sw = document.getElementById("sweep");
function drawCam(t) {
  let k = 1; for (const r of REV) if (t >= r && t < r + 1) k += 7 * Math.exp(-(t - r) * 5);
  const x = 3.2 * Math.sin(.83 * t) + 1.8 * Math.sin(2.1 * t + 1.3) + (k - 1) * 1.6 * Math.sin(41 * t);
  const y = 2.6 * Math.sin(.61 * t + 2) + 1.4 * Math.sin(1.7 * t + .4) + (k - 1) * 1.6 * Math.sin(37 * t + 1);
  const r = .14 * Math.sin(.47 * t + .5) + (k - 1) * .05 * Math.sin(29 * t);
  hand.style.transform = `translate(${x.toFixed(2)}px,${y.toFixed(2)}px) rotate(${r.toFixed(3)}deg) scale(1.018)`;
  hz.style.transform = `translate(${(-(t * 9) % (Wd * .6)).toFixed(1)}px,${(6 * Math.sin(t * .3)).toFixed(1)}px)`;
  sw.style.transform = `translate(${(Wd / 2 - 750 + 420 * Math.sin(t * .21)).toFixed(1)}px,${(Hd * .38 - 750 + 380 * Math.sin(t * .13 + 1)).toFixed(1)}px)`;
}
const wxo = { t: 0 };
tl.fromTo(wxo, { t: 0 }, { t: %TOTAL%, duration: %TOTAL%, ease: "none", onUpdate: () => { drawWx(wxo.t); drawCam(wxo.t); drawCast(wxo.t); } }, 0);
window.__timelines["main"] = tl;
tl.seek(0);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    for n in [int(x) for x in sys.argv[1:]] or [1, 2, 3]:
        render_part(n)
