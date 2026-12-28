"""Moves each approved idea along: script -> voice -> submit -> cloud -> review -> ready -> posted."""
import json, shutil, time
from datetime import datetime, timedelta
from . import brain, cloud, core, own, progress, publish, styles, telegram as tg, versions, voice, web
from .core import q, one, set_video, vdir
from .telegram import esc

ACTIVE = ("script", "script_review", "voice", "submit", "cloud", "deliver", "review", "ready")
LABEL = {"intake": "being checked", "draft": "waiting for you to schedule it", "script": "writing the script", "script_review": "waiting for your script OK", "voice": "recording the voice", "submit": "waiting for Claude cloud", "cloud": "Claude is making the video",
         "deliver": "sending you the video", "review": "waiting for your final OK", "ready": "ready to post", "posting": "posting", "posted": "posted", "failed": "stopped", "dropped": "dropped"}


def quiet():
    a, b = core.config()["quiet_hours"]; t = core.now().strftime("%H:%M")
    return (a <= t or t < b) if a > b else a <= t < b


def count(cid, *states):
    return one(f"SELECT COUNT(*) n FROM videos WHERE channel=? AND state IN ({','.join('?' * len(states))})", cid, *states)["n"]


# ---- ideas ----
def page_style(c): return styles.find(c.get("style", "")) or c.get("style") or "cartoon3d"


def idea_style(c, idea):
    """The owner's own pick wins, then the style they chose for this kind of video, then Claude's pick for the story, then the page's look."""
    if idea.get("style_from") == "owner" and idea.get("style"): return idea["style"]
    return styles.for_kind(idea.get("kind")) or idea.get("style") or page_style(c)


def style_reason(c, idea):
    s = idea_style(c, idea)
    if idea.get("style_from") != "owner" and s == styles.for_kind(idea.get("kind")):
        label = next((t["label"] for t in styles.types() if t["id"] == idea.get("kind")), idea.get("kind"))
        return f"your style for {label.lower()} videos"
    return idea.get("style_why") or ""


def show_idea(c, i, idea, number=None):
    style, why = idea_style(c, idea), style_reason(c, idea)
    src = "\n".join(f"• {esc(s)}" for s in idea["sources"])
    m = tg.say(f"💡 {str(number) + '. ' if number else ''}<b>{esc(idea['title'])}</b>\n<i>{esc(c['name'])} · {esc(idea['format'])}</i>\n\n<b>Hook:</b> {esc(idea['hook'])}\n\n{esc(idea['story'])}\n\n<b>Why now:</b> {esc(idea['why_now'])}\n<b>Style I'd use:</b> {esc(styles.name(style))}{' – ' + esc(why) if why else ''}\n\n{src}",
               c["id"], tg.keys([(f"✅ Make it in {styles.name(style)}", f"idea:yes:{i}")], [("🎨 Another style", f"idea:style:{i}"), ("✏️ Change idea", f"idea:edit:{i}"), ("❌ Skip", f"idea:no:{i}")]))
    q("UPDATE ideas SET msg=? WHERE id=?", m, i)


def add_idea(c, idea, number=None):
    i = q("INSERT INTO ideas(channel,title,body,created) VALUES(?,?,?,?)", c["id"], idea["title"], json.dumps(idea, ensure_ascii=False), time.time())
    show_idea(c, i, idea, number)
    return i


def offer(c, ideas):
    """Shows numbered ideas; the numbers also work in a reply such as "2 in pixel art"."""
    ids = [add_idea(c, x, n) for n, x in enumerate(ideas, 1)]; core.set_kv("batch", ids)
    tg.say("Tap a button, or reply with the number and a style if you want another one. For example: <i>2 in pixel art</i>.", c["id"])


def need_studio():
    if not core.studio(): raise RuntimeError("Making videos needs one more part of the setup: open the setup page › Video studio. It asks for an ElevenLabs key (the voices) and for Claude in the cloud, "
                                             "which draws each video; the job files go through your private GitHub repo. Until then you can send me your own videos to schedule.")


def find_ideas(c):
    need_studio()
    core.set_kv(f"research:{c['id']}", time.time())
    ideas = brain.research(c)
    if ideas: offer(c, ideas)
    else: tg.say("I found nothing that fits this page well today. I'll look again tomorrow.", c["id"])


def approve_idea(i, style=None):
    """True only the first time, so a double tap makes one video."""
    if not q("UPDATE ideas SET status='yes' WHERE id=? AND status='new'", i): return False
    x = one("SELECT * FROM ideas WHERE id=?", i)
    style = style or idea_style(core.channels()[x["channel"]], json.loads(x["body"]))
    n = q("INSERT INTO videos(idea,channel,title,state,style,created) VALUES(?,?,?,?,?,?)", i, x["channel"], x["title"], "script", style, time.time())
    progress.update(n)  # one message that shows each step as it happens; /video shows it again
    return True


