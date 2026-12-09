"""Render the three vertical Shorts (1080x1920, 30 fps) from work/story.json + narration.

Stylized 2D look in a dark blue / gray / white palette: every shot has 3+ parallax layers drawn at 2x and
downscaled, soft light and glows, moving particles, an eased camera move, 0.35 s crossfades, bold white
captions with yellow highlights, small place/date stamps and a short Human Limits end card.
Outputs work/PartN.mp4, PartN.srt and PartN_sheet.jpg (one frame per shot, for a quick look).
"""
import json, math, os, re, subprocess, pathlib, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

W, H, FPS = 1080, 1920, 30
SS = 2                 # supersample for static art
PAD = 1.22             # layers are bigger than the frame so the camera can move
XF = 0.35              # crossfade seconds
END = 1.8              # end card seconds
G = 0.77               # pulls horizons up so the ground sits in the upper 60% of the frame
WORK = pathlib.Path(os.environ.get("WORK", "work"))
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import music  # noqa: E402

FONT = os.environ.get("CAPTION_FONT", "")


def font(size):
    for f in (FONT, "/usr/share/fonts/truetype/google-fonts/ofl/montserrat/Montserrat[wght].ttf",
              str(ROOT / "assets" / "Montserrat[wght].ttf")):
        if f and os.path.exists(f):
            ft = ImageFont.truetype(f, size)
            try: ft.set_variation_by_name("ExtraBold")
            except Exception: pass
            return ft
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


# ---------------- palette + helpers ----------------
SKY = {  # top, bottom
    "night": ((6, 10, 24), (24, 36, 62)),
    "dusk": ((14, 22, 48), (92, 104, 140)),
    "day": ((40, 66, 104), (150, 172, 198)),
}
JACKETS = [(196, 104, 64), (206, 178, 84), (84, 132, 176), (170, 76, 80), (112, 146, 108)]  # muted, documentary


def ease(p):
    return p * p * (3 - 2 * p)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def gradient(w, h, top, bot):
    t = np.linspace(0, 1, h)[:, None, None]
    g = np.array(top)[None, None] * (1 - t) + np.array(bot)[None, None] * t
    return Image.fromarray(np.repeat(g, w, 1).astype(np.uint8), "RGB").convert("RGBA")


