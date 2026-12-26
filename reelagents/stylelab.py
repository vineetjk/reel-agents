"""Teaching the studio a new style over Telegram: /newstyle Devotional, then videos, pictures or links, then /done.
Claude looks at frames from the references, writes a style guide, and the owner saves it. Saved styles live in the data folder (see styles.py)."""
import re, shutil, subprocess, time
import requests
from . import brain, core, styles, telegram as tg
from .telegram import esc

URL = re.compile(r"https?://[^\s<>\"']+")
MAX_PICS = 12


def folder(): return core.DATA / "styles" / "_new"
def state(): return core.kv("newstyle")
def active(): return bool(state())


def start(name=""):
    shutil.rmtree(folder(), ignore_errors=True); folder().mkdir(parents=True)
    core.set_kv("newstyle", {"name": str(name).strip()[:40], "links": [], "notes": "", "since": time.time()}); core.set_kv("newstyle_draft", None)
    tg.say(f"🎨 Let's learn {'<b>' + esc(name) + '</b>' if name else 'a new style'}. Send me 1 to 5 examples of the look: videos, pictures or links.\n"
           "Videos and pictures work best. Instagram often blocks reading reels from a link, so if a link doesn't work, send the video itself.\n"
           "You can also describe the look in words. Send /done when you've sent them all, or /cancel.")


def cancel():
    core.set_kv("newstyle", None); core.set_kv("newstyle_draft", None); shutil.rmtree(folder(), ignore_errors=True)


def _pics(): return sorted(folder().glob("*.jpg"))


def _frames(video, n=6):
    """Pulls n evenly spaced frames out of a reference video."""
    start_at = len(_pics())
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video)], capture_output=True, text=True, timeout=60).stdout or 0)
    except (ValueError, subprocess.TimeoutExpired): dur = 0
    if dur <= 0: raise ValueError("I couldn't read that video.")
    for k in range(n):
        if len(_pics()) >= MAX_PICS: break
        out = folder() / f"ref-{start_at + k + 1:02d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur * (k + 0.5) / n:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale='min(720,iw)':-2", "-q:v", "3", str(out)], timeout=120)
    return len(_pics()) - start_at


def _picture(src):
    from PIL import Image, ImageOps
    out = folder() / f"ref-{len(_pics()) + 1:02d}.jpg"
    ImageOps.contain(Image.open(src).convert("RGB"), (1080, 1440)).save(out, "JPEG", quality=88); return 1


def add_file(path, mime):
    """A video or picture the owner sent while teaching a style."""
    if len(_pics()) >= MAX_PICS: return tg.say(f"I have {MAX_PICS} pictures already, which is plenty. Send /done.")
    try: n = _frames(path) if mime.startswith("video/") else _picture(path)
    except Exception as e: return tg.say(f"⚠️ I couldn't use that file: {esc(str(e)[:200])}")
    finally: path.unlink(missing_ok=True)
    tg.say(f"👍 Got {n} {'frames' if n != 1 else 'picture'} ({len(_pics())} so far). Send more, or /done.")


def _download_video(url, dest):
    """Only when yt-dlp happens to be installed; most pages need it to give up their video."""
    tool = core.find_tool("yt-dlp")
    if not tool: return False
    r = subprocess.run([tool, "-q", "--no-playlist", "--max-filesize", "60M", "-f", "mp4/best[height<=720]/best", "-o", str(dest), url], capture_output=True, timeout=300)
    return r.returncode == 0 and dest.exists()