def drop(i):
    """Drops a video that is waiting for you, stopped, or still being made. A cloud run already started finishes, but nothing comes of it."""
    v = one("SELECT * FROM videos WHERE id=?", i)
    ok = q("UPDATE videos SET state='dropped' WHERE id=? AND state IN ('review','script_review','ready','failed','script','voice','submit','cloud')", i)
    if ok:
        if v and v["state"] == "cloud":
            try: cloud.cleanup(v)
            except Exception as e: core.log("drop", i, repr(e))
        progress.update(i)
    return bool(ok)


def retry(i):
    """Picks a video up where it stopped, keeping its script and every voice line already made. Also "try now" for a video waiting to try again."""
    v = one("SELECT * FROM videos WHERE id=?", i)
    if not v: return False
    if v["state"] == "failed":
        back = (v["error"] or "").split("|")[0]
        ok = back in ACTIVE and q("UPDATE videos SET state=?, tries=0, next_try=0, rev=rev+1 WHERE id=? AND state='failed'", "submit" if back == "cloud" else back, i)
    else:
        ok = v["state"] in ("script", "voice", "submit", "cloud", "deliver") and v["next_try"] > time.time() and q("UPDATE videos SET next_try=0 WHERE id=? AND state=?", i, v["state"])
    if ok: progress.update(i)
    return bool(ok)


def wants_ideas(c):
    q("UPDATE ideas SET status='old' WHERE channel=? AND status='new' AND created<?", c["id"], time.time() - 10 * 86400)
    return (core.studio() and not c.get("paused") and not quiet() and time.time() - core.kv(f"research:{c['id']}", 0) > 20 * 3600 and count(c["id"], *ACTIVE) < c.get("queue_target", 10)
            and one("SELECT COUNT(*) n FROM ideas WHERE channel=? AND status='new'", c["id"])["n"] < 5)


# ---- one step of one video ----
def step(v, c):
    cfg, d = core.config(), vdir(v["id"])
    if v["state"] == "script":
        idea = json.loads(one("SELECT body FROM ideas WHERE id=?", v["idea"])["body"])
        s = brain.script(c, idea, v["notes"], json.loads(v["script"]) if v["script"] else None)
        for f in ("film.json", "film.js"): (d / f).unlink(missing_ok=True)
        ask = cfg["approve_script"]
        lines = "\n".join(f"<b>{esc(x['speaker'])}:</b> {esc(x['narration'])}" for x in s["scenes"])
        doubts = "".join(f"\n⚠️ {esc(x)}" for x in s["doubts"])
        tg.say(f"📝 <b>#{v['id']} {esc(s['title'])}</b>\n\n{lines}\n\n<i>{esc(s['english'])}</i>{doubts}", c["id"],
               tg.keys([("✅ Record it", f"script:yes:{v['id']}"), ("✏️ Change", f"vid:words:{v['id']}")]) if ask else None)
        set_video(v["id"], script=json.dumps(s, ensure_ascii=False), title=s["title"], notes="", state="script_review" if ask else "voice", tries=0)
    elif v["state"] == "voice":
        s = json.loads(v["script"]); (d / "timing.json").unlink(missing_ok=True)
        if voice.by() == "cloud": voice.plan_cloud(c, s, d)  # Claude in the cloud records it; here only the voices and this month's limit are checked
        else:
            scenes, dur, _ = voice.speak(c, s, d)
            (d / "timing.json").write_text(json.dumps({"scenes": scenes, "duration": dur}, ensure_ascii=False))
        set_video(v["id"], state="submit", tries=0, error=None)
    elif v["state"] == "submit":
        if one("SELECT COUNT(*) n FROM videos WHERE state='cloud'")["n"] >= cfg["render"]["parallel"]: return False
        versions.adopt(v, words=False)  # the video it had so far stays as a version you can go back to (usually kept already by the button that asked for the remake)
        s, tf = json.loads(v["script"]), d / "timing.json"
        if voice.by() == "pi" and not tf.exists(): set_video(v["id"], state="voice"); return True  # switched to this machine before the voice was made
        if tf.exists() and (voice.by() == "pi" or not voice.todo(c, s, d)):  # the voice is done: only the drawing goes to the cloud
            t = json.loads(tf.read_text()); url = cloud.submit(v, c, s, t["scenes"], t["duration"], d)
        else:
            left = voice.plan_cloud(c, s, d)
            job = {"by": "cloud", "model": cfg["voice"]["model"], "language_code": c.get("language_code"), "lines": voice.lines(c, s), "to_record": [x["line"] for x in left],
                   "music_file": voice.music(c, cfg["voice"]["music_model"])}
            url = cloud.submit(v, c, s, s["scenes"], None, d, voice_job=job)
        set_video(v["id"], state="cloud", session=url, submitted=time.time())
    elif v["state"] == "cloud":
        res = cloud.collect(v, d)
        if res is None:
            if time.time() - v["submitted"] > cfg["render"]["timeout_min"] * 60: raise RuntimeError("Claude cloud did not send the video in time")
            set_video(v["id"], next_try=time.time() + 60); return False
        count_voice(v, c, json.loads(v["script"]), d)
        tf = d / "timing.json"
        if res.get("ok") and not tf.exists(): bad = ["Claude in the cloud sent no timing.json, so the voice timing is unknown"]
        else: bad = [res.get("error", "it reported a problem")] if not res.get("ok") else cloud.check_video(d / "video.mp4", json.loads(tf.read_text())["duration"], cfg["video"])
        if not bad:
            note = "" if (v["notes"] or "").startswith("The last attempt failed") else (v["notes"] or "").split("\nThe last attempt failed")[0].strip()
            versions.save(v, note)  # kept beside the earlier looks; it becomes the one that is posted unless you pick another
            set_video(v["id"], state="deliver", tries=0, error=None, notes=""); styles.note_made(v["style"], d / "video.mp4")
        cloud.cleanup(v)
        if bad: raise RuntimeError("; ".join(bad))
    elif v["state"] == "deliver":  # its own step, so a dropped upload to Telegram never causes a second render
        show_review(v); set_video(v["id"], state="review", tries=0)
    return True