def noise(w, h, rng, scale=6, amt=14):
    small = rng.standard_normal((h // scale + 2, w // scale + 2))
    n = np.array(Image.fromarray(((small - small.min()) / np.ptp(small) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32)
    return (n / 255 - 0.5) * 2 * amt


def textured(layer, rng, amt=12):
    """Adds grain/strokes to the painted (opaque) parts of a layer."""
    a = np.array(layer, np.float32)
    n = noise(layer.width, layer.height, rng, 5, amt) + noise(layer.width, layer.height, rng, 40, amt * .8)
    a[..., :3] = np.clip(a[..., :3] + n[..., None], 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def glow(size, color, alpha=180):
    s = size
    y, x = np.mgrid[-1:1:complex(s), -1:1:complex(s)]
    r = np.sqrt(x * x + y * y)
    a = np.clip(1 - r, 0, 1) ** 2.2 * alpha
    img = np.zeros((s, s, 4), np.uint8); img[..., :3] = color; img[..., 3] = a.astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def beam(w, h, color, alpha=110):
    """A light cone pointing down, fading along its length."""
    y, x = np.mgrid[0:1:complex(h), -1:1:complex(w)]
    spread = 0.08 + y * 0.92
    a = np.clip(1 - np.abs(x) / spread, 0, 1) ** 1.6 * (1 - y) ** 1.3 * alpha
    img = np.zeros((h, w, 4), np.uint8); img[..., :3] = color; img[..., 3] = a.astype(np.uint8)
    return Image.fromarray(img, "RGBA")


def haze(layer, color, amt):
    """Distance: lighter, bluer, hazier."""
    a = np.array(layer, np.float32)
    a[..., :3] = a[..., :3] * (1 - amt) + np.array(color, np.float32) * amt
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def down(img, size):
    return img.resize(size, Image.LANCZOS)


def ridge(rng, w, base, rough, n=14, jag=0.5):
    xs = np.linspace(-0.05, 1.05, n) * w
    ys = base + rng.uniform(-rough, rough, n) * np.array([1 if i % 2 else jag for i in range(n)])
    return list(zip(xs, ys))


# ---------------- backgrounds ----------------
def layers_for(scene, rng):
    """Returns [(RGBA image at layer size, depth)] far -> near; depth 0 = static, 1 = moves with camera."""
    LW, LH = int(W * PAD) * SS, int(H * PAD) * SS
    st, tod = scene.get("setting", "mountain"), scene.get("time", "night")
    if st in ("space",): tod = "night"
    if st in ("cave", "mine"): tod = "night"
    top, bot = SKY.get(tod, SKY["night"])
    hz = mix(bot, (200, 214, 232), .25)
    far = gradient(LW, LH, top, bot)
    d = ImageDraw.Draw(far)
    out = []
    if tod == "night" or st == "space":
        for _ in range(900 if st == "space" else 300):
            x, y, r = rng.uniform(0, LW), rng.uniform(0, LH * (1 if st == "space" else .55)), rng.uniform(1, 4.5)
            c = int(rng.uniform(150, 255)); d.ellipse([x - r, y - r, x + r, y + r], fill=(c, c, min(255, c + 20), 255))
    if tod != "night" or st == "sky":
        for _ in range(7):
            cx, cy = rng.uniform(0, LW), rng.uniform(.05, .45) * LH
            cl = Image.new("RGBA", (LW, LH)); cd = ImageDraw.Draw(cl)
            for k in range(9):
                rx, ry = rng.uniform(160, 420), rng.uniform(60, 140)
                ox, oy = rng.uniform(-500, 500), rng.uniform(-60, 60)
                cd.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=(220, 228, 240, 70))
            far = Image.alpha_composite(far, cl.filter(ImageFilter.GaussianBlur(30)))
    if tod != "day":
        moon = glow(900, (210, 220, 255), 120); far.alpha_composite(moon, (int(LW * .62), int(LH * .08)))
        d = ImageDraw.Draw(far); d.ellipse([LW * .62 + 400, LH * .08 + 400, LW * .62 + 500, LH * .08 + 500], fill=(235, 238, 250, 255))

    def band(base, rough, col, n=14, jag=.5, snow=False):
        L = Image.new("RGBA", (LW, LH)); dd = ImageDraw.Draw(L)
        pts = ridge(rng, LW, base * G * LH, rough * LH, n, jag)
        dd.polygon(pts + [(LW * 1.05, LH), (-LW * .05, LH)], fill=col + (255,))
        if snow:
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                if y0 < y1:
                    dd.polygon([(x0, y0), (x0 + (x1 - x0) * .35, y0 + (y1 - y0) * .35), (x0 - 40, y0 + (y1 - y0) * .45)], fill=(232, 238, 246, 255))
        return textured(L, rng)

    if st in ("mountain", "arctic"):
        rough = .12 if st == "mountain" else .03
        out = [(band(.50, rough, mix(bot, hz, .6), 11, .3, st == "mountain"), .25),
               (band(.62, rough * .8, mix(top, (60, 72, 96), .5), 13, .5, st == "mountain"), .55),
               (band(.78, rough * .4, (26, 32, 46), 9, .7), 1.0)]
        if st == "arctic":
            out[-1] = (band(.80, .01, (200, 210, 225), 7, 1), 1.0)
    elif st == "desert":
        out = [(band(.55, .04, mix(bot, (150, 130, 110), .4), 7, 1), .25),
               (band(.65, .05, (110, 96, 86), 6, 1), .55), (band(.8, .03, (70, 60, 58), 6, 1), 1.0)]
    elif st == "ocean":
        def sea(base, col, amp, depth):
            L = Image.new("RGBA", (LW, LH)); dd = ImageDraw.Draw(L)
            base *= G
            dd.rectangle([0, base * LH, LW, LH], fill=col + (255,))
            for k in range(int(40 * depth)):
                y = rng.uniform(base, 1) * LH; x = rng.uniform(0, LW); l = rng.uniform(60, 260) * depth
                dd.line([(x, y), (x + l, y)], fill=(170, 190, 215, int(90 * depth)), width=int(4 * depth + 2))
            return textured(L, rng, 8)
        out = [(sea(.52, mix(top, (30, 50, 80), .5), 1, .4), .2), (sea(.64, (20, 34, 58), 1, .7), .55), (sea(.82, (12, 22, 40), 1, 1), 1.0)]
    elif st == "jungle":
        def canopy(base, col, rmin, rmax, depth):
            L = Image.new("RGBA", (LW, LH)); dd = ImageDraw.Draw(L); base *= G
            dd.rectangle([0, base * LH, LW, LH], fill=col + (255,))
            for _ in range(int(60 * depth) + 20):
                x = rng.uniform(0, LW); y = base * LH + rng.uniform(-80, 60); r = rng.uniform(rmin, rmax)
                dd.ellipse([x - r, y - r, x + r, y + r], fill=mix(col, (90, 120, 110), rng.uniform(0, .25)) + (255,))
            for _ in range(int(10 * depth)):
                x = rng.uniform(0, LW); dd.rectangle([x, base * LH, x + 22 * depth + 10, LH], fill=mix(col, (0, 0, 0), .3) + (255,))
            return textured(L, rng)
        out = [(canopy(.45, mix(bot, (50, 80, 80), .5), 80, 180, .4), .25), (canopy(.6, (28, 48, 50), 120, 240, .7), .55), (canopy(.84, (14, 26, 28), 160, 320, 1), 1.0)]
    elif st in ("cave", "mine"):
        far = gradient(LW, LH, (4, 6, 12), (16, 20, 30))
        def wall(depth, col, open_):
            L = Image.new("RGBA", (LW, LH), col + (255,)); dd = ImageDraw.Draw(L)
            cx, cy = LW / 2 + rng.uniform(-200, 200), LH * .38
            pts = [(cx + math.cos(a) * open_ * LW * (0.8 + rng.uniform(-.12, .12)), cy + math.sin(a) * open_ * LH * .6 * (0.8 + rng.uniform(-.12, .12)))
                   for a in np.linspace(0, 2 * math.pi, 26)]
            dd.polygon(pts, fill=(0, 0, 0, 0))
            if depth >= .6:  # a floor to stand on
                fl = ridge(rng, LW, .56 * LH, .015 * LH, 9, 1)
                dd.polygon(fl + [(LW * 1.05, LH), (-LW * .05, LH)], fill=mix(col, (60, 64, 76), .4) + (255,))
            if st == "mine":
                for k in range(3):
                    x = cx + (k - 1) * open_ * LW * .6
                    dd.rectangle([x - 30, cy - open_ * LH * .4, x + 30, LH], fill=(60, 48, 36, 255))
                dd.rectangle([cx - open_ * LW, cy - open_ * LH * .45, cx + open_ * LW, cy - open_ * LH * .40], fill=(66, 52, 40, 255))
            return textured(L, rng, 16)
        out = [(wall(.3, (30, 36, 48), .42), .25), (wall(.6, (20, 24, 32), .5), .55), (wall(1, (10, 12, 18), .62), 1.0)]
        far.alpha_composite(beam(int(LW * .5), int(LH * .7), (255, 230, 170), 70), (int(LW * .25), int(LH * .1)))
    elif st == "space":
        L = Image.new("RGBA", (LW, LH)); dd = ImageDraw.Draw(L)
        R = LW * 1.1; cx, cy = LW * .5, LH * 1.35
        dd.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(40, 80, 140, 255))
        L = textured(L, rng, 18)
        atmo = glow(int(R * 2.3), (120, 180, 255), 120)
        far.alpha_composite(atmo, (int(cx - R * 1.15), int(cy - R * 1.15)))
        out = [(L, .3)]
    elif st == "sky":
        out = []
        for depth, a in ((.3, 60), (.6, 90), (1, 120)):
            L = Image.new("RGBA", (LW, LH)); dd = ImageDraw.Draw(L)
            for _ in range(10):
                cx, cy = rng.uniform(0, LW), rng.uniform(.5, 1) * LH
                for k in range(8):
                    rx, ry = rng.uniform(200, 500) * depth + 80, rng.uniform(60, 160) * depth + 40
                    ox, oy = rng.uniform(-400, 400), rng.uniform(-50, 50)
                    dd.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=(220, 226, 238, a))
            out.append((L.filter(ImageFilter.GaussianBlur(20 * depth)), depth))
    else:  # city
        def sky_line(base, col, depth):
            L = Image.new("RGBA", (LW, LH)); dd = ImageDraw.Draw(L); x = 0; base *= G
            while x < LW:
                bw = rng.uniform(120, 300) * (0.6 + depth); bh = rng.uniform(.1, .35) * LH * (1.2 - depth * .5)
                dd.rectangle([x, base * LH - bh, x + bw, LH], fill=col + (255,))
                for wy in np.arange(base * LH - bh + 30, LH, 60):
                    for wx in np.arange(x + 20, x + bw - 20, 50):
                        if rng.random() < .25: dd.rectangle([wx, wy, wx + 18, wy + 26], fill=(250, 220, 150, 200))
                x += bw + rng.uniform(5, 40)
            return textured(L, rng, 8)
        out = [(sky_line(.55, mix(bot, (70, 80, 100), .5), .3), .25), (sky_line(.68, (30, 36, 50), .6), .55), (band(.86, .01, (16, 18, 26), 5, 1), 1.0)]
    # depth haze on everything but the nearest layer
    res = [(down(far, (LW // SS, LH // SS)), 0.08)]
    for i, (L, dpt) in enumerate(out):
        if dpt < 1: L = haze(L, hz, .35 * (1 - dpt))
        res.append((down(L, (LW // SS, LH // SS)), dpt))
    return res


# ---------------- sprites (drawn at 2x) ----------------
def person(jacket, pose="stand", hood=True, lamp=False, pack=True, scale=1.0):
    s = SS * scale
    Wd, Ht = int(220 * s), int(520 * s)
    img = Image.new("RGBA", (Wd, Ht)); d = ImageDraw.Draw(img)
    cx = Wd / 2
    dark = mix(jacket, (0, 0, 0), .45); pants = (46, 52, 66); boot = (24, 24, 28); skin = (214, 178, 150); glove = (40, 40, 46)
    def limb(p0, p1, p2, w, col):
        d.line([p0, p1, p2], fill=col, width=int(w * s), joint="curve")
        for p in (p0, p1, p2): d.ellipse([p[0] - w * s / 2, p[1] - w * s / 2, p[0] + w * s / 2, p[1] + w * s / 2], fill=col)
    hip = (cx, 290 * s); sh = (cx, 150 * s)
    if pose == "sit":
        limb((cx - 20 * s, hip[1]), (cx + 50 * s, 250 * s), (cx + 40 * s, 360 * s), 42, pants)
        limb((cx + 15 * s, hip[1]), (cx + 80 * s, 250 * s), (cx + 75 * s, 360 * s), 42, pants)
        d.ellipse([cx + 20 * s, 345 * s, cx + 100 * s, 380 * s], fill=boot)
    else:
        sw = 30 if pose == "walk" else 6
        limb((cx - 18 * s, hip[1]), (cx - 18 * s - sw * s, 390 * s), (cx - 20 * s - sw * s * .6, 480 * s), 40, pants)
        limb((cx + 18 * s, hip[1]), (cx + 18 * s + sw * s, 390 * s), (cx + 22 * s + sw * s * .4, 480 * s), 40, pants)
        d.ellipse([cx - 60 * s - sw * s * .6, 465 * s, cx + 0 * s - sw * s * .6, 500 * s], fill=boot)
        d.ellipse([cx + 0 * s + sw * s * .4, 465 * s, cx + 60 * s + sw * s * .4, 500 * s], fill=boot)
    if pack: d.rounded_rectangle([cx - 85 * s, 150 * s, cx - 10 * s, 300 * s], 20 * s, fill=(60, 66, 80))
    d.rounded_rectangle([cx - 62 * s, 140 * s, cx + 62 * s, 310 * s], 40 * s, fill=jacket)
    d.line([(cx, 150 * s), (cx, 300 * s)], fill=dark, width=int(5 * s))
    arm = {"stand": ((cx - 60 * s, 270 * s), (cx - 66 * s, 330 * s)), "walk": ((cx - 80 * s, 240 * s), (cx - 70 * s, 300 * s)),
           "sit": ((cx + 30 * s, 250 * s), (cx + 60 * s, 270 * s)), "reach": ((cx + 60 * s, 90 * s), (cx + 70 * s, 20 * s))}[pose if pose in ("stand", "walk", "sit", "reach") else "stand"]
    limb((cx - 50 * s, 165 * s), *arm, 34, dark)
    limb((cx + 50 * s, 165 * s), (cx + 66 * s, 240 * s), (cx + 58 * s, 310 * s), 34, jacket)
    for p in (arm[1], (cx + 58 * s, 310 * s)): d.ellipse([p[0] - 20 * s, p[1] - 20 * s, p[0] + 20 * s, p[1] + 20 * s], fill=glove)
    d.ellipse([cx - 42 * s, 50 * s, cx + 42 * s, 142 * s], fill=skin)
    if hood: d.chord([cx - 54 * s, 36 * s, cx + 54 * s, 150 * s], 180, 360, fill=dark); d.rectangle([cx - 54 * s, 92 * s, cx - 38 * s, 140 * s], fill=dark)
    else: d.chord([cx - 44 * s, 44 * s, cx + 44 * s, 120 * s], 180, 360, fill=(50, 40, 36))
    if lamp: d.ellipse([cx + 18 * s, 66 * s, cx + 42 * s, 90 * s], fill=(255, 240, 200))
    # rim light from upper right
    a = np.array(img); al = a[..., 3] > 0
    edge = al & ~np.roll(al, -int(6 * s), 1)
    a[edge, :3] = np.clip(a[edge, :3].astype(int) + 70, 0, 255)
    return Image.fromarray(a)


def vehicle(kind, rng):
    s = SS
    if kind in ("raft", "boat"):
        img = Image.new("RGBA", (int(700 * s), int(420 * s))); d = ImageDraw.Draw(img)
        p = person(JACKETS[0], "sit", hood=False, pack=False, scale=.8)
        img.alpha_composite(p, (int(250 * s), int(0 * s)))
        if kind == "raft":
            d.rounded_rectangle([40 * s, 260 * s, 660 * s, 380 * s], 60 * s, fill=(222, 160, 50))
            d.rounded_rectangle([60 * s, 270 * s, 640 * s, 300 * s], 20 * s, fill=(245, 196, 90))
            d.polygon([(200 * s, 270 * s), (350 * s, 130 * s), (500 * s, 270 * s)], fill=(200, 120, 40))
        else:
            d.polygon([(10 * s, 260 * s), (690 * s, 260 * s), (600 * s, 390 * s), (90 * s, 390 * s)], fill=(180, 186, 196))
            d.rectangle([10 * s, 260 * s, 690 * s, 280 * s], fill=(230, 232, 238))
        return img
    if kind == "plane":
        img = Image.new("RGBA", (int(900 * s), int(360 * s))); d = ImageDraw.Draw(img)
        d.rounded_rectangle([60 * s, 140 * s, 840 * s, 230 * s], 45 * s, fill=(206, 212, 222))
        d.polygon([(380 * s, 180 * s), (560 * s, 180 * s), (420 * s, 340 * s), (330 * s, 340 * s)], fill=(170, 178, 190))
        d.polygon([(380 * s, 180 * s), (560 * s, 180 * s), (440 * s, 30 * s), (360 * s, 30 * s)], fill=(186, 192, 204))
        d.polygon([(60 * s, 150 * s), (150 * s, 150 * s), (90 * s, 40 * s), (40 * s, 40 * s)], fill=(186, 192, 204))
        for k in range(14): d.ellipse([(220 + k * 40) * s, 165 * s, (240 + k * 40) * s, 185 * s], fill=(60, 80, 110))
        return img
    # capsule
    img = Image.new("RGBA", (int(560 * s), int(560 * s))); d = ImageDraw.Draw(img)
    d.polygon([(280 * s, 40 * s), (480 * s, 420 * s), (80 * s, 420 * s)], fill=(200, 204, 212))
    d.rectangle([110 * s, 420 * s, 450 * s, 520 * s], fill=(160, 166, 178))
    d.ellipse([240 * s, 200 * s, 320 * s, 280 * s], fill=(40, 60, 90))
    return img


def subject_sprite(scene, rng):
    sub = scene.get("subject", "figure")
    lamp = scene.get("setting") in ("cave", "mine")
    if sub == "figure":
        return [(person(JACKETS[0], rng.choice(["stand", "walk"]), lamp=lamp), .5, .64)]
    if sub == "two_figures":
        return [(person(JACKETS[0], "walk", lamp=lamp), .38, .64), (person(JACKETS[1], "stand", lamp=lamp, scale=.92), .64, .655)]
    if sub == "group":
        out = []
        for i in range(5):
            out.append((person(JACKETS[i % 5], rng.choice(["stand", "sit", "walk"]), lamp=lamp, hood=i % 2 == 0, scale=rng.uniform(.75, .95)),
                        .18 + i * .16 + rng.uniform(-.03, .03), .64 + rng.uniform(-.01, .02)))
        return out
    if sub in ("raft", "boat"):
        return [(vehicle(sub, rng), .5, .63)]
    if sub == "plane":
        return [(vehicle("plane", rng), .5, .35)]
    if sub == "capsule":
        return [(vehicle("capsule", rng), .5, .42)]
    return []


# ---------------- close-ups (full frame, drawn each frame) ----------------
def closeup(kind, scene, p, t, rng_seed):
    img = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(img)
    cx, cy = W // 2, int(H * .36)
    if kind == "gauge":
        R = 300
        img.alpha_composite(glow(900, (120, 170, 255), 70), (cx - 450, cy - 450))
        d.ellipse([cx - R - 30, cy - R - 30, cx + R + 30, cy + R + 30], fill=(60, 66, 80))
        d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(226, 230, 236))
        for k in range(11):
            a = math.radians(225 - k * 27); r0 = R - 20; r1 = R - (60 if k % 5 == 0 else 40)
            d.line([(cx + r0 * math.cos(a), cy - r0 * math.sin(a)), (cx + r1 * math.cos(a), cy - r1 * math.sin(a))], fill=(30, 34, 44), width=10)
        d.arc([cx - R + 30, cy - R + 30, cx + R - 30, cy + R - 30], -45, 0, fill=(220, 70, 60), width=26)
        a = math.radians(200 - 210 * ease(min(1, p * 1.2)) + 3 * math.sin(t * 9))
        d.line([(cx, cy), (cx + (R - 70) * math.cos(a), cy - (R - 70) * math.sin(a))], fill=(200, 40, 40), width=16)
        d.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], fill=(30, 30, 36))
    elif kind == "calendar":
        txt = scene.get("stamp") or scene.get("_last_stamp") or ""
        img.alpha_composite(glow(1000, (255, 230, 180), 60), (cx - 500, cy - 500))
        d.rounded_rectangle([cx - 320, cy - 340, cx + 320, cy + 340], 30, fill=(236, 236, 232))
        d.rounded_rectangle([cx - 320, cy - 340, cx + 320, cy - 200], 30, fill=(180, 50, 50)); d.rectangle([cx - 320, cy - 230, cx + 320, cy - 200], fill=(180, 50, 50))
        parts = txt.split(",")
        big = re.findall(r"\b\d{1,2}\b", txt)
        d.text((cx, cy + 40), big[0] if big else (parts[0].strip()[:3].upper() or "DAY"), font=font(300 if big else 160), fill=(30, 32, 40), anchor="mm")
        d.text((cx, cy - 270), (parts[-1].strip() if parts else "")[:22].upper(), font=font(64), fill=(250, 250, 250), anchor="mm")
        for k in range(2): d.ellipse([cx - 200 + k * 360, cy - 370, cx - 160 + k * 360, cy - 320], fill=(60, 60, 66))
    elif kind == "map":
        rng = np.random.default_rng(rng_seed)
        n = noise(900, 1100, rng, 160, 60) + noise(900, 1100, rng, 30, 10)
        land = n > -8
        a = np.zeros((1100, 900, 4), np.uint8)
        a[..., :3] = np.where(land[..., None], np.clip(np.stack([70 + n, 84 + n, 96 + n], -1), 0, 255), [18, 34, 60])
        a[..., 3] = 255
        m = Image.fromarray(a)
        dm = ImageDraw.Draw(m)
        for gx in range(0, 900, 100): dm.line([(gx, 0), (gx, 1100)], fill=(120, 140, 170, 60), width=2)
        for gy in range(0, 1100, 100): dm.line([(0, gy), (900, gy)], fill=(120, 140, 170, 60), width=2)
        pts = [(150 + i * 120 + rng.uniform(-40, 40), 850 - i * 120 + rng.uniform(-60, 60)) for i in range(6)]
        k = ease(min(1, p * 1.4)) * (len(pts) - 1)
        i0 = int(k); fr = k - i0
        drawn = pts[:i0 + 1] + ([(pts[i0][0] + (pts[i0 + 1][0] - pts[i0][0]) * fr, pts[i0][1] + (pts[i0 + 1][1] - pts[i0][1]) * fr)] if i0 + 1 < len(pts) else [])
        gl = Image.new("RGBA", m.size); dg = ImageDraw.Draw(gl)
        if len(drawn) > 1: dg.line(drawn, fill=(255, 210, 90, 255), width=26, joint="curve")
        m.alpha_composite(gl.filter(ImageFilter.GaussianBlur(14)))
        if len(drawn) > 1: dm = ImageDraw.Draw(m); dm.line(drawn, fill=(255, 236, 170, 255), width=8, joint="curve")
        ex, ey = drawn[-1]; pr = 22 + 10 * math.sin(t * 6)
        dm = ImageDraw.Draw(m); dm.ellipse([ex - pr, ey - pr, ex + pr, ey + pr], outline=(255, 120, 90, 255), width=6)
        mask = Image.new("L", m.size, 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, 900, 1100], 40, fill=255)
        img.paste(m, (cx - 450, cy - 560), mask)
    elif kind == "cross_section":
        img.alpha_composite(cross_section(scene, p, t, rng_seed))
    elif kind in ("lamp_face", "rope_hands", "radio"):
        if kind == "lamp_face":
            pr = person(JACKETS[0], "stand", lamp=True, scale=2.6)
            pr = pr.crop((0, 0, pr.width, int(pr.height * .42)))
            pr = down(pr, (pr.width // SS, pr.height // SS))
            img.alpha_composite(beam(900, 1100, (255, 236, 190), int(90 + 20 * math.sin(t * 7))), (cx - 200, cy - 200))
            img.alpha_composite(pr, (cx - pr.width // 2 - 60, cy - pr.height // 2))
            img.alpha_composite(glow(160, (255, 240, 200), 255), (cx + 40, cy - 330))
        elif kind == "rope_hands":
            d.line([(0, cy - 400), (W, cy + 300)], fill=(200, 176, 120), width=46)
            for k in range(30): x = k * 40; d.line([(x, cy - 400 + x * 700 / W - 20), (x + 20, cy - 400 + x * 700 / W + 20)], fill=(150, 126, 80), width=6)
            for hx in (cx - 220, cx + 160):
                hy = cy - 400 + hx * 700 / W + 6 * math.sin(t * 3 + hx)
                d.rounded_rectangle([hx - 90, hy - 70, hx + 90, hy + 70], 50, fill=(44, 44, 52))
                d.rounded_rectangle([hx - 70, hy + 50, hx + 70, hy + 260], 40, fill=JACKETS[0])
        else:
            img.alpha_composite(glow(700, (140, 200, 255), 90), (cx - 350, cy - 350))
            d.rounded_rectangle([cx - 200, cy - 260, cx + 200, cy + 280], 40, fill=(56, 60, 70))
            d.rectangle([cx + 120, cy - 460, cx + 150, cy - 250], fill=(40, 42, 50))
            d.rounded_rectangle([cx - 150, cy - 200, cx + 150, cy - 40], 16, fill=(30, 70, 60))
            pts = [(cx - 140 + i * 7, cy - 120 + 50 * math.sin(i * .5 + t * 12) * math.sin(i * .11)) for i in range(41)]
            d.line(pts, fill=(140, 255, 200), width=5)
            for k in range(6): d.ellipse([cx - 150 + k * 55, cy + 40, cx - 110 + k * 55, cy + 80], fill=(30, 30, 36))
    return img


# ---------------- shots ----------------
class Shot:
    def __init__(self, scene, t0, t1, seed, variant):
        self.scene, self.t0, self.t1 = scene, t0, t1
        rng = np.random.default_rng(seed)
        self.rng_seed = seed
        self.layers = layers_for(scene, rng)
        self.close = scene.get("subject") in ("lamp_face", "gauge", "calendar", "map", "rope_hands", "radio", "cross_section")
        shot = scene.get("shot", "medium")
        if variant: shot = {"wide": "medium", "medium": "close", "close": "medium"}.get(shot, "medium")
        self.zoom = {"wide": (1.0, 1.06), "medium": (1.08, 1.16), "close": (1.18, 1.3)}.get(shot, (1.05, 1.12))
        if rng.random() < .35: self.zoom = self.zoom[::-1]          # pull-out sometimes
        self.pan = rng.uniform(-.06, .06, 2)
        self.sprites = []
        if not self.close:
            sc = {"wide": .55, "medium": .8, "close": 1.15}.get(shot, .8)
            for spr, x, y in subject_sprite(scene, rng):
                spr = down(spr, (max(1, int(spr.width / SS * sc)), max(1, int(spr.height / SS * sc))))
                self.sprites.append((spr, x, y, rng.uniform(0, 6)))
        else:
            if self.layers: self.layers = [(L.filter(ImageFilter.GaussianBlur(10)), dp) for L, dp in self.layers]
        self.weather = scene.get("weather", "clear")
        if scene.get("setting") == "space": self.weather = "stars"
        n = {"snow": 220, "rain": 260, "dust": 90, "bubbles": 70, "stars": 0, "clear": 18}.get(self.weather, 18)
        self.parts = rng.uniform(0, 1, (n, 4))
        self.stamp = (scene.get("stamp") or "").strip() if not variant else ""

    def frame(self, t):
        p = ease(min(1, max(0, (t - self.t0) / max(.1, self.t1 - self.t0))))
        z = self.zoom[0] + (self.zoom[1] - self.zoom[0]) * p
        canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        for L, dpt in self.layers:
            zz = 1 + (z - 1) * dpt
            cw, ch = W * PAD / (zz * PAD) * 1.0, H * PAD / (zz * PAD)
            cw, ch = L.width / (PAD * zz) * 1.0, L.height / (PAD * zz)
            ox = (L.width - cw) / 2 + self.pan[0] * (p - .5) * L.width * dpt
            oy = (L.height - ch) / 2 + self.pan[1] * (p - .5) * L.height * dpt * .5
            canvas.alpha_composite(L.resize((W, H), Image.BILINEAR, box=(ox, oy, ox + cw, oy + ch)))
        if self.close:
            canvas.alpha_composite(Image.new("RGBA", (W, H), (6, 10, 20, 120)))
            canvas.alpha_composite(closeup(self.scene["subject"], self.scene, p, t, self.rng_seed))
        for spr, x, y, ph in self.sprites:
            bob = math.sin(t * 1.6 + ph) * 4
            drift = (p - .5) * 40
            px = int(W * x - spr.width / 2 + drift - self.pan[0] * (p - .5) * W)
            py = int(H * y - spr.height + bob)
            sh = Image.new("RGBA", (spr.width, 60)); ImageDraw.Draw(sh).ellipse([10, 10, spr.width - 10, 50], fill=(0, 0, 0, 120))
            canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)), (px, py + spr.height - 36))
            canvas.alpha_composite(spr, (px, py))
            if self.scene.get("setting") in ("cave", "mine") and spr.height > 200:
                canvas.alpha_composite(glow(260, (255, 236, 190), int(150 + 30 * math.sin(t * 8 + ph))), (px + spr.width // 2 - 110, py - 70))
        d = ImageDraw.Draw(canvas)
        for x, y, s, v in self.parts:
            if self.weather == "snow":
                yy = (y + t * (.04 + v * .05)) % 1; xx = (x + .02 * math.sin(t + v * 9)) % 1; r = 2 + s * 5
                d.ellipse([xx * W - r, yy * H - r, xx * W + r, yy * H + r], fill=(240, 244, 250, int(120 + 120 * s)))
            elif self.weather == "rain":
                yy = (y + t * (.9 + v * .5)) % 1; xx = x * W
                d.line([(xx, yy * H), (xx - 8, yy * H + 50 + 30 * s)], fill=(190, 205, 225, 110), width=2)
            elif self.weather == "bubbles":
                yy = (y - t * (.05 + v * .05)) % 1; r = 4 + s * 12
                d.ellipse([x * W - r, yy * H - r, x * W + r, yy * H + r], outline=(200, 230, 255, 140), width=2)
            else:  # drifting dust motes
                yy = (y + t * .01 * (v - .5)) % 1; xx = (x + t * .012 * (s + .2)) % 1; r = 1.5 + s * 2.5
                d.ellipse([xx * W - r, yy * H - r, xx * W + r, yy * H + r], fill=(230, 230, 240, int(30 + 50 * v)))
        return canvas


VIG = None


def vignette():
    global VIG
    if VIG is None:
        y, x = np.mgrid[-1:1:complex(H), -1:1:complex(W)]
        a = np.clip((np.sqrt(x * x * 1.2 + y * y * .8) - .55) / .7, 0, 1) ** 1.5 * 200
        v = np.zeros((H, W, 4), np.uint8); v[..., 3] = a.astype(np.uint8)
        VIG = Image.fromarray(v)
    return VIG


# ---------------- captions ----------------
def chunks(beats):
    """Caption chunks of 2-4 words, timed in proportion to characters inside each beat."""
    out = []
    for b in beats:
        ws = b["text"].split(); dur = b["end"] - b["start"]; tot = sum(len(w) + 1 for w in ws)
        groups, cur = [], []
        for w in ws:
            cur.append(w)
            if len(cur) >= 4 or (len(cur) >= 2 and re.search(r"[.,!?;:]$", w)): groups.append(cur); cur = []
        if cur:
            if groups and len(cur) == 1: groups[-1] += cur
            else: groups.append(cur)
        t = b["start"]
        for g in groups:
            d = dur * sum(len(w) + 1 for w in g) / tot
            out.append({"start": t, "end": t + d, "words": g}); t += d
    return out


KEY = re.compile(r"\d|^[A-Z][a-z]+$")


def caption_img(words):
    f = font(92)
    hi = [bool(KEY.search(w.strip(".,!?;:\"'"))) and i > 0 or bool(re.search(r"\d", w)) for i, w in enumerate(words)]
    if not any(hi): hi[max(range(len(words)), key=lambda i: len(words[i]))] = True
    lines, cur = [], []
    for w, h in zip(words, hi):
        test = " ".join(x for x, _ in cur + [(w, h)])
        if cur and f.getlength(test.upper()) > 880: lines.append(cur); cur = []
        cur.append((w, h))
    lines.append(cur)
    img = Image.new("RGBA", (960, 116 * len(lines) + 60)); d = ImageDraw.Draw(img)
    sh = Image.new("RGBA", img.size); ds = ImageDraw.Draw(sh)
    for li, line in enumerate(lines):
        total = f.getlength(" ".join(w for w, _ in line).upper()); x = 480 - total / 2; y = 30 + li * 116
        for w, _ in line:
            ds.text((x + 4, y + 8), w.upper(), font=f, fill=(0, 0, 0, 230)); x += f.getlength(w.upper() + " ")
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    for li, line in enumerate(lines):
        total = f.getlength(" ".join(w for w, _ in line).upper()); x = 480 - total / 2; y = 30 + li * 116
        for w, h in line:
            s = w.upper()
            d.text((x, y), s, font=f, fill=(255, 214, 64) if h else (255, 255, 255), stroke_width=3, stroke_fill=(10, 10, 14))
            x += f.getlength(s + " ")
    return img


def srt(chs, path):
    def ts(x):
        ms = int(round(x * 1000)); return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    path.write_text("\n".join(f"{i + 1}\n{ts(c['start'])} --> {ts(c['end'])}\n{' '.join(c['words'])}\n" for i, c in enumerate(chs)))


# ---------------- part ----------------
def end_card(t):
    img = gradient(W, H, (6, 10, 24), (20, 30, 52)); d = ImageDraw.Draw(img)
    img.alpha_composite(glow(1000, (120, 160, 230), 60), (W // 2 - 500, int(H * .38) - 500))
    a = min(1, t / .3)
    d.text((W // 2, int(H * .38)), "HUMAN LIMITS", font=font(110), fill=(255, 255, 255, int(255 * a)), anchor="mm")
    d.text((W // 2, int(H * .38) + 110), "True stories. Follow for more.", font=font(46), fill=(200, 210, 228, int(255 * a)), anchor="mm")
    return img


def mono(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",):
        if os.path.exists(f): return ImageFont.truetype(f, size)
    return font(size)


def part_badge(n):
    f = mono(30); txt = f"PART {n} / 3"
    img = Image.new("RGBA", (int(f.getlength(txt)) + 40, 56)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([1, 1, img.width - 2, 54], 10, fill=(8, 10, 16, 170), outline=(255, 205, 64, 255), width=3)
    d.text((20, 10), txt, font=f, fill=(255, 220, 110))
    return img


_HUD = {}


def hud_panel(h, start, dt_):
    """Glassy data panel: LABEL / big number counting up / sub line (e.g. DEPTH 886 FT = 270 M)."""
    v = h.get("value")
    if isinstance(v, (int, float)) and start is not None:
        k = ease(min(1, dt_ / 1.4)); cur = start + (v - start) * k
        val = f"{cur:,.0f}" if abs(v) >= 10 or float(v).is_integer() else f"{cur:.1f}"
    else:
        val = str(v if v is not None else "")
    key = (h.get("label"), val, h.get("unit"), h.get("sub"))
    if key in _HUD: return _HUD[key]
    fl, fv, fs = mono(26), font(84), mono(26)
    unit = (" " + h["unit"]) if h.get("unit") else ""
    w = int(max(fl.getlength(str(h.get("label", "")).upper()), fv.getlength(val) + font(48).getlength(unit), fs.getlength(str(h.get("sub", ""))))) + 56
    img = Image.new("RGBA", (w, 190 if h.get("sub") else 150)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([1, 1, w - 2, img.height - 2], 14, fill=(10, 16, 28, 175), outline=(140, 190, 255, 110), width=2)
    d.text((26, 16), str(h.get("label", "")).upper(), font=fl, fill=(150, 196, 255))
    d.text((24, 44), val, font=fv, fill=(255, 255, 255))
    if unit: d.text((30 + fv.getlength(val), 74), unit.strip(), font=font(48), fill=(255, 255, 255))
    if h.get("sub"): d.text((26, 146), str(h["sub"]), font=fs, fill=(190, 200, 215))
    if len(_HUD) > 400: _HUD.clear()
    _HUD[key] = img
    return img


_TAG = {}


def tag_img(txt):
    if txt in _TAG: return _TAG[txt]
    f = mono(30); txt2 = txt.upper()[:40]
    img = Image.new("RGBA", (int(f.getlength(txt2)) + 36, 54)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, img.width - 1, 53], 6, fill=(255, 196, 40, 235))
    d.text((18, 10), txt2, font=f, fill=(14, 14, 18))
    _TAG[txt] = img
    return img


def _grain():
    rng = np.random.default_rng(3); out = []
    for _ in range(6):
        g = rng.normal(0, 1, (H // 2, W // 2))
        a = np.zeros((H // 2, W // 2, 4), np.uint8)
        a[..., :3] = np.where(g[..., None] > 0, 255, 0); a[..., 3] = np.clip(np.abs(g) * 9, 0, 22).astype(np.uint8)
        out.append(Image.fromarray(a).resize((W, H), Image.NEAREST))
    return out


GRAIN = _grain()


def cross_section(scene, p, t, seed, marker=True, info=None):
    """Cut-away diagram: surface and sky on top, a shaft or water column going down, a dashed depth line
    and a glowing marker that descends with the narration (the early videos' signature shot)."""
    rng = np.random.default_rng(seed)
    st = scene.get("setting", "cave")
    img = gradient(W, H, (18, 24, 38), (6, 8, 14)); d = ImageDraw.Draw(img)
    top = int(H * .30)
    sky = gradient(W, top, (70, 92, 124), (190, 160, 130)); img.alpha_composite(sky, (0, 0))
    ground = Image.new("RGBA", (W, H - top), (78, 66, 56, 255))
    ground = textured(ground, rng, 22); img.alpha_composite(ground, (0, top))
    d = ImageDraw.Draw(img)
    for _ in range(14):  # strata lines
        y = top + rng.uniform(30, H - top); d.line([(0, y), (W, y + rng.uniform(-30, 30))], fill=(60, 50, 42, 120), width=3)
    cx = W / 2 + rng.uniform(-60, 60); pts_l, pts_r = [], []
    for k in range(13):
        y = top - 6 + k * (H - top) / 12
        wdt = 120 + 160 * math.sin(k / 12 * math.pi) + rng.uniform(-30, 30)
        pts_l.append((cx - wdt + rng.uniform(-20, 20), y)); pts_r.append((cx + wdt + rng.uniform(-20, 20), y))
    poly = pts_l + pts_r[::-1]
    water = st in ("ocean", "cave")
    fill = gradient(W, H, (40, 120, 170), (6, 26, 48)) if water else gradient(W, H, (40, 40, 46), (10, 10, 14))
    mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).polygon(poly, fill=255); mask = mask.filter(ImageFilter.GaussianBlur(3))
    img.paste(fill, (0, 0), mask)
    img.alpha_composite(beam(500, H - top, (200, 230, 255), 60), (int(cx - 250), top))
    d = ImageDraw.Draw(img)
    d.line(pts_l, fill=(24, 20, 16, 255), width=8, joint="curve"); d.line(pts_r, fill=(24, 20, 16, 255), width=8, joint="curve")
    if water: d.line([(pts_l[0][0], top + 4), (pts_r[0][0], top + 4)], fill=(170, 220, 255, 220), width=5)
    # surface details
    for x in range(0, W, 90):
        if abs(x - cx) > 220: d.ellipse([x, top - 28, x + 70, top + 4], fill=(56, 74, 52, 255))
    # dashed depth line with ticks
    lx = cx + 10
    if info is not None: info.update(x=lx, top=top, bottom=H - 120, water=water)
    if not marker: return img
    for y in range(top, H - 40, 36): d.line([(lx, y), (lx, y + 18)], fill=(255, 255, 255, 200), width=4)
    my = top + (H - top - 120) * ease(min(1, p * 1.1))
    img.alpha_composite(glow(160, (255, 230, 150), 255), (int(lx - 80), int(my - 80)))
    d.ellipse([lx - 12, my - 12, lx + 12, my + 12], fill=(255, 245, 210))
    for k in range(10):  # bubbles rising from the marker
        if water:
            by = my - ((t * 120 + k * 60) % 400); bx = lx + 18 * math.sin(t * 2 + k)
            d.ellipse([bx - 5, by - 5, bx + 5, by + 5], outline=(220, 240, 255, 180), width=2)
    return img


def mix_audio(n, tmp, total):
    """Voice + synthesized music bed, mixed as approved, muxed onto the silent video tmp."""
    import soundfile as sf
    mus = WORK / f"Part{n}_music.wav"; sf.write(mus, music.make(total + 3, seed=n), music.SR)
    out_tmp = WORK / f"Part{n}.tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-i", str(WORK / f"Part{n}_narration.wav"), "-i", str(mus), "-filter_complex",
                    f"[1:a]apad,atrim=0:{total:.3f},asplit=2[v][key];"
                    "[2:a]highpass=f=60,equalizer=f=250:t=q:w=0.7:g=-6,equalizer=f=500:t=q:w=0.7:g=-6,equalizer=f=1000:t=q:w=0.7:g=-6,"
                    "equalizer=f=2200:t=q:w=0.7:g=-6,lowpass=f=4000,volume=0.58[m];"
                    "[m][key]sidechaincompress=threshold=0.02:ratio=3:attack=15:release=600[md];"
                    f"[v][md]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5,atrim=0:{total:.3f}[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", str(out_tmp)], check=True)
    return out_tmp


def render_part(n):
    story = json.loads((WORK / "story.json").read_text())
    part = next(p for p in story["parts"] if p["part"] == n)
    timing = json.loads((WORK / f"Part{n}_beats.json").read_text())
    beats = timing["beats"]; voice_len = timing["duration"]
    total = voice_len + 0.5 + END
    # shots: a new composition every 3-5 s
    shots, seed = [], n * 1000
    last = ""
    for i, (b, bt) in enumerate(zip(part["beats"], beats)):
        if (b.get("scene") or {}).get("stamp"): last = b["scene"]["stamp"]
        b.setdefault("scene", {})["_last_stamp"] = last
        t0 = 0 if i == 0 else bt["start"] - 0.2
        t1 = beats[i + 1]["start"] - 0.2 if i + 1 < len(beats) else voice_len + 0.5
        k = max(1, round((t1 - t0) / 4.2))
        for j in range(k):
            seed += 1
            shots.append(Shot(b.get("scene", {}), t0 + (t1 - t0) * j / k, t0 + (t1 - t0) * (j + 1) / k, seed, j % 2 == 1))
    chs = chunks(beats); srt(chs, WORK / f"Part{n}.srt")
    # data panel (HUD) per beat, counting from the previous value with the same label
    huds, prev = [], {}
    for b, bt in zip(part["beats"], beats):
        h = b.get("hud") or (huds[-1][2] if huds else None)
        if h and isinstance(h.get("value"), (int, float)):
            start = prev.get(h.get("label"), 0 if not huds else h["value"])
            huds.append((bt["start"], start, h)); prev[h.get("label")] = h["value"]
        else:
            huds.append((bt["start"], None, h))
    tags = [(bt["start"], b.get("tag", "")) for b, bt in zip(part["beats"], beats)]
    badge = part_badge(n)
    cap_cache = {}
    fontst = font(36)
    tmp = WORK / f"Part{n}.video.tmp.mp4"
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-tune", "animation", "-x264-params", "aq-mode=3",
                            "-b:v", os.environ.get("VBITRATE", "3600k"), "-maxrate", "4500k", "-bufsize", "7200k", "-pix_fmt", "yuv420p",
                            "-r", str(FPS), str(tmp)], stdin=subprocess.PIPE)
    sheet = []
    nf = int(total * FPS)
    for fi in range(nf):
        t = fi / FPS
        if t >= voice_len + 0.5:
            fr = end_card(t - voice_len - 0.5)
        else:
            si = max(i for i, s in enumerate(shots) if s.t0 <= t or i == 0)
            sh = shots[si]; fr = sh.frame(t)
            nxt = shots[si + 1] if si + 1 < len(shots) else None
            if nxt and t > nxt.t0 - XF:  # crossfade into the next shot
                fr = Image.blend(fr, nxt.frame(t), (t - (nxt.t0 - XF)) / XF)
            if abs(t - (sh.t0 + sh.t1) / 2) < .5 / FPS: sheet.append(fr.convert("RGB").resize((270, 480)))
            fr.alpha_composite(vignette())
            fr.alpha_composite(GRAIN[fi % len(GRAIN)])
            fr.alpha_composite(badge, (56, 120))
            hi = max([i for i, h in enumerate(huds) if h[0] <= t] or [0])
            if huds and huds[hi][2]:
                fr.alpha_composite(hud_panel(huds[hi][2], huds[hi][1], t - huds[hi][0]), (56, 196))
            ti = max([i for i, x in enumerate(tags) if x[0] <= t] or [0])
            if tags and tags[ti][1] and t - tags[ti][0] < 3.5:
                tg = tag_img(tags[ti][1]).copy(); a = min(1, (t - tags[ti][0]) / .25, (3.5 - (t - tags[ti][0])) / .3)
                tg.putalpha(tg.getchannel("A").point(lambda v: int(v * a)))
                fr.alpha_composite(tg, (int(W / 2 - tg.width / 2), 330))
            d = ImageDraw.Draw(fr)
            if sh.stamp and t - sh.t0 < 2.8:
                a = int(255 * min(1, (t - sh.t0) / .3, (2.8 - (t - sh.t0)) / .3))
                y0 = 1560
                d.rectangle([60, y0, 66, y0 + 46], fill=(255, 205, 64, a))
                d.text((80, y0 + 2), sh.stamp.upper(), font=fontst, fill=(236, 240, 248, a))
            c = next((c for c in chs if c["start"] <= t < c["end"] + .05), None)
            if c:
                key = id(c)
                if key not in cap_cache: cap_cache = {key: caption_img(c["words"])}
                ci = cap_cache[key]
                sc = .9 + .1 * min(1, (t - c["start"]) / .12)
                cim = ci.resize((int(ci.width * sc), int(ci.height * sc)), Image.BILINEAR) if sc < 1 else ci
                fr.alpha_composite(cim, (int(W / 2 - cim.width / 2), int(1290 - cim.height / 2)))
        enc.stdin.write(fr.convert("RGB").tobytes())
    enc.stdin.close(); assert enc.wait() == 0, "video encode failed"
    if sheet:
        cols = 6; rows = math.ceil(len(sheet) / cols); cs = Image.new("RGB", (270 * cols, 480 * rows))
        for i, s in enumerate(sheet): cs.paste(s, (i % cols * 270, i // cols * 480))
        cs.save(WORK / f"Part{n}_sheet.jpg", quality=80)
    out_tmp = mix_audio(n, tmp, total)
    out = WORK / f"Part{n}.mp4"; out_tmp.rename(out); tmp.unlink()
    mb = out.stat().st_size / 1e6
    print(f"Part{n}.mp4 {total:.1f}s {mb:.1f} MB")
    return n, mb


if __name__ == "__main__":
    parts = [int(x) for x in sys.argv[1:]] or [1, 2, 3]
    with Pool(min(3, len(parts))) as pool:
        res = pool.map(render_part, parts)
    big = [n for n, mb in res if mb > 30]
    if big:  # over 30 MB: re-encode those at a lower bitrate
        os.environ["VBITRATE"] = "2800k"
        for n in big: render_part(n)