def add_text(text):
    """Links are fetched where possible; other words describe the look."""
    s = state(); urls = URL.findall(text); words = URL.sub("", text).strip()
    got = []
    for u in urls[:5]:
        try:
            r = requests.get(u, timeout=30, stream=True, headers={"User-Agent": "reel-agents"})
            kind = r.headers.get("content-type", "")
            if r.ok and kind.startswith("image/") and int(r.headers.get("content-length") or 0) < 20e6:
                tmp = folder() / "download.img"; tmp.write_bytes(r.content); _picture(tmp); tmp.unlink(); got.append("a picture"); continue
            if r.ok and kind.startswith("video/") and int(r.headers.get("content-length") or 0) < 60e6:
                tmp = folder() / "download.mp4"; tmp.write_bytes(r.content); got.append(f"{_frames(tmp)} frames"); tmp.unlink(); continue
            r.close()
            tmp = folder() / "download.mp4"
            if _download_video(u, tmp): got.append(f"{_frames(tmp)} frames from the video"); tmp.unlink(missing_ok=True); continue
        except Exception as e: core.log("newstyle", f"link: {e!r}")
        s["links"].append(u); got.append("the link, for Claude to open")
    if words and not urls or len(words) > 12: s["notes"] = (s["notes"] + " " + words).strip()[:600]
    core.set_kv("newstyle", s)
    tg.say(("👍 Got " + ", ".join(got) + ". " if got else "👍 Noted. ") + "Send more, or /done.")