def count_voice(v, c, script, d):
    """Adds the lines Claude recorded in the cloud to this month's voice use, once each."""
    seen = set(json.loads(v.get("voiced") or "[]")); new = []
    for x in voice.lines(c, script):
        k = json.dumps(x["want"], sort_keys=True, ensure_ascii=False)
        if k not in seen and voice.mix.recorded(d, x["line"], x["want"]): new.append(k); core.use(c["id"], "voice", len(x["text"]))
    if new: set_video(v["id"], voiced=json.dumps(sorted(seen | set(new)), ensure_ascii=False))


def show_review(v):
    s = json.loads(v["script"])
    slot = own.when_text(own.booked(v, core.channels()[v["channel"]]))
    kept = versions.listing(v); cur = next((x for x in kept if x["current"]), None)
    rows = [[(f"✅ Approve for {slot}", f"vid:ok:{v['id']}")], [("🗓 Approve, another time", f"vid:when:{v['id']}")], [("🖼 Change picture", f"vid:pic:{v['id']}"), ("📝 Change words", f"vid:words:{v['id']}")],
            [("🎨 New style", f"vid:style:{v['id']}"), ("🗑 Drop", f"vid:drop:{v['id']}")]]
    if len(kept) > 1: rows.insert(2, [(f"🗂 All {len(kept)} versions", f"ver:list:{v['id']}")])
    which = f"\n\nVersion {cur['n']} of {len(kept)}: {cur['style'] or styles.name(v['style'])}" if cur and len(kept) > 1 else ""
    tg.video(vdir(v["id"]) / "video.mp4", f"🎬 #{v['id']} {s['title']}\n\n{s['english']}{which}", v["channel"], tg.keys(*rows))


def work_once():
    """Advance every video that can move, then look for ideas. Returns True if anything moved."""
    moved, chans = False, core.channels()
    for v in q("SELECT * FROM videos WHERE state IN ('script','voice','submit','cloud','deliver') AND next_try<? ORDER BY id", time.time()):
        c = chans.get(v["channel"])
        if not c or (c.get("paused") and v["state"] != "cloud"): continue
        try:
            moved |= bool(step(v, c))
        except (brain.Busy, cloud.Wait) as e:
            set_video(v["id"], next_try=time.time() + 1800, error=str(e)); once_a_day("busy", f"⏳ Claude is not available right now, so I'll keep trying every 30 minutes.\n<i>{esc(e)}</i>")
        except voice.Budget as e:
            set_video(v["id"], next_try=time.time() + 6 * 3600, error=str(e)); once_a_day(f"voice:{c['id']}", f"🎙 #{v['id']} is waiting. {esc(e)}", c["id"])
        except Exception as e:
            core.log("video", v["id"], v["state"], repr(e)); n = v["tries"] + 1
            if n < 3:
                # a failed cloud run is sent again as a new revision, so an old result can't be mistaken for it
                again = {"state": "submit", "rev": v["rev"] + 1, "notes": (v["notes"] + f"\nThe last attempt failed: {str(e)[:300]}").strip()} if v["state"] == "cloud" else {}
                set_video(v["id"], tries=n, next_try=time.time() + 300 * n, error=str(e)[:500], **again)
            else:
                set_video(v["id"], state="failed", error=v["state"] + "|" + str(e)[:500])
                progress.update(v["id"], fresh=True)  # a new message, so you are told, with Try again and Drop
                continue
        progress.update(v["id"])
    for c in chans.values():
        if wants_ideas(c):
            try: find_ideas(c); moved = True
            except Exception as e:
                core.log("research", c["id"], repr(e)); core.set_kv(f"research:{c['id']}", time.time() - 19 * 3600)  # again in an hour
    return moved


