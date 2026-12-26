"""The looks a video can have: 33 built in, 9 more taken from finished reels (with pictures from them), plus the owner's own styles that Claude learned from their reference videos, pictures or links.
The guide text travels with the job, so Claude in the cloud knows what each one means. Each content type (devotional, history…) can have a style of its own."""
import re, shutil, subprocess, time
from pathlib import Path
import yaml
from . import core


STYLES = {  # id: (name on the button, how it should look)
 "cartoon3d": ("3D Cartoon", "smooth, rounded 3D cartoon people and props, soft light, bright colours"),
 "explainer3d": ("3D Explainer", "clean 3D objects on a plain studio floor, one idea per shot, parts separate and label themselves"),
 "xray3d": ("3D X-Ray", "a 3D object turns see-through so its glowing inner parts show; dark background, thin rim light"),
 "macro3d": ("3D Macro", "extreme close-ups of small 3D things, shallow focus, slow camera moves, rich surface detail"),
 "voxel": ("Voxel World", "everything built from small cubes, isometric or low camera, soft shadows"),
 "lowpoly": ("Low Poly Neon 3D", "faceted low-poly shapes, dark scene, neon edges and coloured light"),
 "sprite3d": ("HD Pixel Sprite 3D", "flat pixel-art characters standing in a 3D scene with depth, light and shadow"),
 "physics": ("Physics Test", "objects fall, stack, roll and collide to make the point; positions computed from time alone"),
 "diorama": ("Cardboard Diorama", "a small cardboard stage: corrugated edges, layered card, tape, warm lamp light"),
 "papercraft": ("Papercraft", "folded-paper models with visible creases and flaps, pastel card colours"),
 "cutout": ("Paper Cutout Puppet", "flat paper figures with pinned joints, slight drop shadows, jerky puppet movement"),
 "handpuppet": ("Hand Puppet Theatre", "felt hand puppets popping up in a small curtained stage"),
 "clay": ("Stop Motion Clay", "soft clay figures with fingerprints, movement held at 12 poses a second"),
 "shadow": ("Coloured Shadow Puppetry", "translucent, richly coloured leather-puppet shadows with punched patterns on a glowing cloth screen"),
 "stick": ("Stick Figure Story", "simple stick people with big expressions and gestures on plain paper, fast comic timing"),
 "whiteboard": ("Whiteboard Explainer", "marker lines draw themselves on a white board as they are spoken about"),
 "chalkboard": ("Chalkboard", "dusty chalk drawings and lettering that draw themselves on a dark board"),
 "sketchnote": ("Sketchnote", "a notebook page filling up with doodles, arrows, boxes and hand lettering"),
 "ink": ("Ink Sketch", "loose black ink lines with washes, lines that wobble slightly"),
 "glow": ("Glow Sketch", "glowing lines drawing themselves on black, soft bloom, sparks at the tip"),
 "blueprint": ("Blueprint", "white technical lines, measurements and callouts on blue grid paper"),
 "newspaper": ("Newspaper", "old newsprint: headlines, halftone pictures and columns, camera moving over the page"),
 "comic": ("Comic Pop", "bold outlines, halftone dots, panels and action bursts in strong colours"),
 "flat": ("Flat Vector", "clean flat shapes, limited palette, smooth easing"),
 "toon": ("Toon Story", "expressive 2D cartoon people with thick outlines, squash and stretch, painted backgrounds"),
 "limited": ("Limited Animation", "strong still drawings with only mouths, eyes and hands moving, bold cuts"),
 "woodcut": ("Woodcut Print", "carved black lines, two or three ink colours, slightly off-register print texture"),
 "silent": ("Silent Film", "black and white with grain, flicker and vignette, title cards, exaggerated acting"),
 "pixel": ("Pixel Art", "low-resolution pixel scenes scaled up without smoothing, small fixed palette"),
 "arcade": ("Arcade Pixel", "a retro game screen: score, lives, levels and bouncing pixel characters"),
 "darkpixel": ("Dark Pixel Grunge", "moody dark pixel art, muted colours, dirt, rain and flickering light"),
 "counter": ("Minimal Counter Story", "an almost empty screen where one large number or word changes and tells the story"),
 "mindshort": ("Mind Short", "one surreal picture per thought, morphing into the next, calm dark background"),
}
HOUSE = {  # looks from finished reels; their pictures are in house/<id>/ and go to the cloud with every job, like the references of an own style
 "painted": ("Painted Legend", "hand-painted 2D storybook in watercolour. Flat washes with soft paper grain, edges pooled darker in deep plum, warm light on one side of every shape. Rich gradient skies (indigo night, hot orange noon, gold sunrise) with wide sun rays behind the hero, floating gold sparks and petals. One large hero in the centre, simple rounded shapes, big expressive eyes, gold ornaments. Slow push-ins, hills and rivers in layers. Keep the grain light so faces and colours stay clean."),
 "wheel": ("Turning World", "one painted world on a giant slowly turning wheel. The wheel fills the lower half: glowing hub, orange spokes, grassy teal rim. Houses, fields, temples, trees and small people stand upright on the rim and pass over the top as the story moves on; the camera stays still. Watercolour washes with plum edges, sky changing from starry indigo to pink and orange, big moon or sun behind. No cuts, and the last frame meets the first so it loops."),
 "paper": ("Paper Story", "everything cut from thick coloured paper: visible paper grain, thin pale cut edges, soft drop shadows between the layers. Gentle Indian street colours: cream, teal, brick, mustard, dusty pink. Side view like a small stage: road in front, houses, hills and sun as separate layers sliding at different speeds. People have simple flat faces and jointed limbs. Change scenes by a paper leaf, bus or sheet crossing the whole screen. Never put a paper frame around the picture."),
 "poster": ("Mysuru Poster", "an old Indian matchbox or trade poster come alive. Ornate double border in deep red, gold and teal with flower medallions in the corners and a ribbon banner on top, kept in every shot. Inside: sunburst rays, a pale round sun, one bold centred subject with symmetrical props, flat colour with fine engraved shading lines and slight print texture. Lettering is chunky cream with an offset shadow. Scenes change by one poster card sliding over the next."),
 "sticker": ("Sticker Cutout", "flat 2D cartoon stickers. Every character and object has a thick off-white cut border and a small drop shadow, as if stuck on the page. Cheerful flat colours over simple backgrounds: sunburst, night sky, street, green board. Big round eyes, thick moustaches, objects with faces. Things pop in with a bounce, hang from strings or slide on a stick. Labels are white torn-paper strips with dark red words."),
 "monument": ("Torn Paper 3D", "a small 3D model world with matte, faceted, paper-like surfaces and soft real shadows. Monuments, boards and animals are built from many simple blocks with accurate, countable detail. Muted sand, green, brick and cream, or deep red and black for danger. Low heroic camera, slow orbits, pieces assembling or flying apart. Titles sit on slightly tilted torn-paper labels in red, green or black with a thin gold line."),
 "soft3d": ("Glossy 3D Toon", "soft, glossy 3D cartoon with round toy-like people, foods and things that have big white eyes, thick brows and small arms. Smooth plastic or doughy surfaces, coloured studio light, rim light and shallow background blur. Strong single-colour sets: blue room, purple boxing ring, teal sofa. Exaggerated faces, squash and stretch, quick comic timing, close-ups on reactions. Never use clay fingerprints."),
 "stage": ("Oil Lamp Theatre", "a dark wooden folk stage with a scalloped arch and an amber cloth glowing from behind like oil-lamp light. Flat, richly patterned figures on thin rods, in deep red, black, gold and leaf green, with fine punched ornament. Burning brass lamps, floating embers, dark heads of the audience along the bottom. Figures turn, sway and dance to the drum; the cloth's colour changes with the mood. Ritual costumes are shown accurately and with respect."),
 "creature": ("Fantasy 3D", "a glowing underground or underwater 3D world with vegetable and animal characters, never people. Rich film-like surfaces: ribs, scales, leaves, wet highlights. Huge shiny coloured eyes, wide mouths, crowns and marigold garlands. Teal light from behind, purple and pink accents, drifting specks, dark rocks framing the picture. Close and medium shots, strong faces, fast funny dialogue, a surprise in the last shot."),
}
OLD = {"cartoon 3d": "cartoon3d", "clay": "clay", "comic": "comic", "newspaper": "newspaper", "paper cutout": "cutout", "cutout": "cutout", "shadow puppet": "shadow", "stick figure": "stick", "low poly": "lowpoly", "x ray": "xray3d",
       "diorama": "diorama", "whiteboard": "whiteboard", "chalk": "chalkboard", "woodcut": "woodcut", "arcade": "arcade", "voxel": "voxel", "hand puppet": "handpuppet", "flat": "flat", "3d": "cartoon3d", "cartoon": "cartoon3d", "pixel": "pixel"}

