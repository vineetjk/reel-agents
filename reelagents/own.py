"""Your own videos: they arrive in data/inbox, get checked and converted, and are posted at the time you choose.

Telegram, the upload page and Claude on the Pi all just put a file in the inbox (plus an optional .txt with your words),
so a restart in the middle loses nothing."""
import json, shutil, subprocess, time, uuid
from datetime import datetime, timedelta
from pathlib import Path
from . import brain, core, telegram as tg
from .core import one, q, set_video, vdir
from .telegram import esc
from .voice import ff

TYPES = (".mp4", ".mov", ".m4v", ".webm", ".mkv")
PLATFORMS = ("instagram", "facebook", "youtube")
LATE = 3 * 3600  # a post that is later than this is asked about first
_sizes = {}


# ---- the inbox ----
def inbox():
    d = core.DATA / "inbox"; d.mkdir(parents=True, exist_ok=True); return d


def new_name(name="video.mp4"):
    """A safe name in the inbox; the owner's file name only decides the file type."""
    ext = Path(name).suffix.lower()
    if ext not in TYPES: raise ValueError("I can take these video files: " + ", ".join(TYPES))
    return inbox() / f"{int(time.time())}-{uuid.uuid4().hex[:8]}{ext}"


def deliver(part, dest, text=""):
    """The note goes first and the video is renamed last, so the watcher never sees half a delivery."""
    if text.strip(): dest.with_suffix(".txt").write_text(text.strip())
    Path(part).replace(dest)


def watch():
    """Runs every few seconds. A file is taken once its size has stopped changing."""
    for f in sorted(inbox().iterdir()):
        if f.suffix.lower() not in TYPES or not f.is_file(): continue
        size = f.stat().st_size
        if not size or _sizes.get(f.name) != size: _sizes[f.name] = size; continue
        _sizes.pop(f.name, None); note = f.with_suffix(".txt"); text = note.read_text() if note.exists() else ""
        try: take_in(f, text)
        except Exception as e:
            core.log("inbox", f.name, repr(e)); bad = inbox() / "failed"; bad.mkdir(exist_ok=True); f.replace(bad / f.name)
            tg.say(f"⚠️ I couldn't use that video: {esc(str(e)[:300])}")
        note.unlink(missing_ok=True)


def take_in(f, text=""):
    i = q("INSERT INTO videos(channel,title,state,created) VALUES('','New video','intake',?)", time.time())
    try:
        info = prepare(f, vdir(i) / "video.mp4")
        ff("-ss", min(1, info["seconds"] / 2), "-i", vdir(i) / "video.mp4", "-frames:v", 1, "-vf", "scale=720:-2", vdir(i) / "still.jpg")
    except Exception:
        q("DELETE FROM videos WHERE id=?", i); shutil.rmtree(vdir(i), ignore_errors=True); raise
    set_video(i, state="draft"); f.unlink()
    long = "\n⚠️ Longer than 3 minutes, so YouTube will not treat it as a Short." if info["seconds"] > 180 else ""
    tg.photo(vdir(i) / "still.jpg", f"🎬 Got it: video #{i}, {info['seconds']:.0f} s, {info['width']}×{info['height']}{long}")
    if text.strip(): plan(i, text)
    else: ask_for_plan(i)
    return i


def ask_for_plan(i, why=""):
    core.set_kv("waiting", ["own", i])
    tg.say(f"{esc(why) + chr(10) if why else ''}What is #{i} about, and when and where should it go? For example: <i>Mysuru Dasara facts, tomorrow 7pm, Instagram and YouTube</i>.\nNo time given means the next free slot. Later on, /edit {i} and your words does the same.")


# ---- file checks (Instagram's limits are the tightest: 3 s to 15 min, 23-60 fps, 1920 px wide, 300 MB) ----
def probe(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)], capture_output=True, text=True, timeout=120)
    return json.loads(r.stdout or "{}")