def once_a_day(key, text, cid=None):
    k, today = f"told:{key}", core.now().strftime("%Y-%m-%d")
    if core.kv(k) != today: core.set_kv(k, today); tg.say(text, cid)


# ---- posting ----
def last_slot(c, now):
    """The newest posting time that has passed in the last 3 hours, or None."""
    best = None
    for back in (0, 1):
        day = now - timedelta(days=back)
        if core.DAYS[day.weekday()] not in c["schedule"]["days"]: continue
        for t in c["schedule"]["times"]:
            h, m = map(int, str(t).split(":")); s = day.replace(hour=h, minute=m, second=0, microsecond=0)
            if s <= now < s + timedelta(hours=3) and (best is None or s > best): best = s
    return best


def start_posting(v, c):
    if not q("UPDATE videos SET state='posting' WHERE id=? AND state='ready'", v["id"]): return
    only = json.loads(v["only"]) if v["only"] else own.PLATFORMS
    for p in own.PLATFORMS:
        mode = (c.get("platforms") or {}).get(p, "off")
        if mode == "off" or p not in only: continue
        if mode == "api" and not core.accounts(c["id"]).get(p): mode = "manual"
        q("INSERT OR IGNORE INTO posts(video,platform,status,created) VALUES(?,?,?,?)", v["id"], p, "due" if mode == "api" else "manual", time.time())
    m = [r["platform"] for r in q("SELECT platform FROM posts WHERE video=? AND status='manual'", v["id"])]
    if m:
        s = json.loads(v["script"]); f, small = own.preview(v["id"])
        tg.video(f, f"📤 Time to post #{v['id']} yourself on: {', '.join(m)}\nTitle: {s['youtube_title']}", c["id"], tg.keys(*[[(f"✅ Posted on {p}", f"post:sent:{v['id']}:{p}")] for p in m]), size=(1080, 1920) if s["scenes"] else None)
        if small: tg.say(f"That is a small copy. Get the full video on your home Wi-Fi: {web.link('down', v['id'], 24 * 60)}", c["id"])
        tg.say(f"<code>{esc(full_caption(c, s))}</code>", c["id"])
    finish(v["id"]); progress.update(v["id"])


def full_caption(c, s):
    tags = list(dict.fromkeys(t if t.startswith("#") else "#" + t for t in s["hashtags"] + c.get("hashtags", [])))[:12]
    return "\n\n".join(x for x in (s["caption"], c.get("footer", "") if s.get("ai", True) else "", " ".join(tags)) if x)


def finish(vid):
    left = one("SELECT COUNT(*) n FROM posts WHERE video=? AND status NOT IN ('sent','skipped')", vid)["n"]  # a failed one waits for you, so it is never called posted
    if not left and q("UPDATE videos SET state='posted', posted_at=? WHERE id=? AND state='posting'", time.time(), vid):
        progress.update(vid)
        v = one("SELECT * FROM videos WHERE id=?", vid); c = core.channels().get(v["channel"])
        if c and count(c["id"], "ready") < c.get("queue_low", 4):
            once_a_day(f"low:{c['id']}", f"📉 Only {count(c['id'], 'ready')} videos are ready for {esc(c['name'])}. Approve a few ideas, or send /ideas.", c["id"])


