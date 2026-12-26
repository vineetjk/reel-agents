"""A small sample picture for each built-in style, drawn here so /styles and the setup page can show how a look feels before any video is made in it.
Every sample shows the same little scene (a hill temple, the sun, a person and a lamp) so the styles are easy to compare. They are sketches of the look,
not frames from the studio; once a video is made in a style, a still from that video is shown instead (see styles.preview)."""
import math, random
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
from . import core

W, H = 600, 800
VERSION = 1  # raise to redraw the cached samples after changing this file
FONTS = core.ROOT / "studio/kit/fonts"


def font(size, text="A", weight=800):
    kn = any("\u0c80" <= ch <= "\u0cff" for ch in str(text))
    f = FONTS / f"baloo-tamma-2-{'kannada' if kn else 'latin'}-{weight}-normal.woff2"
    try: return ImageFont.truetype(str(f), size)
    except OSError: return ImageFont.load_default(size)


# ---- the shared scene, in 0..1 coordinates ----
GROUND = 0.70
HILL = [(0.0, GROUND), (0.18, 0.58), (0.42, 0.50), (0.62, 0.46), (0.85, 0.53), (1.0, 0.60), (1.0, GROUND)]
SUN = (0.24, 0.22, 0.09)
TEMPLE = [  # gopura tiers from the bottom: (centre x, bottom y, width, height)
    (0.66, 0.50, 0.26, 0.07), (0.66, 0.43, 0.21, 0.06), (0.66, 0.37, 0.16, 0.055), (0.66, 0.315, 0.11, 0.05)]
FINIAL = (0.66, 0.265, 0.025)
PERSON = (0.33, GROUND + 0.13)  # feet
LAMP = (0.52, GROUND + 0.135)


def P(x, y): return (x * W, y * H)


def tier_poly(cx, by, w, h): return [P(cx - w / 2, by), P(cx + w / 2, by), P(cx + w * 0.38, by - h), P(cx - w * 0.38, by - h)]


def temple_polys(): return [tier_poly(*t) for t in TEMPLE]


def person_parts(scale=1.0):
    fx, fy = PERSON; s = scale
    return {"head": (P(fx, fy - 0.205 * s), 0.035 * W * s), "body": [P(fx - 0.05 * s, fy - 0.03 * s), P(fx + 0.05 * s, fy - 0.03 * s), P(fx + 0.035 * s, fy - 0.165 * s), P(fx - 0.035 * s, fy - 0.165 * s)],
            "legs": [(P(fx - 0.02 * s, fy - 0.03 * s), P(fx - 0.028 * s, fy)), (P(fx + 0.02 * s, fy - 0.03 * s), P(fx + 0.028 * s, fy))],
            "arms": [(P(fx - 0.035 * s, fy - 0.15 * s), P(fx - 0.085 * s, fy - 0.10 * s)), (P(fx + 0.035 * s, fy - 0.15 * s), P(fx + 0.09 * s, fy - 0.19 * s))]}


def lamp_parts():
    x, y = LAMP
    return {"bowl": [P(x - 0.045, y - 0.02), P(x + 0.045, y - 0.02), P(x + 0.025, y), P(x - 0.025, y)], "flame": (P(x, y - 0.045), 0.016 * W)}


def circ(d, c, r, **kw): d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], **kw)


def sky(img, top, bottom, y1=1.0):
    a = np.linspace(0, 1, H)[:, None, None]; t, b = np.array(top, float), np.array(bottom, float)
    g = (t * (1 - a) + b * a).repeat(W, 1).astype(np.uint8); img.paste(Image.fromarray(g, "RGB").crop((0, 0, W, int(H * y1))), (0, 0))


def noise(img, amount=18, seed=1, mono=True):
    rng = np.random.default_rng(seed); a = np.asarray(img).astype(np.int16)
    n = rng.integers(-amount, amount + 1, a.shape[:2] + ((1,) if mono else (3,)))
    return Image.fromarray(np.clip(a + n, 0, 255).astype(np.uint8))


def flat_scene(img, pal, outline=None, width=0, person=True, lamp=True):
    d = ImageDraw.Draw(img); o = dict(outline=outline, width=width) if outline else {}
    circ(d, P(*SUN[:2]), SUN[2] * W, fill=pal["sun"], **o)
    d.polygon([P(*p) for p in HILL], fill=pal["hill"], **o)
    d.rectangle([0, GROUND * H, W, H], fill=pal["ground"], outline=outline, width=width)
    for i, poly in enumerate(temple_polys()): d.polygon(poly, fill=pal["temple"] if i % 2 == 0 else pal["temple2"], **o)
    circ(d, P(*FINIAL[:2]), FINIAL[2] * W, fill=pal["gold"], **o)
    door = TEMPLE[0]; d.rectangle([*P(door[0] - 0.025, door[1] - 0.045), *P(door[0] + 0.025, door[1])], fill=pal["door"])
    if person:
        pp = person_parts()
        for a, b in pp["legs"] + pp["arms"]: d.line([a, b], fill=pal["skin"], width=int(0.022 * W))
        d.polygon(pp["body"], fill=pal["cloth"], **o); circ(d, *pp["head"], fill=pal["skin"], **o)
    if lamp:
        lp = lamp_parts(); d.polygon(lp["bowl"], fill=pal["gold"], **o); circ(d, *lp["flame"], fill=pal["flame"])
    return img


BRIGHT = dict(sun="#ffd23f", hill="#5fb35a", ground="#e9b872", temple="#e8743b", temple2="#f39a52", gold="#f6c544", door="#6b3a1e", skin="#c98a5b", cloth="#d6336c", flame="#ffef8a")


def outline_scene(d, color, width=4, wobble=0.0, seed=3, person="figure"):
    rng = random.Random(seed)

    def wl(pts, close=False):
        pts = list(pts) + ([pts[0]] if close else [])
        out = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 14))
            for k in range(n): t = k / n; out.append((x1 + (x2 - x1) * t + rng.uniform(-wobble, wobble), y1 + (y2 - y1) * t + rng.uniform(-wobble, wobble)))
        out.append(pts[-1]); d.line(out, fill=color, width=width, joint="curve")

    sx, sy, sr = SUN; c = P(sx, sy); r = sr * W
    wl([(c[0] + r * math.cos(a), c[1] + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 28)])
    for a in np.linspace(0, 2 * math.pi, 9)[:-1]: wl([(c[0] + r * 1.25 * math.cos(a), c[1] + r * 1.25 * math.sin(a)), (c[0] + r * 1.6 * math.cos(a), c[1] + r * 1.6 * math.sin(a))])
    wl([P(*p) for p in HILL[:-1]]); wl([P(0, GROUND), P(1, GROUND)])
    for poly in temple_polys(): wl(poly, close=True)
    fc = P(*FINIAL[:2]); fr = FINIAL[2] * W; wl([(fc[0] + fr * math.cos(a), fc[1] + fr * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12)])
    pp = person_parts(); (hx, hy), hr = pp["head"]
    wl([(hx + hr * math.cos(a), hy + hr * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16)])
    if person == "stick":
        fx, fy = P(*PERSON); wl([(hx, hy + hr), (fx, fy - 0.03 * H)])
    else: wl(pp["body"], close=True)
    for a, b in pp["legs"] + pp["arms"]: wl([a, b])
    lp = lamp_parts(); wl(lp["bowl"], close=True); (lx, ly), lr = lp["flame"]
    wl([(lx - lr, ly + lr), (lx, ly - lr * 1.8), (lx + lr, ly + lr)])