def done():
    s = state()
    if not s: return tg.say("There's no style being learned. Start with /newstyle and a name, for example: /newstyle Devotional")
    if not _pics() and not s["links"]: return tg.say("Send at least one video, picture or link that shows the look first. (/cancel to stop)")
    tg.say("🔎 Studying the look. This takes a minute or two.")
    r = brain.study_style(folder(), s["links"], s["name"], s["notes"])
    if not r.get("ok"): return tg.say(f"⚠️ I couldn't learn a look from that: {esc(r.get('problem') or 'too little to go on')}. Send a video or pictures instead, then /done again.")
    kinds = [k for k in r.get("kinds", []) if k in styles.type_ids()]
    draft = {"name": s["name"] or r["name"], "guide": r["guide"], "kinds": kinds}
    core.set_kv("newstyle_draft", draft)
    labels = {t["id"]: t["label"] for t in styles.types()}; replace = next((k for k, v in styles.own().items() if v["name"].lower() == draft["name"].lower()), None)
    text = (f"🎨 <b>{esc(draft['name'])}</b>\n{esc(r['summary'])}\n\n<b>How I'd draw it:</b> {esc(draft['guide'])}\n\n"
            + (f"<b>I'd use it for:</b> {esc(', '.join(labels[k] for k in kinds))} videos. You can change this with /types.\n" if kinds else "")
            + ("This replaces your style with the same name.\n" if replace else "") + "Save it?")
    pics = _pics()
    if pics:
        from PIL import Image, ImageOps
        sheet = folder() / "sheet.jpg"; four = pics[:: max(1, len(pics) // 4)][:4]; w, h = 540, 720
        img = Image.new("RGB", (w * min(2, len(four)), h * (2 if len(four) > 2 else 1)), (24, 24, 32))
        for i, p in enumerate(four): img.paste(ImageOps.fit(Image.open(p).convert("RGB"), (w, h)), ((i % 2) * w, (i // 2) * h))
        img.save(sheet, "JPEG", quality=85); tg.photo(sheet, "The references I studied"); sheet.unlink()
    tg.say(text, buttons=tg.keys([(f"✅ Save {draft['name'][:30]}", "nstyle:save:0")], [("🔁 Study again", "nstyle:again:0"), ("❌ Cancel", "nstyle:no:0")]))


def save():
    d, s = core.kv("newstyle_draft"), state()
    if not d or not s: return "Already handled"
    replace = next((k for k, v in styles.own().items() if v["name"].lower() == d["name"].lower()), None)
    pics = _pics()
    if not pics:  # learned from links alone: keep the guide with a drawn card as its picture
        from PIL import Image, ImageDraw
        from .samples import font
        img = Image.new("RGB", (600, 800), (40, 36, 60)); dr = ImageDraw.Draw(img); dr.text((300, 380), d["name"], font=font(56, d["name"]), fill="white", anchor="mm")
        dr.text((300, 450), "picture after the first video", font=font(26), fill=(190, 185, 215), anchor="mm"); img.save(folder() / "ref-01.jpg"); pics = _pics()
    sid = styles.save_own(d["name"], d["guide"], pics, d["kinds"], replace=replace)
    cancel(); n = dict((k, n) for n, k in styles.numbered())[sid]
    tg.say(f"✅ Saved <b>{esc(d['name'])}</b> as style {n}. Use it with <i>2 in {esc(d['name'])}</i>, or see it with /styles {n}." +
           (f" Ideas that are {esc(', '.join(d['kinds']))} will use it." if d["kinds"] else " Link it to a kind of video with /types."))
    return "Saved"


def on_button(act):
    if act == "save": return save()
    if act == "no": cancel(); return "Cancelled"
    if act == "again":
        if not state(): return "Already handled"
        from .bot import background
        background(done); return "Studying again"
    return ""


def show(arg=""):
    """/styles: pictures of every style; /styles 12 or /styles pixel art: one bigger, with how it is drawn."""
    arg = arg.strip()
    if arg:
        sid = styles.find(arg)
        if not sid: return tg.say(f"I don't know a style called {esc(arg)}. /styles shows them all.")
        n = dict((k, n) for n, k in styles.numbered())[sid]; kinds = [t["label"] for t in styles.types() if t["style"] == sid]
        kind = {"made": "a frame from a video made in it", "reference": "your references", "sample": "a sample sketch of the look"}[styles.picture_kind(sid)]
        tg.photo(styles.sheet(sid), f"{n}. {styles.name(sid)}"[:1000])
        return tg.say(f"<b>{n}. {esc(styles.name(sid))}</b>{' (yours)' if styles.is_own(sid) else ''}\n{esc(styles.guide(sid))}\n\n<i>The picture is {kind}.</i>"
                      + (f"\nUsed for: {esc(', '.join(kinds))} videos." if kinds else ""))
    tg.album(styles.grid_pages(), "Every style, numbered. Tiles show a frame from your own video once one is made in that style; until then, a sample sketch of the look.")
    mine = [f"{n}. {esc(styles.name(k))}" for n, k in styles.numbered() if styles.is_own(k)]
    tg.say("See one bigger with <i>/styles 12</i>. Pick one for an idea with <i>2 in 12</i> or <i>2 in pixel art</i>.\n"
           + (f"<b>Your styles:</b> {', '.join(mine)}\n" if mine else "Teach me your own with <i>/newstyle Devotional</i>.\n") + "/types shows which style each kind of video uses.")


def show_types(arg=""):
    """/types: the style for each content type. /types devotional 34 sets one; /types devotional none lets Claude pick."""
    parts = arg.split(None, 1)
    if len(parts) == 2:
        kind = next((t["id"] for t in styles.types() if parts[0].lower() in (t["id"], t["label"].lower())), None)
        if not kind: return tg.say("I don't know that kind of video. Send /types to see them.")
        style = None if parts[1].strip().lower() in ("none", "auto", "claude", "off") else styles.find(parts[1])
        if parts[1].strip().lower() not in ("none", "auto", "claude", "off") and not style: return tg.say(f"I don't know a style called {esc(parts[1])}. /styles shows them all.")
        styles.set_type(kind, style)
        return tg.say(f"👍 {esc(kind)} videos now use {esc(styles.name(style)) if style else 'the style Claude thinks suits each story'}.")
    nums = dict((k, n) for n, k in styles.numbered())
    rows = [f"• {esc(t['label'])} ({t['id']}): " + (f"<b>{nums[t['style']]}. {esc(styles.name(t['style']))}</b>" if t["style"] else "Claude picks") for t in styles.types()]
    tg.say("<b>Style for each kind of video</b>\n" + "\n".join(rows) + "\n\nChange one with <i>/types devotional 34</i> (a style's number or name), or <i>/types devotional none</i>.")


def caption_name(text):
    """A file sent with a caption such as "new style Devotional" or "save as Devotional style" starts a new style; returns its name or None."""
    m = re.fullmatch(r"\s*(?:new\s+style|save\s+(?:this\s+)?as|learn\s+(?:this\s+)?style(?:\s+as)?|style)\s*[:\-–]?\s*(.*?)\s*(?:style)?\s*", text or "", re.I | re.S)
    return None if not m else (m[1] or "")