TYPES = {  # content types the idea agents sort every idea into; the owner can add more on the setup page
 "devotional": "Devotional and gods", "history": "History and kings", "festival": "Festivals", "food": "Food", "language": "Words and sayings",
 "places": "Places and travel", "arts": "Folk arts and music", "science": "Science and how things work", "story": "Stories and folk tales",
 "comedy": "Comedy and skits", "news": "News and facts", "other": "Anything else"}


def _plain(x): return " " + re.sub(r"[^\w]+", " ", str(x).lower()).strip() + " "


# ---- the owner's own styles and content types, kept in the data folder ----
def _dir(): return core.DATA / "styles"
def _file(): return core.DATA / "styles.yaml"


def _load():
    f = _file(); d = (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}
    return {"own": d.get("own") or {}, "types": d.get("types") or {}, "labels": d.get("labels") or {}}


def _save(d):
    core.DATA.mkdir(parents=True, exist_ok=True); f = _file(); tmp = f.with_suffix(".tmp")
    tmp.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False)); tmp.replace(f)


def own(): return _load()["own"]


def library():
    """Every style in a fixed order: built-in first, then the looks from finished reels, then the owner's in the order they were made. id -> (name, guide)."""
    return {**STYLES, **HOUSE, **{k: (v["name"], v["guide"]) for k, v in sorted(own().items(), key=lambda x: x[1].get("made", 0))}}