def label(img, text, xy, size=40, fill="#111", anchor="mm", stroke=0, stroke_fill="#000"):
    ImageDraw.Draw(img).text(xy, text, font=font(size, text), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)


def vignette(img, strength=0.6):
    y, x = np.ogrid[:H, :W]; r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
    m = np.clip(1 - strength * np.clip(r - 0.35, 0, None) ** 1.5, 0, 1)[..., None]
    return Image.fromarray((np.asarray(img) * m).astype(np.uint8))


def halftone(img, cell=8, ink=(20, 20, 20), paper=(240, 236, 224), angle=0.0):
    g = np.asarray(img.convert("L"), float) / 255; out = Image.new("RGB", (W, H), paper); d = ImageDraw.Draw(out)
    for y in range(0, H, cell):
        for x in range(0, W, cell):
            v = 1 - g[min(y + cell // 2, H - 1), min(x + cell // 2, W - 1)]
            if v > 0.06: circ(d, (x + cell / 2, y + cell / 2), cell * 0.62 * math.sqrt(v), fill=ink)
    return out


def shade_ball(d, c, r, base, light=(1.35, 1.35, 1.35), steps=16):
    b = np.array(Image.new("RGB", (1, 1), base).getpixel((0, 0)), float)
    for k in range(steps):
        t = k / steps; col = tuple(int(min(255, v * (0.65 + 0.7 * t))) for v in b)
        rr = r * (1 - t * 0.8); off = r * 0.35 * t
        circ(d, (c[0] - off, c[1] - off), rr, fill=col)


def soft_shadow(img, box, blur=14, alpha=110):
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).ellipse(box, fill=alpha); m = m.filter(ImageFilter.GaussianBlur(blur))
    img.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 0), m)


# ---- one function per style ----
def s_cartoon3d():
    img = Image.new("RGB", (W, H)); sky(img, (120, 190, 255), (210, 235, 255))
    d = ImageDraw.Draw(img); shade_ball(d, P(*SUN[:2]), SUN[2] * W, "#ffc93c")
    d.polygon([P(*p) for p in HILL], fill="#69c068"); d.rectangle([0, GROUND * H, W, H], fill="#f0c383")
    for i, poly in enumerate(temple_polys()):
        d.polygon(poly, fill="#f08a4b" if i % 2 == 0 else "#f7a564"); x0 = min(p[0] for p in poly); y0 = min(p[1] for p in poly)
        d.polygon([poly[0], (poly[0][0] + 10, poly[0][1]), (poly[3][0] + 6, poly[3][1]), poly[3]], fill="#c9632f")
    shade_ball(d, P(*FINIAL[:2]), FINIAL[2] * W, "#f6c544")
    soft_shadow(img, [*P(0.24, PERSON[1] - 0.012), *P(0.43, PERSON[1] + 0.012)]); soft_shadow(img, [*P(0.46, LAMP[1] - 0.01), *P(0.58, LAMP[1] + 0.012)])
    d = ImageDraw.Draw(img); pp = person_parts()
    for a, b in pp["legs"] + pp["arms"]: d.line([a, b], fill="#b9784c", width=26, joint="curve"); circ(d, b, 13, fill="#c98a5b")
    d.rounded_rectangle([pp["body"][3][0] - 8, pp["body"][3][1], pp["body"][1][0] + 8, pp["body"][1][1]], 34, fill="#e0457b")
    shade_ball(d, *pp["head"], "#d19566"); hx, hy = pp["head"][0]
    for ex in (-12, 12): circ(d, (hx + ex, hy - 2), 6, fill="#222"); circ(d, (hx + ex + 2, hy - 4), 2, fill="#fff")
    d.arc([hx - 12, hy + 2, hx + 12, hy + 16], 20, 160, fill="#7a2d1a", width=4)
    lp = lamp_parts(); d.polygon(lp["bowl"], fill="#f2b632"); shade_ball(d, *lp["flame"], "#ffcf4a")
    return img


def s_explainer3d():
    img = Image.new("RGB", (W, H)); sky(img, (236, 240, 245), (205, 212, 222)); d = ImageDraw.Draw(img)
    d.ellipse([60, 560, 540, 700], fill=(190, 198, 210))
    parts = [((300, 520), 150, 70, "#5b8def", "base"), ((300, 405), 112, 60, "#f2994a", "tower"), ((300, 300), 74, 52, "#27ae60", "top"), ((300, 215), 22, 22, "#f2c94c", "kalasha")]
    for i, ((cx, cy), w, h, col, name) in enumerate(parts):
        cy -= i * 26  # pulled apart
        d.polygon([(cx - w, cy), (cx + w, cy), (cx + w * 0.8, cy - h), (cx - w * 0.8, cy - h)], fill=col)
        d.polygon([(cx + w, cy), (cx + w + 24, cy - 14), (cx + w * 0.8 + 24, cy - h - 14), (cx + w * 0.8, cy - h)], fill=tuple(int(c * 0.72) for c in Image.new("RGB", (1, 1), col).getpixel((0, 0))))
        d.polygon([(cx - w * 0.8, cy - h), (cx + w * 0.8, cy - h), (cx + w * 0.8 + 24, cy - h - 14), (cx - w * 0.8 + 24, cy - h - 14)], fill=tuple(min(255, int(c * 1.2)) for c in Image.new("RGB", (1, 1), col).getpixel((0, 0))))
        lx = 70 if i % 2 else 530; d.line([(cx + (w if lx > cx else -w) * 0.9, cy - h / 2), (lx, cy - h / 2 - 30)], fill="#333", width=3)
        d.rounded_rectangle([lx - 56, cy - h / 2 - 52, lx + 56, cy - h / 2 - 10], 10, fill="white", outline="#333", width=2)
        label(img, name, (lx, cy - h / 2 - 31), 26, "#222")
    return img