def post_once():
    now, chans = core.now(), core.channels()
    own.due_now(chans, start_posting, now.timestamp())
    for c in chans.values():
        s = None if c.get("paused") else last_slot(c, now)
        if s and core.kv(f"slot:{c['id']}", "") < s.isoformat():
            if one("SELECT 1 FROM videos WHERE channel=? AND due BETWEEN ? AND ? AND state IN ('posting','posted')", c["id"], s.timestamp() - 60, now.timestamp()):
                core.set_kv(f"slot:{c['id']}", s.isoformat()); continue  # a video booked for this slot has used it
            v = one("SELECT * FROM videos WHERE channel=? AND state='ready' AND due IS NULL ORDER BY ready_at LIMIT 1", c["id"])
            if v: core.set_kv(f"slot:{c['id']}", s.isoformat()); start_posting(v, c)
            else: once_a_day(f"empty:{c['id']}", f"😶 It's posting time for {esc(c['name'])}, but no video is ready.", c["id"])
    for p in q("SELECT p.*, v.channel, v.script, v.title FROM posts p JOIN videos v ON v.id=p.video WHERE p.status='due' AND p.next_try<? ORDER BY p.id", time.time()):
        c = chans.get(p["channel"])
        if not c: continue
        acc, s = core.accounts(c["id"]).get(p["platform"]), json.loads(p["script"])
        if not q("UPDATE posts SET status='sending', tries=tries+1 WHERE id=? AND status='due'", p["id"]): continue  # you posted or skipped it a moment ago
        try:
            if not acc: raise RuntimeError("this account is not connected")
            rid, url = publish.SEND[p["platform"]](acc, vdir(p["video"]) / "video.mp4", full_caption(c, s), {**c, "ai_label": s.get("ai", c.get("ai_label", True))}, s)
            q("UPDATE posts SET status='sent', remote=?, url=? WHERE id=?", rid, url, p["id"])
            tg.say(f"✅ #{p['video']} {esc(p['title'])} is on {p['platform']}\n{esc(url)}", c["id"])
        except publish.Unsure as e:
            unsure(p, c, e)
        except Exception as e:
            core.log("post", p["platform"], repr(e))
            if p["tries"] < 3:
                again = time.time() + [300, 1200, 3600][p["tries"]]
                q("UPDATE posts SET status='due', next_try=?, error=? WHERE id=?", again, str(e)[:400], p["id"])
                if not p["tries"]: tg.say(f"⚠️ #{p['video']} didn't go out on {p['platform']} yet. I'll try 3 more times, next at {own.when_text(again)}.\n<i>{esc(str(e)[:400])}</i>", c["id"], failed_keys(p, False))
            else:
                q("UPDATE posts SET status='failed', error=? WHERE id=?", str(e)[:400], p["id"])
                tg.say(f"⚠️ #{p['video']} could not be posted on {p['platform']}.\n<i>{esc(str(e)[:400])}</i>", c["id"], failed_keys(p))
        finish(p["video"])


def failed_keys(p, stopped=True):
    k = f"{p['video']}:{p['platform']}"
    return tg.keys(*([[("🔁 Try again", f"post:retry:{k}")]] if stopped else []), [("✅ I posted it myself", f"post:sent:{k}"), ("⏭ Leave it out", f"post:skip:{k}")])


def unsure(p, c, e):
    q("UPDATE posts SET status='unsure', error=? WHERE id=?", str(e)[:400], p["id"])
    tg.say(f"❓ I lost the connection while posting #{p['video']} on {p['platform']}. Please look at the page: is it there?", c["id"],
           tg.keys([("Yes, it's there", f"post:sent:{p['video']}:{p['platform']}"), ("No, post it", f"post:retry:{p['video']}:{p['platform']}")]))


def recover():
    """After a power cut: anything caught in the middle of posting is asked about, never posted twice."""
    q("DELETE FROM videos WHERE state='intake'")  # its file is still in the inbox and is taken in again
    for p in q("SELECT p.*, v.channel FROM posts p JOIN videos v ON v.id=p.video WHERE p.status='sending'"):
        c = core.channels().get(p["channel"])
        if c: unsure(p, c, "restarted while posting")


def daily():
    today = core.now().strftime("%Y-%m-%d")
    if core.kv("daily") == today: return
    core.set_kv("daily", today)
    for p in q("SELECT p.*, v.channel FROM posts p JOIN videos v ON v.id=p.video WHERE p.status='sent' AND p.remote IS NOT NULL AND p.created>?", time.time() - 30 * 86400):
        try: q("UPDATE posts SET stats=? WHERE id=?", json.dumps(publish.stats(p["platform"], core.accounts(p["channel"])[p["platform"]], p["remote"])), p["id"])
        except Exception as e: core.log("stats", p["platform"], repr(e))
    versions.tidy()  # a week after posting, only the version that went out stays
    for v in q("SELECT id FROM videos WHERE (state='posted' AND posted_at<?) OR state='dropped'", time.time() - core.config()["keep_days"] * 86400):
        shutil.rmtree(core.DATA / "videos" / str(v["id"]), ignore_errors=True)
