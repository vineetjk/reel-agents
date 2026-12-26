"""The looks a video can have. The guide text travels with the job, so Claude in the cloud knows what each one means."""
import re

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
OLD = {"cartoon 3d": "cartoon3d", "clay": "clay", "comic": "comic", "newspaper": "newspaper", "paper cutout": "cutout", "cutout": "cutout", "shadow puppet": "shadow", "stick figure": "stick", "low poly": "lowpoly", "x ray": "xray3d",
       "diorama": "diorama", "whiteboard": "whiteboard", "chalk": "chalkboard", "woodcut": "woodcut", "arcade": "arcade", "voxel": "voxel", "hand puppet": "handpuppet", "flat": "flat", "3d": "cartoon3d", "cartoon": "cartoon3d", "pixel": "pixel"}


def _plain(x): return " " + re.sub(r"[^\w]+", " ", str(x).lower()).strip() + " "


WORDS = sorted([(_plain(n), k) for k, (n, _) in STYLES.items()] + [(_plain(w), k) for w, k in OLD.items()], key=lambda x: -len(x[0]))


def find(text):
    """The style named in some text, longest name first, or None."""
    if text in STYLES: return text
    t = _plain(text); return next((k for w, k in WORDS if w in t), None)


def name(s): return STYLES[s][0] if s in STYLES else str(s)[:60]


def guide(s): return STYLES[s][1] if s in STYLES else f"the owner's own words: {s}"


def menu(): return "\n".join(f"- {k}: {n}, {g}" for k, (n, g) in STYLES.items())