def s_xray3d():
    img = Image.new("RGB", (W, H), (6, 12, 24)); glow = Image.new("RGB", (W, H)); g = ImageDraw.Draw(glow)
    for poly in temple_polys(): g.polygon(poly, outline=(80, 220, 255), width=4)
    g.rectangle([*P(0.58, 0.30), *P(0.74, 0.50)], outline=(80, 220, 255), width=2)
    for k, y in enumerate((0.33, 0.39, 0.45)): g.ellipse([*P(0.63, y - 0.012), *P(0.69, y + 0.012)], fill=(255, 170, 60) if k == 1 else (255, 90, 120))
    g.line([P(0.66, 0.28), P(0.66, 0.50)], fill=(255, 220, 120), width=5); circ(g, P(*FINIAL[:2]), 18, outline=(80, 220, 255), width=4)
    g.polygon([P(*p) for p in HILL], outline=(40, 120, 170), width=2)
    img = ImageChops.add(img, glow.filter(ImageFilter.GaussianBlur(10))); img = ImageChops.add(img, glow)
    d = ImageDraw.Draw(img)
    for y in range(0, H, 6): d.line([(0, y), (W, y)], fill=(0, 0, 0), width=1)
    return img


def s_macro3d():
    img = Image.new("RGB", (W, H)); sky(img, (40, 22, 12), (110, 60, 20)); d = ImageDraw.Draw(img)
    for k, (x, y, r) in enumerate(((90, 140, 60), (480, 220, 80), (150, 520, 50), (520, 600, 70))): circ(d, (x, y), r, fill=(255, 170 - k * 10, 60))
    img = img.filter(ImageFilter.GaussianBlur(28)); d = ImageDraw.Draw(img)
    d.ellipse([80, 520, 520, 700], fill=(150, 80, 30)); d.ellipse([100, 520, 500, 640], fill=(196, 116, 48))
    d.ellipse([140, 540, 460, 620], fill=(70, 34, 14)); d.ellipse([170, 548, 430, 600], fill=(230, 170, 60))
    for k in range(40): a = k / 40 * math.pi; d.line([(300 + 200 * math.cos(a), 610 + 70 * math.sin(a)), (300 + 214 * math.cos(a), 616 + 76 * math.sin(a))], fill=(120, 60, 20), width=3)
    fl = Image.new("RGB", (W, H)); f = ImageDraw.Draw(fl)
    f.polygon([(300, 220), (360, 470), (300, 560), (240, 470)], fill=(255, 150, 40)); f.polygon([(300, 300), (335, 470), (300, 545), (265, 470)], fill=(255, 230, 140))
    img = ImageChops.add(img, fl.filter(ImageFilter.GaussianBlur(30))); img = ImageChops.lighter(img, fl.filter(ImageFilter.GaussianBlur(3)))
    ImageDraw.Draw(img).line([(300, 560), (300, 520)], fill=(40, 20, 10), width=5)
    return img


def iso(d, x, y, z, s, top, left, right):
    cx, cy = 300 + (x - y) * s * 0.87, 520 + (x + y) * s * 0.5 - z * s
    d.polygon([(cx, cy - s), (cx + s * 0.87, cy - s * 0.5), (cx, cy), (cx - s * 0.87, cy - s * 0.5)], fill=top)
    d.polygon([(cx - s * 0.87, cy - s * 0.5), (cx, cy), (cx, cy + s), (cx - s * 0.87, cy + s * 0.5)], fill=left)
    d.polygon([(cx + s * 0.87, cy - s * 0.5), (cx, cy), (cx, cy + s), (cx + s * 0.87, cy + s * 0.5)], fill=right)