def numbered(): return list(enumerate(library(), 1))


def _words():
    lib = library(); mine = {_plain(v["name"]): k for k, v in own().items()}
    pairs = [(_plain(n), k) for k, (n, _) in lib.items()] + [(_plain(w), k) for w, k in OLD.items()] + list(mine.items())
    return sorted(pairs, key=lambda x: -len(x[0]))


def find(text):
    """The style named in some text (its id, its name or its number in /styles), longest name first, or None."""
    text = str(text or "").strip(); lib = library()
    if text in lib: return text
    if text.isdigit(): return dict(numbered()).get(int(text))
    t = _plain(text); return next((k for w, k in _words() if w in t), None)


def is_own(s): return s in own()


def name(s): return library()[s][0] if s in library() else str(s)[:60]


def guide(s): return library()[s][1] if s in library() else f"the owner's own words: {s}"


def kinds(s): return [k for k, v in _load()["types"].items() if v == s]


def menu():
    out = []
    for k, (n, g) in library().items():
        made = kinds(k); out.append(f"- {k}: {n}, {g}" + (f" (the owner's choice for {', '.join(made)} videos)" if made else "") + (" (the owner's own style)" if is_own(k) else ""))
    return "\n".join(out)


def types():
    d = _load(); labels = {**TYPES, **d["labels"]}
    return [{"id": k, "label": v, "style": d["types"].get(k) if d["types"].get(k) in library() else None} for k, v in labels.items()]


def type_ids(): return [t["id"] for t in types()]


def for_kind(kind):
    s = _load()["types"].get(kind); return s if s in library() else None


def set_type(kind, style):
    d = _load()
    if kind not in {**TYPES, **d["labels"]}: raise ValueError("No such content type.")
    if style and style not in library(): raise ValueError("No such style.")
    if style: d["types"][kind] = style
    else: d["types"].pop(kind, None)
    _save(d)


def add_type(label):
    label = str(label).strip()[:40]; kid = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:24]
    if not label or not kid: raise ValueError("Give the content type a name in English letters, for example: Song tributes.")
    d = _load()
    if kid in TYPES or kid in d["labels"]: raise ValueError("That content type already exists.")
    d["labels"][kid] = label; _save(d); return kid


def remove_type(kind):
    d = _load()
    if kind in TYPES: raise ValueError("Built-in content types stay; set it to 'Claude picks' instead.")
    d["labels"].pop(kind, None); d["types"].pop(kind, None); _save(d)