def prepare(src, out):
    """Copies the streams when they are fine already and converts only what the platforms would refuse."""
    p = probe(src); streams = p.get("streams", [])
    v = next((s for s in streams if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not v: raise ValueError("there is no picture in that file")
    secs = float(p["format"].get("duration") or 0)
    if not 3 <= secs <= 900: raise ValueError(f"it is {secs:.0f} seconds long; Instagram takes 3 seconds to 15 minutes")
    n, d = (v.get("avg_frame_rate") or "0/1").split("/"); fps = float(n) / float(d) if float(d) else 0
    rate = 23 <= fps <= 60.01
    cmd = ["-i", src] + ([] if a else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]) + ["-map", f"0:{v['index']}", "-map", f"0:{a['index']}" if a else "1:a"]
    if v["codec_name"] == "h264" and v.get("pix_fmt") == "yuv420p" and max(v["width"], v["height"]) <= 1920 and rate: cmd += ["-c:v", "copy"]
    else:
        cmd += ["-vf", "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2" + ("" if rate else ",fps=30"),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", 20, "-pix_fmt", "yuv420p"]
    if a and a["codec_name"] == "aac" and int(a.get("sample_rate", 0)) <= 48000 and a.get("channels", 9) <= 2: cmd += ["-c:a", "copy"]
    else: cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", 48000, "-ac", 2]
    ff(*cmd, "-t", f"{secs:.3f}", "-map_metadata", -1, "-movflags", "+faststart", out)
    if out.stat().st_size > 295e6: raise ValueError("it is over Instagram's 300 MB limit; please export it smaller")
    done = next(s for s in probe(out)["streams"] if s["codec_type"] == "video")
    return {"seconds": secs, "width": done["width"], "height": done["height"]}


def preview(vid):
    """Bots can send at most 50 MB, so a bigger video gets a small copy for looking at."""
    f = vdir(vid) / "video.mp4"
    if not f.exists() or f.stat().st_size <= 48e6: return f, False
    p = vdir(vid) / "preview.mp4"
    if not p.exists():
        kbps = min(1500, int(44e6 * 8 / 1000 / float(probe(f)["format"]["duration"])) - 96)
        ff("-i", f, "-vf", "scale=-2:'min(960,ih)'", "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k", "-bufsize", f"{kbps}k", "-c:a", "aac", "-b:a", "96k", p)
    return p, True


# ---- what, where and when ----
def on(c):
    return [p for p in PLATFORMS if (c.get("platforms") or {}).get(p, "off") != "off"]


def when_text(due):
    return f"{datetime.fromtimestamp(due, core.now().tzinfo):%a %d %b, %H:%M}" if due else "next free slot"


def next_free(c, vid=0):
    """The page's next posting time that no other scheduled video has."""
    now = core.now(); taken = {round(r["due"] / 60) for r in q("SELECT due FROM videos WHERE channel=? AND state='ready' AND due IS NOT NULL AND id<>?", c["id"], vid)}
    skip = one("SELECT COUNT(*) n FROM videos WHERE channel=? AND state='ready' AND due IS NULL AND id<>?", c["id"], vid)["n"]  # older videos still waiting in line
    for day in (now + timedelta(days=n) for n in range(400)):
        if core.DAYS[day.weekday()] not in c["schedule"]["days"]: continue
        for t in sorted(map(str, c["schedule"]["times"])):
            s = day.replace(hour=int(t[:2]), minute=int(t[3:]), second=0, microsecond=0).timestamp()
            if s <= now.timestamp() + 60 or round(s / 60) in taken: continue
            if not skip: return s
            skip -= 1


def booked(v, c):
    """The video's own time while it is still ahead, otherwise the next free slot."""
    return v["due"] if v["due"] and v["due"] > core.now().timestamp() else next_free(c, v["id"])


def schedule(v, due, *states):
    """Books the video once; a second tap does nothing."""
    if not q(f"UPDATE videos SET state='ready', due=?, ready_at=? WHERE id=? AND state IN ({','.join('?' * len(states))})", due, time.time(), v["id"], *states): return "Already handled"
    tg.say(f"📅 <b>#{v['id']} {esc(v['title'])}</b> is scheduled for {when_text(due)}.\nTo move it: <code>/edit {v['id']} tomorrow 8pm</code>", v["channel"]); return f"Scheduled: {when_text(due)}"


def read_time(s, now):
    """'' = next free slot, 'now' = at once, otherwise local date and time."""
    if not s: return None
    if s == "now": return now.timestamp()
    t = datetime.fromisoformat(s); t = t.replace(tzinfo=now.tzinfo) if t.tzinfo is None else t
    if t.timestamp() < now.timestamp() - 120: raise ValueError(f"{t:%a %d %b, %H:%M} has already passed.")
    return t.timestamp()


def plan(i, text):
    """Turns the owner's words into a draft card. Nothing is scheduled until the card's button is pressed."""
    v = one("SELECT * FROM videos WHERE id=? AND state IN ('draft','review','ready')", i)
    if not v: return tg.say(f"#{i} has already moved on, so I left it alone.")
    chans, old, note = core.channels(), json.loads(v["script"]) if v["script"] else None, ""
    if not chans: return tg.say("There are no pages yet. Tell me about one first, then send this again.")
    before = {"page": v["channel"], "when": f"{datetime.fromtimestamp(v['due'], core.now().tzinfo):%Y-%m-%dT%H:%M}" if v["due"] else "", "platforms": json.loads(v["only"] or "[]"),
              **{k: old[k] for k in ("title", "caption", "hashtags")}} if old else None
    try: r = brain.plan_post(text, chans, before)
    except brain.Busy as e:
        core.log("plan", repr(e))
        if old: return tg.say("⏳ Claude is not available right now, so I changed nothing. Please try again later.")
        r = {"page": "", "when": "", "platforms": [], "title": text.split("\n")[0][:90], "caption": text, "hashtags": []}
        note = "Claude is not available, so your words are the caption and there is no set time."
    cid = r["page"] if r["page"] in chans else next(iter(chans)) if len(chans) == 1 else v["channel"]
    if cid not in chans: return ask_for_plan(i, f"Which page is it for? {', '.join(chans)}.")
    try: due = read_time(r["when"].strip(), core.now())
    except ValueError as e: return ask_for_plan(i, f"I need another time. {e}")
    c = chans[cid]; use = [p for p in PLATFORMS if p in r["platforms"]] or on(c); off = [p for p in use if p not in on(c)]
    if off: note = f"{', '.join(off)} is turned off for this page, so I left it out."; use = [p for p in use if p in on(c)]
    if not use: return ask_for_plan(i, f"{note} This page can post to: {', '.join(on(c)) or 'nothing yet'}.")
    s = {"scenes": [], "english": "", "doubts": [], "ai": c.get("ai_label", True), **(old or {}), "title": r["title"][:120], "youtube_title": r["title"][:95], "caption": r["caption"], "hashtags": r["hashtags"][:10]}
    if q("UPDATE videos SET channel=?, title=?, due=?, only=?, script=?, state='draft' WHERE id=? AND state IN ('draft','review','ready')",
         cid, s["title"], due, json.dumps(use), json.dumps(s, ensure_ascii=False), i): card(i, note)


def card(i, note=""):
    from .pipeline import full_caption
    v = one("SELECT * FROM videos WHERE id=?", i); c = core.channels()[v["channel"]]; s = json.loads(v["script"])
    where = ", ".join(p + ("" if c["platforms"][p] == "api" and core.accounts(c["id"]).get(p) else " (I'll send it to you to post)") for p in json.loads(v["only"]))
    tg.say((f"⚠️ {esc(note)}\n\n" if note else "") + f"🗓 <b>#{i} {esc(v['title'])}</b>\n<b>When:</b> {when_text(v['due'] or next_free(c, i))}\n<b>Page:</b> {esc(c['name'])}\n<b>Where:</b> {esc(where)}\n\n{esc(full_caption(c, s))}\n\n<i>Not scheduled until you press the button.</i>",
           c["id"], tg.keys([("✅ Schedule it", f"own:ok:{i}"), ("✏️ Change", f"own:edit:{i}")], [(f"🤖 AI label: {'on' if s['ai'] else 'off'}", f"own:ai:{i}"), ("🗑 Drop", f"own:drop:{i}")]))


def on_button(act, i):
    v = one("SELECT * FROM videos WHERE id=? AND state='draft'", i)
    if not v: return "Already handled"
    if act == "drop": return "Dropped" if q("UPDATE videos SET state='dropped' WHERE id=? AND state='draft'", i) else "Already handled"
    if act == "edit": core.set_kv("waiting", ["own", i]); tg.say(f"What should change for #{i}? The time, page, caption, anything. (/cancel to leave it)", v["channel"] or None); return ""
    if not v["script"]: ask_for_plan(i); return ""
    if act == "ai":
        s = json.loads(v["script"]); s["ai"] = not s["ai"]; set_video(i, script=json.dumps(s, ensure_ascii=False)); card(i); return f"AI label {'on' if s['ai'] else 'off'}"
    if v["due"] and v["due"] < core.now().timestamp() - LATE: ask_for_plan(i, "That time has passed."); return "Pick a new time"
    return schedule(v, v["due"] or next_free(core.channels()[v["channel"]], i), "draft")


def due_now(chans, start, now):
    """Starts every video whose own time has come."""
    for v in q("SELECT * FROM videos WHERE state='ready' AND due IS NOT NULL AND due<=? ORDER BY due", now):
        c = chans.get(v["channel"])
        if not c or c.get("paused"): continue
        if now - v["due"] > LATE:
            if q("UPDATE videos SET state='draft' WHERE id=? AND state='ready'", v["id"]): card(v["id"], "I missed this time (the Pi was off or the page was paused). Press Change to pick a new one, or say “now”.")
        else: start(v, c)


# ---- the setup page's Schedule screen: the same videos, with exact captions typed on the page instead of a chat ----
def web_take(src, name):
    """A finished upload from the setup page. It is checked in the background; the page shows its progress."""
    import threading
    i = q("INSERT INTO videos(channel,title,state,created) VALUES('',?,'intake',?)", Path(name).stem[:90] or "New video", time.time())
    def run():
        try:
            info = prepare(src, vdir(i) / "video.mp4")
            ff("-ss", min(1, info["seconds"] / 2), "-i", vdir(i) / "video.mp4", "-frames:v", 1, "-vf", "scale=720:-2", vdir(i) / "still.jpg")
            set_video(i, state="draft", error=json.dumps({"seconds": round(info["seconds"]), "width": info["width"], "height": info["height"]}))
        except Exception as e:
            core.log("upload", repr(e)); set_video(i, state="failed", error=str(e)[:300])
        finally: Path(src).unlink(missing_ok=True)
    threading.Thread(target=run, daemon=True, name=f"upload-{i}").start()
    return i


def web_list():
    """Your own videos (made ones have an idea) that are being checked, waiting for details, scheduled or recently posted."""
    from .pipeline import full_caption
    chans, out = core.channels(), []
    rows = q("SELECT * FROM videos WHERE idea IS NULL AND (state IN ('intake','draft','ready','posting','failed') OR (state='posted' AND posted_at>?)) ORDER BY COALESCE(due, 9e12), id DESC", time.time() - 7 * 86400)
    for v in rows:
        s = json.loads(v["script"]) if v["script"] else {}; c = chans.get(v["channel"]) or (next(iter(chans.values())) if len(chans) == 1 else None)
        info = {}
        if v["state"] != "failed" and v["error"] and v["error"].startswith("{"):
            try: info = json.loads(v["error"])
            except ValueError: pass
        out.append({"id": v["id"], "state": v["state"], "title": v["title"], "page": v["channel"] or None, "caption": s.get("caption", ""), "hashtags": s.get("hashtags", []),
                    "platforms": json.loads(v["only"] or "[]"), "ai": s.get("ai", (c or {}).get("ai_label", True)), "due": v["due"], "when": when_text(v["due"]) if v["due"] else None,
                    "due_local": f"{datetime.fromtimestamp(v['due'], core.now().tzinfo):%Y-%m-%dT%H:%M}" if v["due"] else "",
                    "slot": when_text(next_free(c, v["id"])) if c and v["state"] == "draft" and not v["due"] else None, "error": v["error"] if v["state"] == "failed" else None,
                    "info": info, "still": (vdir(v["id"]) / "still.jpg").exists(), "preview": full_caption(c, {"caption": s.get("caption", ""), "hashtags": s.get("hashtags", []), "ai": s.get("ai", True)}) if c and s else ""})
    return out


def web_set(i, body):
    """Exact caption and hashtags as typed; no Claude in between. The video stays a draft until it is scheduled."""
    v = one("SELECT * FROM videos WHERE id=? AND idea IS NULL AND state IN ('draft','ready')", i)
    if not v: raise ValueError("That video has already moved on.")
    chans = core.channels(); cid = body.get("page") or v["channel"]
    if cid not in chans: raise ValueError("Choose a page.")
    c = chans[cid]; caption = str(body.get("caption") or "").strip()
    if not caption: raise ValueError("Write a caption.")
    tags = [t if t.startswith("#") else "#" + t for t in (body.get("hashtags") if isinstance(body.get("hashtags"), list) else str(body.get("hashtags") or "").replace(",", " ").split()) if t.strip("#")][:30]
    use = [p for p in PLATFORMS if p in (body.get("platforms") or [])]
    if not use: raise ValueError("Choose at least one place to post.")
    off = [p for p in use if p not in on(c)]
    if off: raise ValueError(f"{', '.join(off)} is turned off for {c['name']}. Turn it on in Pages first.")
    due = read_time(str(body.get("when") or "").strip(), core.now())
    title = str(body.get("title") or v["title"]).strip()[:120] or caption.split("\n")[0][:90]
    old = json.loads(v["script"]) if v["script"] else {}
    sc = {"scenes": [], "english": "", "doubts": [], **old, "title": title, "youtube_title": title[:95], "caption": caption[:2100], "hashtags": tags, "ai": bool(body.get("ai", c.get("ai_label", True)))}
    q("UPDATE videos SET channel=?, title=?, due=?, only=?, script=? WHERE id=?", cid, title, due, json.dumps(use), json.dumps(sc, ensure_ascii=False), i)
    if v["state"] == "ready":  # already scheduled: keep it scheduled, at the new time
        q("UPDATE videos SET due=? WHERE id=?", due or booked(v, c), i)


def web_schedule(i):
    v = one("SELECT * FROM videos WHERE id=? AND idea IS NULL AND state='draft'", i)
    if not v: raise ValueError("That video has already moved on.")
    if not v["script"] or not v["channel"]: raise ValueError("Save a page and caption first.")
    due = v["due"] or next_free(core.channels()[v["channel"]], i)
    if not q("UPDATE videos SET state='ready', due=?, ready_at=? WHERE id=? AND state='draft'", due, time.time(), i): raise ValueError("That video has already moved on.")
    try: tg.say(f"📅 <b>#{i} {esc(v['title'])}</b> is scheduled for {when_text(due)} (from the setup page).", v["channel"])
    except Exception as e: core.log("schedule", repr(e))
    return when_text(due)


def web_unschedule(i):
    if not q("UPDATE videos SET state='draft' WHERE id=? AND idea IS NULL AND state='ready'", i): raise ValueError("That video has already moved on.")


def web_drop(i):
    if not q("UPDATE videos SET state='dropped' WHERE id=? AND idea IS NULL AND state IN ('draft','ready','failed')", i): raise ValueError("That video has already moved on.")