def s_voxel():
    img = Image.new("RGB", (W, H)); sky(img, (140, 205, 255), (225, 242, 255)); d = ImageDraw.Draw(img); s = 26
    cells = []
    for x in range(-5, 6):
        for y in range(-5, 6): cells.append((x, y, 0, "g"))
    for z in range(1, 7):
        w = max(0, 3 - z // 2)
        for x in range(-w, w + 1):
            for y in range(-w, w + 1): cells.append((x, y, z, "t" if z % 2 else "u"))
    cells += [(0, 0, 7, "k"), (3, -3, 1, "p"), (3, -3, 2, "p"), (3, -3, 3, "h"), (-3, 3, 1, "w"), (-3, 3, 2, "w"), (-4, 3, 1, "w"), (-3, 4, 1, "w")]
    col = {"g": ("#7bd36b", "#5aa64e", "#4c8f42"), "t": ("#f3a35d", "#d27d3c", "#b8682f"), "u": ("#f8c27a", "#d99d55", "#bf8644"), "k": ("#ffd94a", "#d9b22e", "#bf9a22"),
           "p": ("#e64980", "#b8325f", "#9c2a50"), "h": ("#e0a57a", "#b8805a", "#9c6b4a"), "w": ("#5fa8ff", "#3f86db", "#346fb8")}
    for x, y, z, k in sorted(cells, key=lambda c: (c[0] + c[1], c[2])): iso(d, x, y, z, s, *col[k])
    return img


def s_lowpoly():
    img = Image.new("RGB", (W, H), (12, 8, 30)); d = ImageDraw.Draw(img); rng = random.Random(7)
    pts = [(x * 75 + rng.uniform(-20, 20) * (0 < x < 8), y * 80 + rng.uniform(-20, 20) * (0 < y < 10)) for y in range(11) for x in range(9)]
    grid = lambda x, y: pts[y * 9 + x]
    for y in range(10):
        for x in range(8):
            for tri in ((grid(x, y), grid(x + 1, y), grid(x, y + 1)), (grid(x + 1, y), grid(x + 1, y + 1), grid(x, y + 1))):
                cy = sum(p[1] for p in tri) / 3; t = cy / H
                base = (int(30 + 60 * t), int(10 + 20 * t), int(70 + 40 * (1 - t))) if cy < GROUND * H else (int(20 + 30 * t), int(10 + 10 * t), int(40 + 20 * t))
                d.polygon(tri, fill=tuple(min(255, int(c * rng.uniform(0.8, 1.25))) for c in base))
    glow = Image.new("RGB", (W, H)); g = ImageDraw.Draw(glow)
    for poly in temple_polys(): g.polygon(poly, outline=(255, 60, 220), width=4)
    g.line([P(*p) for p in HILL[:-1]], fill=(60, 240, 255), width=4); circ(g, P(*SUN[:2]), SUN[2] * W, outline=(255, 200, 60), width=5)
    for poly in temple_polys(): d.polygon(poly, fill=(60, 20, 90))
    return ImageChops.add(ImageChops.add(img, glow.filter(ImageFilter.GaussianBlur(9))), glow)


def pixelate(img, k=10, colors=16):
    small = img.resize((W // k, H // k), Image.BILINEAR).quantize(colors, method=Image.Quantize.MEDIANCUT).convert("RGB")
    return small.resize((W, H), Image.NEAREST)


def s_sprite3d():
    img = Image.new("RGB", (W, H)); sky(img, (255, 170, 120), (120, 90, 180), 0.7); d = ImageDraw.Draw(img)
    for k in range(14):  # ground in perspective
        y = GROUND * H + (k / 14) ** 1.7 * (1 - GROUND) * H; d.line([(0, y), (W, y)], fill=(70 + k * 6, 50 + k * 4, 90), width=3)
    d.rectangle([0, GROUND * H, W, H], fill=(60, 45, 80)); d = ImageDraw.Draw(img)
    for x in range(-10, 11): d.line([(W / 2 + x * 12, GROUND * H), (W / 2 + x * 80, H)], fill=(90, 70, 120), width=2)
    soft_shadow(img, [190, 640, 380, 690], blur=10, alpha=150)
    sp = Image.new("RGBA", (16, 24)); s = ImageDraw.Draw(sp)
    s.rectangle([6, 1, 10, 5], fill="#d19566"); s.rectangle([5, 6, 11, 14], fill="#e64980"); s.rectangle([3, 7, 4, 12], fill="#d19566"); s.rectangle([12, 7, 13, 12], fill="#d19566")
    s.rectangle([6, 15, 7, 22], fill="#3b2a6b"); s.rectangle([9, 15, 10, 22], fill="#3b2a6b"); s.point([(7, 3), (9, 3)], fill="#000"); s.rectangle([5, 0, 11, 1], fill="#222")
    img.paste(sp.resize((160, 240), Image.NEAREST), (205, 420), sp.resize((160, 240), Image.NEAREST))
    t = Image.new("RGBA", (20, 22)); s = ImageDraw.Draw(t)
    for i, (w, h, c) in enumerate(((18, 5, "#e8743b"), (14, 5, "#f39a52"), (10, 4, "#e8743b"), (6, 4, "#f39a52"))):
        y0 = 21 - sum(x[1] for x in ((18, 5), (14, 5), (10, 4), (6, 4))[:i + 1]); s.rectangle([10 - w // 2, y0, 10 + w // 2, y0 + h - 1], fill=c)
    s.rectangle([9, 1, 10, 2], fill="#ffd23f")
    img.paste(t.resize((200, 220), Image.NEAREST), (360, 300), t.resize((200, 220), Image.NEAREST))
    return img


def s_physics():
    img = Image.new("RGB", (W, H)); sky(img, (235, 238, 242), (200, 206, 214)); d = ImageDraw.Draw(img)
    d.rectangle([0, 640, W, H], fill=(120, 126, 136)); d.line([(0, 640), (W, 640)], fill=(80, 84, 92), width=4)
    boxes = [(150, 560, 120, 80, "#5b8def", 0), (170, 480, 90, 80, "#f2994a", 4), (185, 410, 70, 70, "#27ae60", -6)]
    for x, y, w, h, c, a in boxes:
        b = Image.new("RGBA", (w + 4, h + 4)); ImageDraw.Draw(b).rectangle([2, 2, w + 1, h + 1], fill=c, outline="#2b2b2b", width=3); b = b.rotate(a, expand=True)
        img.paste(b, (x, y), b)
    d = ImageDraw.Draw(img)
    for k in range(6): circ(d, (470 - k * 34, 300 + k * k * 9), 26 - k * 2, fill=(230, 70, 110, 255) if k == 0 else None, outline=(230, 70, 110) if k else None, width=2)
    circ(d, (470, 300), 26, fill="#e64980"); d.line([(380, 640), (560, 560)], fill="#444", width=8); circ(d, (470, 600), 8, fill="#444")
    for k in range(5): d.line([(498, 280 - k * 12), (530, 270 - k * 12)], fill="#888", width=2)
    return img


def s_diorama():
    img = Image.new("RGB", (W, H), (60, 40, 25)); img = vignette(img, 0.2); d = ImageDraw.Draw(img)
    d.rectangle([40, 60, 560, 760], fill=(196, 160, 112), outline=(120, 90, 60), width=8)
    layers = [((150, 190, 225), [(48, 68), (552, 68), (552, 420), (48, 420)]), ((120, 160, 90), [(48, 420), (160, 330), (320, 300), (470, 340), (552, 370), (552, 560), (48, 560)]),
              ((210, 170, 120), [(48, 560), (552, 560), (552, 752), (48, 752)])]
    for col, poly in layers:
        sh = [(x + 8, y + 10) for x, y in poly]; d.polygon(sh, fill=(80, 60, 40)); d.polygon(poly, fill=col)
        for x, y in poly[:-1]: pass
    for k in range(48, 552, 9): d.line([(k, 560), (k, 568)], fill=(160, 126, 84), width=3)
    sun = (150, 160); circ(d, (sun[0] + 6, sun[1] + 8), 50, fill=(80, 60, 40)); circ(d, sun, 50, fill=(240, 200, 90)); circ(d, sun, 50, outline=(190, 150, 70), width=4)
    for i, poly in enumerate(temple_polys()):
        poly = [(x, y - 30) for x, y in poly]; d.polygon([(x + 7, y + 8) for x, y in poly], fill=(80, 60, 40)); d.polygon(poly, fill=(220, 140, 90) if i % 2 else (200, 120, 75))
        d.line([poly[0], poly[1]], fill=(150, 100, 60), width=3)
    d.rectangle([90, 430, 150, 446], fill=(230, 230, 220)); d.rectangle([450, 600, 520, 614], fill=(230, 230, 220))  # tape
    pp = person_parts(); body = [(x, y) for x, y in pp["body"]]; d.polygon([(x + 6, y + 8) for x, y in body], fill=(80, 60, 40)); d.polygon(body, fill=(205, 80, 110)); circ(d, *pp["head"], fill=(220, 170, 120))
    d.line([(200, 760), (200, 610)], fill=(150, 110, 70), width=6)
    light = Image.new("L", (W, H), 0); ImageDraw.Draw(light).ellipse([60, -120, 620, 520], fill=90); light = light.filter(ImageFilter.GaussianBlur(80))
    img.paste(Image.new("RGB", (W, H), (255, 220, 150)), (0, 0), light)
    return noise(img, 8, 4)


def s_papercraft():
    img = Image.new("RGB", (W, H), (250, 236, 226)); d = ImageDraw.Draw(img)
    pal = dict(sun="#ffe08a", hill="#b8e0c2", ground="#f6d5b8", temple="#f7b7a3", temple2="#f9cdb8", gold="#ffe08a", door="#c98b8b", skin="#f3c6a5", cloth="#c3b1e1", flame="#fff2b3")
    flat_scene(img, pal, outline="#e5c3b0", width=3)
    for poly in temple_polys():  # fold: the left half a little darker
        mid = [poly[0], ((poly[0][0] + poly[1][0]) / 2, poly[0][1]), ((poly[2][0] + poly[3][0]) / 2, poly[2][1]), poly[3]]
        sh = Image.new("L", (W, H), 0); ImageDraw.Draw(sh).polygon(mid, fill=45); img.paste(Image.new("RGB", (W, H), (120, 70, 60)), (0, 0), sh)
        d = ImageDraw.Draw(img); d.line([mid[1], mid[2]], fill="#e9a592", width=2)
    d.polygon([P(0.18, 0.58), P(0.30, 0.54), P(0.30, 0.70)], fill="#a3d4b0"); d.line([P(0.30, 0.54), P(0.30, 0.70)], fill="#9cc7a6", width=2)
    for x in range(0, W, 120): d.line([(x, GROUND * H), (x + 60, H)], fill="#ecc6a6", width=2)
    return noise(img, 5, 2)


def drop(img, shapes, offset=(9, 11), blur=5):
    m = Image.new("L", (W, H), 0); md = ImageDraw.Draw(m)
    for kind, a, kw in shapes:
        if kind == "poly": md.polygon([(x + offset[0], y + offset[1]) for x, y in a], fill=120)
        else: (c, r) = a; circ(md, (c[0] + offset[0], c[1] + offset[1]), r, fill=120)
    img.paste(Image.new("RGB", (W, H), (40, 30, 20)), (0, 0), m.filter(ImageFilter.GaussianBlur(blur)))
    d = ImageDraw.Draw(img)
    for kind, a, kw in shapes:
        if kind == "poly": d.polygon(a, **kw)
        else: circ(d, *a, **kw)


def s_cutout():
    img = Image.new("RGB", (W, H)); sky(img, (243, 228, 196), (226, 206, 170)); img = noise(img, 10, 5)
    sh = [("circle", (P(*SUN[:2]), SUN[2] * W), dict(fill="#f2b134")), ("poly", [P(*p) for p in HILL], dict(fill="#7a9e5a")),
          ("poly", [P(0, GROUND), P(1, GROUND), P(1, 1), P(0, 1)], dict(fill="#c58b4f"))]
    sh += [("poly", poly, dict(fill="#c8553d" if i % 2 == 0 else "#e07a5f")) for i, poly in enumerate(temple_polys())]
    pp = person_parts(1.15); sh += [("poly", pp["body"], dict(fill="#3d5a80")), ("circle", pp["head"], dict(fill="#e0a77a"))]
    for a, b in pp["arms"] + pp["legs"]:
        ang = math.atan2(b[1] - a[1], b[0] - a[0]); nx, ny = -math.sin(ang) * 9, math.cos(ang) * 9
        sh.append(("poly", [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)], dict(fill="#e0a77a")))
    drop(img, sh); d = ImageDraw.Draw(img)
    for a, _ in pp["arms"] + pp["legs"]: circ(d, a, 6, fill="#d4af37", outline="#7a5c12", width=2)
    return img


def s_handpuppet():
    img = Image.new("RGB", (W, H), (20, 10, 10)); d = ImageDraw.Draw(img)
    d.rectangle([60, 120, 540, 600], fill=(240, 220, 170)); sky(Image.new("RGB", (1, 1)), (0, 0, 0), (0, 0, 0))
    for k in range(4):
        x = k * 30; d.rectangle([x, 0, x + 30, H], fill=(170 - k % 2 * 25, 20, 30)); d.rectangle([W - x - 30, 0, W - x, H], fill=(170 - k % 2 * 25, 20, 30))
    d.rectangle([0, 0, W, 110], fill=(150, 15, 25))
    for x in range(0, W, 40): d.pieslice([x, 70, x + 40, 150], 0, 180, fill=(150, 15, 25))
    d.rectangle([0, 600, W, H], fill=(110, 60, 30)); d.rectangle([0, 600, W, 625], fill=(140, 80, 40))
    p = Image.new("RGB", (W, H), (0, 0, 0)); m = Image.new("L", (W, H), 0); pd, md = ImageDraw.Draw(p), ImageDraw.Draw(m)
    pd.rounded_rectangle([200, 400, 400, 640], 70, fill=(230, 120, 40)); md.rounded_rectangle([200, 400, 400, 640], 70, fill=255)
    circ(pd, (300, 330), 95, fill=(250, 200, 150)); circ(md, (300, 330), 95, fill=255)
    pf = noise(p, 22, 9).filter(ImageFilter.GaussianBlur(0.8)); img.paste(pf, (0, 0), m); d = ImageDraw.Draw(img)
    for ex in (265, 335): circ(d, (ex, 310), 16, fill="white"); circ(d, (ex + 4, 314), 8, fill="black")
    d.chord([255, 340, 345, 400], 0, 180, fill=(140, 20, 40)); d.pieslice([200, 220, 400, 300], 180, 360, fill=(60, 40, 120))
    circ(d, (190, 470), 36, fill=(250, 200, 150)); circ(d, (410, 470), 36, fill=(250, 200, 150))
    return img


def s_clay():
    img = Image.new("RGB", (W, H)); sky(img, (190, 220, 235), (232, 220, 200))
    pal = dict(sun="#f9c74f", hill="#90be6d", ground="#d9a066", temple="#f3722c", temple2="#f8961e", gold="#f9c74f", door="#6b3a1e", skin="#e0a47a", cloth="#577590", flame="#ffe066")
    base = flat_scene(Image.new("RGB", (W, H), (0, 0, 0)), pal); m = Image.new("L", (W, H), 0); flat_scene(m.convert("RGB"), {k: "#ffffff" for k in pal})
    img.paste(base, (0, 0), ImageOps.invert(ImageOps.grayscale(base).point(lambda v: 255 if v < 8 else 0)))
    gray = np.asarray(ImageOps.grayscale(img).filter(ImageFilter.GaussianBlur(10)), float)
    gy, gx = np.gradient(gray); shade = np.clip(1 + (-gx - gy) * 0.06, 0.75, 1.25)[..., None]
    img = Image.fromarray(np.clip(np.asarray(img.filter(ImageFilter.GaussianBlur(2))) * shade, 0, 255).astype(np.uint8))
    rng = random.Random(11); d = ImageDraw.Draw(img)
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(0, H); r = rng.uniform(4, 9); col = img.getpixel((int(min(x, W - 1)), int(min(y, H - 1))))
        d.arc([x - r, y - r, x + r, y + r], rng.uniform(0, 360), rng.uniform(0, 360) + 120, fill=tuple(int(c * 0.85) for c in col), width=1)
    return noise(img, 6, 12)


def s_shadow():
    img = Image.new("RGB", (W, H)); y, x = np.ogrid[:H, :W]; r = np.sqrt(((x - W / 2) / W) ** 2 + ((y - H * 0.45) / H) ** 2)
    base = np.stack([255 - r * 120, 190 - r * 210, 90 - r * 160], -1); img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    lay = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(lay)
    d.polygon([P(*p) for p in HILL], fill=(60, 20, 10, 120))
    for i, poly in enumerate(temple_polys()): d.polygon(poly, fill=(150, 30, 60, 190) if i % 2 == 0 else (40, 90, 150, 190), outline=(40, 10, 10, 255), width=4)
    pp = person_parts(1.25)
    for a, b in pp["arms"] + pp["legs"]: d.line([a, b], fill=(160, 40, 50, 220), width=16)
    d.polygon(pp["body"], fill=(20, 120, 90, 200), outline=(30, 10, 10, 255), width=4); circ(d, *pp["head"], fill=(200, 80, 30, 200), outline=(30, 10, 10, 255), width=4)
    for a, b in pp["arms"]: d.line([b, (b[0], b[1] + 160)], fill=(40, 20, 10, 255), width=3)  # the puppeteer's rods
    for poly in temple_polys():
        cx = sum(p[0] for p in poly) / 4; cy = sum(p[1] for p in poly) / 4
        for k in (-2, -1, 0, 1, 2): circ(d, (cx + k * 16, cy), 4, fill=(255, 230, 160, 255))
    img = Image.alpha_composite(img.convert("RGBA"), lay).convert("RGB")
    return vignette(img, 0.9)


def paper(color=(250, 248, 240)): return noise(Image.new("RGB", (W, H), color), 5, 3)


def s_stick():
    img = paper(); d = ImageDraw.Draw(img); outline_scene(d, (25, 25, 25), 5, 1.2, 4, person="stick")
    d.ellipse([330, 120, 560, 230], outline=(25, 25, 25), width=4); d.polygon([(380, 225), (360, 270), (410, 228)], fill=(250, 248, 240), outline=(25, 25, 25))
    label(img, "WOW!", (445, 175), 58, "#111")
    return img


def s_whiteboard():
    img = Image.new("RGB", (W, H), (252, 252, 250)); d = ImageDraw.Draw(img); outline_scene(d, (30, 70, 160), 6, 1.5, 5)
    d.line([(60, 120), (60, 680)], fill=(220, 60, 60), width=6); label(img, "why?", (120, 110), 46, (220, 60, 60))
    d.polygon([(470, 700), (560, 700), (540, 780), (450, 780)], fill=(40, 40, 40)); d.line([(470, 700), (560, 700)], fill=(30, 70, 160), width=10)
    return img


def s_chalkboard():
    img = Image.new("RGB", (W, H), (34, 52, 44)); img = noise(img, 10, 6); d = ImageDraw.Draw(img); outline_scene(d, (235, 235, 225), 5, 1.8, 6)
    chalk = np.asarray(img).astype(np.int16); rng = np.random.default_rng(3); holes = rng.random(chalk.shape[:2]) < 0.25
    bright = chalk.mean(-1) > 150; chalk[holes & bright] = (60, 80, 70); img = Image.fromarray(chalk.astype(np.uint8))
    label(img, "1 2 3", (480, 110), 52, (235, 235, 225)); ImageDraw.Draw(img).rectangle([0, 760, W, H], fill=(120, 80, 40))
    return img


def s_sketchnote():
    img = paper((252, 250, 238)); d = ImageDraw.Draw(img)
    for y in range(40, H, 32): d.line([(0, y), (W, y)], fill=(190, 210, 230), width=1)
    d.line([(70, 0), (70, H)], fill=(230, 160, 160), width=2); outline_scene(d, (40, 40, 40), 4, 1.2, 7)
    d.rounded_rectangle([340, 610, 560, 700], 14, outline=(240, 120, 40), width=4); label(img, "big idea", (450, 655), 36, (240, 120, 40))
    d.line([(330, 650), (250, 610)], fill=(40, 40, 40), width=3); d.polygon([(250, 610), (268, 610), (260, 624)], fill=(40, 40, 40))
    for x, y in ((500, 300), (110, 380), (520, 470)): star(d, x, y, 18, (60, 120, 200))
    label(img, "!", (110, 120), 54, (60, 120, 200))
    return img


def s_ink():
    img = paper((246, 240, 226)); wash = Image.new("L", (W, H), 0); w = ImageDraw.Draw(wash)
    w.polygon([P(*p) for p in HILL], fill=70); [w.polygon(p, fill=110) for p in temple_polys()]; circ(w, P(*SUN[:2]), SUN[2] * W, fill=50)
    img.paste(Image.new("RGB", (W, H), (60, 60, 70)), (0, 0), wash.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(img); outline_scene(d, (15, 15, 20), 4, 2.6, 8)
    rng = random.Random(2)
    for _ in range(14): x, y = rng.uniform(0, W), rng.uniform(GROUND * H, H); d.line([(x, y), (x + rng.uniform(20, 70), y + rng.uniform(-4, 4))], fill=(30, 30, 30), width=2)
    return img


def s_glow():
    img = Image.new("RGB", (W, H), (4, 4, 10)); g = Image.new("RGB", (W, H)); outline_scene(ImageDraw.Draw(g), (90, 230, 255), 5, 0.6, 9)
    img = ImageChops.add(img, g.filter(ImageFilter.GaussianBlur(12))); img = ImageChops.add(img, g.filter(ImageFilter.GaussianBlur(3))); img = ImageChops.add(img, g)
    d = ImageDraw.Draw(img); tip = P(0.52, GROUND + 0.09); circ(d, tip, 10, fill=(255, 255, 255))
    for k in range(10): a = k / 10 * 2 * math.pi; d.line([tip, (tip[0] + 26 * math.cos(a), tip[1] + 26 * math.sin(a))], fill=(255, 220, 120), width=2)
    return img


def s_blueprint():
    img = Image.new("RGB", (W, H), (22, 74, 150)); d = ImageDraw.Draw(img)
    for k in range(0, W, 20): d.line([(k, 0), (k, H)], fill=(50, 100, 175) if k % 100 else (70, 120, 190), width=1)
    for k in range(0, H, 20): d.line([(0, k), (W, k)], fill=(50, 100, 175) if k % 100 else (70, 120, 190), width=1)
    outline_scene(d, (235, 245, 255), 3, 0, 1)
    t = TEMPLE[0]; x1, x2, y = P(t[0] - t[2] / 2, 0)[0], P(t[0] + t[2] / 2, 0)[0], t[1] * H + 40
    d.line([(x1, y), (x2, y)], fill="white", width=2); d.line([(x1, y - 10), (x1, y + 10)], fill="white", width=2); d.line([(x2, y - 10), (x2, y + 10)], fill="white", width=2)
    label(img, "12.4 m", ((x1 + x2) / 2, y + 22), 26, "white")
    d.rectangle([380, 690, 580, 780], outline="white", width=2); label(img, "TEMPLE  A-01", (480, 720), 22, "white"); label(img, "scale 1:100", (480, 752), 20, "white")
    return img


def s_newspaper():
    base = flat_scene(Image.new("RGB", (W, H), (200, 200, 200)), BRIGHT); sky(base, (225, 225, 225), (180, 180, 180), GROUND - 0.3); flat_scene(base, BRIGHT)
    pic = halftone(base.resize((W, H)), 7, (25, 25, 25), (236, 230, 214)).crop((40, 180, 560, 560))
    img = Image.new("RGB", (W, H), (236, 230, 214)); d = ImageDraw.Draw(img)
    label(img, "THE DAILY STORY", (W / 2, 60), 54, "#1a1a1a"); d.line([(30, 100), (570, 100)], fill="#1a1a1a", width=3); d.line([(30, 108), (570, 108)], fill="#1a1a1a", width=1)
    label(img, "The story of the hill temple", (W / 2, 145), 34, "#1a1a1a"); img.paste(pic, (40, 180)); d.rectangle([40, 180, 560, 560], outline="#1a1a1a", width=2)
    for col in range(3):
        for row in range(9): x = 40 + col * 178; y = 590 + row * 20; d.line([(x, y), (x + 160 - (row == 8) * 60, y)], fill=(90, 90, 90), width=6)
    return noise(img, 8, 13)


def s_comic():
    img = Image.new("RGB", (W, H)); sky(img, (90, 180, 255), (170, 220, 255))
    pal = dict(BRIGHT, hill="#3fbf3f", ground="#ffb347", temple="#ff5a36", temple2="#ff8c42", cloth="#7b2ff7")
    flat_scene(img, pal, outline="#111", width=7)
    dots = Image.new("RGB", (W, H), (0, 0, 0)); m = Image.new("L", (W, H), 0); md = ImageDraw.Draw(m)
    for y in range(0, int(GROUND * H * 0.6), 14):
        for x in range((y // 14) % 2 * 7, W, 14): circ(md, (x, y), 3, fill=90)
    img.paste(Image.new("RGB", (W, H), (30, 60, 160)), (0, 0), m); d = ImageDraw.Draw(img)
    c = (470, 140); burst = [(c[0] + (90 if k % 2 else 50) * math.cos(k * math.pi / 8), c[1] + (90 if k % 2 else 50) * math.sin(k * math.pi / 8)) for k in range(16)]
    d.polygon(burst, fill="#ffe14d", outline="#111", width=5); label(img, "WOW!", c, 44, "#e0182d", stroke=2, stroke_fill="#111")
    d.rectangle([8, 8, W - 8, H - 8], outline="#111", width=10)
    return img


def s_flat():
    img = Image.new("RGB", (W, H), (255, 214, 165)); pal = dict(sun="#ff7b54", hill="#2a9d8f", ground="#264653", temple="#e76f51", temple2="#f4a261", gold="#e9c46a", door="#264653", skin="#f4a261", cloth="#e76f51", flame="#e9c46a")
    return flat_scene(img, pal)


def s_toon():
    img = Image.new("RGB", (W, H)); sky(img, (255, 150, 120), (255, 220, 160)); pal = dict(BRIGHT, hill="#4caf50", temple="#ff7043")
    flat_scene(img, pal, outline="#3b2416", width=6); d = ImageDraw.Draw(img); (hx, hy), hr = person_parts()["head"]
    for ex in (-10, 10): circ(d, (hx + ex, hy - 3), 7, fill="white", outline="#3b2416", width=2); circ(d, (hx + ex + 2, hy - 2), 3, fill="black")
    d.arc([hx - 12, hy + 2, hx + 12, hy + 16], 10, 170, fill="#3b2416", width=4)
    return img


def s_limited():
    img = Image.new("RGB", (W, H), (250, 200, 80)); pal = dict(sun="#fff1c1", hill="#2b2d42", ground="#8d99ae", temple="#d90429", temple2="#ef233c", gold="#fff1c1", door="#2b2d42", skin="#edf2f4", cloth="#2b2d42", flame="#fff1c1")
    flat_scene(img, pal, outline="#000", width=9); d = ImageDraw.Draw(img)
    for poly in temple_polys(): d.polygon([poly[1], poly[2], ((poly[1][0] + poly[2][0]) / 2 - 20, poly[2][1]), ((poly[0][0] + poly[1][0]) / 2 + 40, poly[1][1])], fill="#000")
    for y in range(80, 300, 26): d.line([(0, y), (140, y - 40)], fill="#000", width=3)
    return img


def s_woodcut():
    base = flat_scene(Image.new("RGB", (W, H), (240, 228, 200)), dict(BRIGHT, sun="#c0392b", hill="#1b1b1b", ground="#c0392b", temple="#1b1b1b", temple2="#c0392b", gold="#c0392b", skin="#1b1b1b", cloth="#c0392b"))
    d = ImageDraw.Draw(base)
    for y in range(int(GROUND * H) + 10, H, 14): d.line([(0, y), (W, y + 6)], fill=(240, 228, 200), width=4)
    for y in range(40, int(0.45 * H), 18): d.line([(0, y), (W, y)], fill=(30, 30, 30), width=2 + (y % 3))
    r, g, b = base.split(); base = Image.merge("RGB", (ImageChops.offset(r, 4, 2), g, b))
    a = np.asarray(base).astype(np.int16); rng = np.random.default_rng(5); a[rng.random(a.shape[:2]) < 0.06] = (240, 228, 200)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def s_silent():
    img = s_toon().convert("L"); img = ImageOps.autocontrast(img).convert("RGB"); img = noise(img, 30, 14); img = vignette(img, 1.2); d = ImageDraw.Draw(img)
    rng = random.Random(4)
    for _ in range(5): x = rng.uniform(0, W); d.line([(x, 0), (x + rng.uniform(-10, 10), H)], fill=(200, 200, 200), width=1)
    d.rectangle([60, 640, 540, 760], fill=(10, 10, 10), outline=(220, 220, 220), width=4); d.rectangle([72, 652, 528, 748], outline=(220, 220, 220), width=1)
    label(img, "Meanwhile, on the hill…", (W / 2, 700), 34, (230, 230, 230))
    return img


def s_pixel():
    img = Image.new("RGB", (W, H)); sky(img, (110, 170, 255), (190, 225, 255)); flat_scene(img, BRIGHT); return pixelate(img, 12, 14)


def heart(d, x, y, s=14, fill=(255, 60, 90)):
    circ(d, (x - s / 2, y - s / 3), s / 2 + 1, fill=fill); circ(d, (x + s / 2, y - s / 3), s / 2 + 1, fill=fill); d.polygon([(x - s - 1, y - s / 6), (x + s + 1, y - s / 6), (x, y + s)], fill=fill)


def star(d, x, y, r, fill):
    d.polygon([(x + (r if k % 2 == 0 else r * 0.45) * math.cos(-math.pi / 2 + k * math.pi / 5), y + (r if k % 2 == 0 else r * 0.45) * math.sin(-math.pi / 2 + k * math.pi / 5)) for k in range(10)], fill=fill)


def s_arcade():
    img = Image.new("RGB", (W, H), (10, 10, 40)); flat_scene(img, dict(BRIGHT, hill="#2ecc71", ground="#8e44ad")); img = pixelate(img, 14, 10); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 70], fill=(0, 0, 0)); label(img, "SCORE 001200", (20, 36), 34, (255, 255, 255), "lm"); [heart(d, W - 40 - k * 44, 36) for k in range(3)]
    for x in range(120, 520, 70): d.rectangle([x, 300, x + 22, 322], fill=(255, 215, 0)); d.rectangle([x + 6, 306, x + 16, 316], fill=(255, 240, 120))
    label(img, "LEVEL 1", (W / 2, 120), 40, (255, 215, 0))
    return img


def s_darkpixel():
    img = Image.new("RGB", (W, H)); sky(img, (20, 18, 30), (60, 50, 70))
    flat_scene(img, dict(sun="#8a7f6a", hill="#2c3a2e", ground="#3b3127", temple="#5a3a2e", temple2="#6b4a3a", gold="#a0884a", door="#120c0a", skin="#7a5a48", cloth="#3a2a4a", flame="#ffb347"))
    d = ImageDraw.Draw(img); rng = random.Random(6)
    for _ in range(160): x, y = rng.uniform(0, W), rng.uniform(0, H); d.line([(x, y), (x - 6, y + 26)], fill=(120, 130, 150), width=2)
    img = pixelate(img, 10, 12); glow = Image.new("RGB", (W, H)); circ(ImageDraw.Draw(glow), lamp_parts()["flame"][0], 60, fill=(120, 60, 10))
    return ImageChops.add(img, glow.filter(ImageFilter.GaussianBlur(30)))


def s_counter():
    img = Image.new("RGB", (W, H), (248, 247, 244)); label(img, "3", (W / 2, H * 0.45), 300, "#111"); label(img, "things to know", (W / 2, H * 0.64), 46, "#888")
    ImageDraw.Draw(img).line([(W / 2 - 60, H * 0.70), (W / 2 + 60, H * 0.70)], fill="#e63946", width=6)
    return img


def s_mindshort():
    img = Image.new("RGB", (W, H)); sky(img, (12, 10, 30), (40, 20, 60)); d = ImageDraw.Draw(img)
    glow = Image.new("RGB", (W, H)); g = ImageDraw.Draw(glow); circ(g, (300, 300), 170, fill=(120, 80, 200)); img = ImageChops.add(img, glow.filter(ImageFilter.GaussianBlur(60))); d = ImageDraw.Draw(img)
    d.ellipse([140, 220, 460, 380], fill=(230, 225, 245)); circ(d, (300, 300), 70, fill=(70, 50, 140)); circ(d, (300, 300), 34, fill=(10, 8, 20)); circ(d, (318, 284), 10, fill="white")
    for i, poly in enumerate(temple_polys()):
        poly = [((x - 396) * 1.4 + 300, (y - 300) * 1.2 + 560) for x, y in poly]; d.polygon(poly, fill=(30, 20, 50) if i % 2 else (45, 30, 70))
    for k in range(30): a = k / 30 * math.pi * 2; circ(d, (300 + 240 * math.cos(a), 300 + 240 * math.sin(a) * 0.4), 3, fill=(200, 190, 255))
    return img


DRAW = {k[2:]: v for k, v in globals().items() if k.startswith("s_")}


def sample(style_id):
    """The cached sample picture for a built-in style, or None for a style that has no sample."""
    if style_id not in DRAW: return None
    d = core.DATA / "styles" / "_samples"; f = d / f"{style_id}-v{VERSION}.jpg"
    if not f.exists():
        d.mkdir(parents=True, exist_ok=True); tmp = f.with_suffix(".tmp")
        DRAW[style_id]().convert("RGB").save(tmp, "JPEG", quality=86); tmp.replace(f)
    return f


def grid(items, columns=3, title=None):
    """items = [(number, name, picture path or None, note)] -> one picture with a tile for each."""
    tw, th, lab, gap = 340, 453, 64, 16
    rows = math.ceil(len(items) / columns); top = 90 if title else gap
    img = Image.new("RGB", (columns * tw + (columns + 1) * gap, top + rows * (th + lab + gap)), (24, 24, 32)); d = ImageDraw.Draw(img)
    if title: d.text((gap + 4, top / 2 + 4), title, font=font(42, title), fill="white", anchor="lm")
    for i, (n, name, pic, note) in enumerate(items):
        x = gap + (i % columns) * (tw + gap); y = top + (i // columns) * (th + lab + gap)
        if pic and Path(pic).exists():
            im = ImageOps.fit(Image.open(pic).convert("RGB"), (tw, th), Image.LANCZOS); img.paste(im, (x, y))
        else:
            d.rectangle([x, y, x + tw, y + th], fill=(50, 50, 64)); d.text((x + tw / 2, y + th / 2), "no picture yet", font=font(28), fill=(170, 170, 190), anchor="mm")
        d.rectangle([x, y + th, x + tw, y + th + lab], fill=(255, 255, 255))
        d.text((x + 12, y + th + lab / 2 + 2), f"{n}", font=font(30), fill=(124, 58, 237), anchor="lm")
        nx = x + 20 + d.textlength(f"{n}", font=font(30)); text = name
        while d.textlength(text, font=font(30, text)) > tw - (nx - x) - 12 and len(text) > 4: text = text[:-2].rstrip() + "…"
        d.text((nx, y + th + lab / 2 + 2), text, font=font(30, text), fill=(20, 20, 28), anchor="lm")
        if note:
            bw = d.textlength(note, font=font(22, note)) + 20
            d.rounded_rectangle([x + 10, y + 10, x + 10 + bw, y + 46], 10, fill=(124, 58, 237)); d.text((x + 20, y + 29), note, font=font(22, note), fill="white", anchor="lm")
    return img