def _new_id(name):
    base = "my_" + (re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")[:18] or "style"); lib = library(); k, n = base, 2
    while k in lib: k, n = f"{base}{n}", n + 1
    return k


def save_own(name, guide_text, refs, for_kinds=(), replace=None):
    """Keeps a style Claude learned: its guide, up to 6 reference pictures and the content types it is for. Returns its id."""
    name = str(name).strip()[:40] or "My style"; d = _load()
    sid = replace if replace in d["own"] else _new_id(name)
    folder = _dir() / sid; tmp = folder.with_name(sid + ".tmp"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    from PIL import Image, ImageOps
    kept = 0
    for p in list(refs)[:6]:
        try: ImageOps.contain(Image.open(p).convert("RGB"), (1080, 1440)).save(tmp / f"ref-{kept + 1}.jpg", "JPEG", quality=88); kept += 1
        except Exception as e: core.log("styles", f"skipped a reference picture: {e!r}")
    if not kept: shutil.rmtree(tmp); raise ValueError("None of the references could be read as a picture.")
    shutil.rmtree(folder, ignore_errors=True); tmp.rename(folder)
    d["own"][sid] = {"name": name, "guide": str(guide_text).strip()[:1500], "made": d["own"].get(sid, {}).get("made") or time.time()}
    for k in for_kinds:
        if k in {**TYPES, **d["labels"]}: d["types"][k] = sid
    _save(d); return sid


def delete_own(sid):
    d = _load()
    if sid not in d["own"]: raise ValueError("No such style of yours.")
    d["own"].pop(sid); d["types"] = {k: v for k, v in d["types"].items() if v != sid}; _save(d); shutil.rmtree(_dir() / sid, ignore_errors=True)


def refs(sid):
    folder = _dir() / sid if is_own(sid) else core.ROOT / "reelagents/house" / sid if sid in HOUSE else None
    return sorted(folder.glob("ref-*.jpg")) if folder else []


# ---- pictures ----
def note_made(style, video):
    """Keeps a still from a finished video, so the style's tile shows a real result from now on."""
    if style not in library() or not Path(video).exists(): return
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video)], capture_output=True, text=True, timeout=60).stdout or 0)
        f = _dir() / style / "made.jpg"; f.parent.mkdir(parents=True, exist_ok=True); tmp = f.with_suffix(".tmp.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur * 0.4:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=540:-2", "-q:v", "3", str(tmp)], check=True, timeout=120)
        tmp.replace(f)
    except Exception as e: core.log("styles", f"no still for {style}: {e!r}")


def preview(sid, own_refs_ok=True):
    """The picture for a style's tile: a still from a video made in it, else the owner's first reference, else the drawn sample."""
    made = _dir() / sid / "made.jpg"
    if made.exists(): return made
    if own_refs_ok and refs(sid): return refs(sid)[0]
    from . import samples
    return samples.sample(sid)


def picture_kind(sid):
    if (_dir() / sid / "made.jpg").exists(): return "made"
    return "reference" if refs(sid) else "sample"


def grid_pages(ids=None, per=9):
    """Pictures of the styles, 9 to a page, for /styles. Returns the files."""
    from . import samples
    lib = library(); nums = {k: n for n, k in numbered()}; ids = [k for k in (ids or lib) if k in lib]
    labels = {t["style"]: t["label"] for t in types() if t["style"]}
    out = _dir() / "_grid"; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    files = []
    for p in range(0, len(ids), per):
        chunk = ids[p:p + per]
        items = [(nums[k], lib[k][0], preview(k), labels.get(k) or ("yours" if is_own(k) else None)) for k in chunk]
        title = f"Styles {nums[chunk[0]]}-{nums[chunk[-1]]}" if len(ids) > 1 else lib[chunk[0]][0]
        f = out / f"page-{p // per + 1}.jpg"; samples.grid(items, 3, title).save(f, "JPEG", quality=85); files.append(f)
    return files


def sheet(sid):
    """One style bigger: its picture and up to 3 more references side by side."""
    from PIL import Image, ImageOps
    pics = ([_dir() / sid / "made.jpg"] if (_dir() / sid / "made.jpg").exists() else []) + refs(sid)
    pics = (pics or [preview(sid)])[:4]; w, h = 540, 720
    img = Image.new("RGB", (w * min(2, len(pics)), h * (2 if len(pics) > 2 else 1)), (24, 24, 32))
    for i, p in enumerate(pics): img.paste(ImageOps.fit(Image.open(p).convert("RGB"), (w, h)), ((i % 2) * w, (i // 2) * h))
    f = _dir() / "_grid" / f"one-{sid}.jpg"; f.parent.mkdir(parents=True, exist_ok=True); img.save(f, "JPEG", quality=86); return f
