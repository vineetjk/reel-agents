"""Telegram: buttons, commands and plain messages. Everyone except the owner is ignored."""
import json, re, time
from concurrent.futures import ThreadPoolExecutor
from . import apptools, assistant, brain, core, desktop, own, pipeline as pl, progress, styles, stylelab, telegram as tg, versions, voice, web
from .core import one, q
from .telegram import esc

slow, media = ThreadPoolExecutor(1), ThreadPoolExecutor(1)
HELP = """<b>Just write to me.</b> You're talking to Claude, in English or Kannada, with no / needed: ask anything, or say what you want done, like <i>make one about Channapatna toys</i>, <i>move #12 to Friday 6pm</i>, <i>what's ready to post?</i> I remember our conversation; /new starts a fresh one.
<b>Post your own video:</b> send it here with a line such as <i>Dasara facts, tomorrow 7pm, Instagram and YouTube</i>, and your caption and hashtags if you have them. Send it as a file (📎 › File) so Telegram doesn't shrink it. You get a card to check first. Over 20 MB: /upload, or the Schedule screen on the setup page.
<b>Have a video made:</b> say so, or /make and one line. I reply with ideas and a style for each; tap one, or answer <i>2 in pixel art</i>. The finished video comes here for your approval, then it is scheduled.

Shortcuts, if you like them:
/make – one line in, ideas out
/styles – pictures of every look · /styles 12 – one look bigger
/newstyle Devotional – teach me a look from your videos, pictures or links
/types – which look each kind of video uses
/upload – a link for videos over 20 MB (same Wi-Fi)
/edit 12 tomorrow 8pm – change a scheduled video
/stop – stop Claude's answer or task · /new – start a fresh conversation
/screen – see the Pi's desktop

<b>Pages and studio</b>
/ideas – find ideas now
/queue – what is being made and what is ready
/video 12 – where video 12 is, step by step, with Claude's cloud run
/versions 12 – every look video 12 was made in; pick the one to post
/status – all pages at a glance
/post 12 – post video 12 now
/pause and /resume – stop or start a page
/voices – your ElevenLabs voices
/voice page cast voice_id – choose a voice
/here – use this group, with one topic per page"""


def status():
    out = []
    for c in core.channels().values():
        n = lambda *s: pl.count(c["id"], *s)
        ideas = one("SELECT COUNT(*) n FROM ideas WHERE channel=? AND status='new'", c["id"])["n"]
        plat = ", ".join(p + (":" + m if m != "api" else "" if core.accounts(c["id"]).get(p) else ":not connected") for p, m in (c.get("platforms") or {}).items())
        out.append(f"{'⏸' if c.get('paused') else '▶️'} <b>{esc(c['name'])}</b> ({c['id']})\nReady {n('ready')} · being made {n('script', 'voice', 'submit', 'cloud', 'deliver')} · needs you {n('script_review', 'review')} · ideas waiting {ideas} · posted {n('posted')}\n"
                   f"Posts {', '.join(c['schedule']['days'])} at {', '.join(map(str, c['schedule']['times']))}\nVoice this month {core.used(c['id'], 'voice')}/{c.get('voice_chars_per_month', 30000)}\n{plat}")
    return "\n\n".join(out) or "There are no pages yet. Tell me about one and I'll set it up."


def trouble(v):
    bad = [p["platform"] for p in q("SELECT platform FROM posts WHERE video=? AND (status='failed' OR (status='due' AND tries>0))", v["id"])] if v["state"] == "posting" else []
    return f" ⚠️ not on {', '.join(bad)} yet" if bad else ""


def queue(cid=None):
    rows = q("SELECT * FROM videos WHERE state NOT IN ('posted','dropped') ORDER BY channel, COALESCE(due, ready_at, 9e12), id")
    out = [f"#{v['id']} {esc(v['title'])} – {pl.LABEL[v['state']]}{' at ' + own.when_text(v['due']) if v['due'] else ''}{' ⚠️' if progress.problem(v) else ''}{trouble(v)}" for v in rows if not cid or v["channel"] == cid]
    return ("\n".join(out) + ("\n\n/video and a number shows each step, the problem if there is one, and Claude's run." if any(v["idea"] is not None for v in rows) else "")) if out else "The pipeline is empty. Send /ideas."


def pick(cid, thread=None):
    chans = core.channels()
    if cid in chans: return chans[cid]
    chat = core.kv("chat")
    for k, c in chans.items():
        if thread and core.kv(f"topic:{chat}:{k}") == thread: return c
    return next(iter(chans.values())) if len(chans) == 1 else None


def guarded(f, *a, cid=None):
    try: f(*a)
    except Exception as e:
        core.log("bot", repr(e))
        try: tg.say(f"⚠️ That didn't work: {esc(str(e)[:400])}", cid)
        except Exception as e2: core.log("bot", repr(e2))


def background(f, *a, cid=None):
    slow.submit(guarded, f, *a, cid=cid)


def set_paused(c, on):
    c["paused"] = on; core.save_channel(c); tg.say(f"{'⏸ Paused' if on else '▶️ Running'}: {esc(c['name'])}", c["id"])


def profile_change(text, c=None):
    new, summary = brain.edit_channel(text, c)
    if c: new["id"] = c["id"]
    elif new.get("id") in core.channels(): new["id"] = f"{new['id'][:26]}_{int(time.time()) % 1000}"
    bad = core.check_channel(new)
    if bad: raise ValueError("the page settings came out wrong (" + "; ".join(bad) + "). Please say it another way.")
    k = f"draft{int(time.time())}"; core.set_kv(k, new)
    diff = "\n".join(f"• {esc(x)}: {esc(str(new.get(x))[:300])}" for x in new if not c or new.get(x) != c.get(x))
    tg.say(f"⚙️ {esc(summary)}\n\n{diff}", c and c["id"], tg.keys([("✅ Save", f"page:save:{k}"), ("❌ Cancel", f"page:no:{k}")]))


def from_line(c, text):
    pl.need_studio(); tg.say("💡 Thinking of a few ways to do that. This takes a few minutes.", c["id"]); pl.offer(c, brain.ideas_from(c, text))


def pick_idea(text):
    """Understands "2", "idea 2" and "2 in pixel art". Returns False when the message is something else."""
    m = re.fullmatch(r"\s*(?:idea|number|no\.?|#)?\s*(\d)\s*[.,:)–-]*\s*(in|with|as|style)?\s*(.*?)\s*", text, re.I | re.S); ids = core.kv("batch") or []
    if not m or not 1 <= int(m[1]) <= len(ids): return False
    i, rest = ids[int(m[1]) - 1], m[3]; style = styles.find(rest) if rest else None
    if rest and not style and not m[2]: return False
    if rest and not style: style = re.sub(r"\s*style$", "", rest, flags=re.I)[:200]  # a look of the owner's own
    if not pl.approve_idea(i, style): tg.say(f"Idea {m[1]} was already handled. /queue shows what is being made.")
    return True


def show_styles(kind, i, cid, title):
    b = [(n, f"{kind}:{i}:{k}") for k, (n, _) in list(styles.library().items())[:98]]
    tg.say(f"🎨 Pick a style for <b>{esc(title)}</b>", cid, tg.keys(*[b[x:x + 2] for x in range(0, len(b), 2)], [("✍️ Describe my own", f"{kind}:{i}:own")]))


def restyle(i, style):
    """Same words and voice, new look: the old film is dropped so Claude starts fresh. The video made so far stays as a version to go back to."""
    v = one("SELECT * FROM videos WHERE id=?", i)
    if v and v["state"] in ("review", "draft", "ready"): versions.adopt(v)
    if not q("UPDATE videos SET state='submit', style=?, notes='', rev=rev+1, tries=0, next_try=0 WHERE id=? AND state IN ('review','draft','ready')", style, i): return "Already handled"
    for f in ("film.json", "film.js"): (core.vdir(i) / f).unlink(missing_ok=True)
    kept = len(versions.all_of(i))
    tg.say(f"👍 Making #{i} again in {esc(styles.name(style))}." + (f" The {kept} version{'s' if kept > 1 else ''} made so far {'stay' if kept > 1 else 'stays'}, so you can go back to {'one of them' if kept > 1 else 'it'}." if kept else ""), v["channel"]); return "On it"


def show_versions(i):
    """Every kept version of a video: their pictures in one album, then a button to use each one and one to watch it. Nothing is made again."""
    v = one("SELECT * FROM videos WHERE id=?", i)
    if not v: return tg.say(f"There is no video #{i}.")
    kept = versions.listing(v)
    if len(kept) < 2: return tg.say(f"#{i} has only one version so far. 🎨 New style on its card makes another, and this one stays.", v["channel"])
    rows = versions.all_of(i)
    tg.album([x["dir"] / "still.jpg" for x in rows if (x["dir"] / "still.jpg").exists()], f"🗂 #{i} {v['title']}: {len(kept)} versions, in the order they were made", v["channel"])
    lines = [f"{'✅' if x['current'] else '▫️'} <b>{esc(versions.label(x))}</b> · {esc(x['when'])}" + (" · <i>goes out</i>" if x["current"] else "") for x in kept]
    can = v["state"] in versions.PICKABLE
    keys = [[(("✅ Using " if x["current"] else "Use ") + f"{x['n']} · {(x['style'] or 'same look')[:18]}", f"ver:use:{i}:{x['n']}"), (f"▶️ Watch {x['n']}", f"ver:see:{i}:{x['n']}")] for x in kept]
    tip = ("Use one and it becomes the video that is posted, at the same time. Nothing is made again and no credits are used."
           + ("\n<i>Earlier words</i> means it was made before the words changed: its voice says the old lines." if any(x["old_words"] for x in kept) else "")) if can else \
          f"#{i} is {pl.LABEL.get(v['state'], v['state'])} now, so you can watch these but not switch."
    tg.say("\n".join(lines) + "\n\n" + tip, v["channel"], tg.keys(*keys))


def use_version(i, n):
    try: v, x, changed = versions.pick(i, n)
    except ValueError as e: tg.say(f"⚠️ {esc(e)}"); return "Not changed"
    if not changed: return f"Version {n} is already the one"
    item = next(y for y in versions.listing(v) if y["n"] == x["n"])
    c = core.channels().get(v["channel"])
    if v["state"] == "review": pl.show_review(v)  # the card to approve, now with the version you picked
    else:
        when = own.when_text(v["due"]) if v["due"] else (own.when_text(own.in_line(v, c)) if c and v["state"] == "ready" else "")
        tg.say(f"🗂 #{i} now uses version {x['n']}: {esc(item['style'] or 'same look')}." + (f" It still goes out {esc(when)}." if v["state"] == "ready" and when else ""), v["channel"])
    progress.update(i)
    return f"Using version {x['n']}"


def watch_version(i, n):
    f = versions.file(i, n, "video.mp4"); v = one("SELECT * FROM videos WHERE id=?", i)
    if not f or not v: return tg.say(f"Version {n} of #{i} isn't here any more.")
    x = next((y for y in versions.listing(v) if y["n"] == int(n)), None)
    tg.video(f, f"▶️ #{i} version {n}: {x['style'] if x and x['style'] else 'same look'}", v["channel"],
             tg.keys([("✅ Use this one", f"ver:use:{i}:{n}")]) if v["state"] in versions.PICKABLE and x and not x["current"] else None)


def own_idea(c, text):
    pl.need_studio()
    tg.say("👍 Checking the facts for that idea…", c["id"]); pl.add_idea(c, brain.own_idea(c, text))


def free_text(text, thread):
    """A plain message is a turn in the conversation with Claude, who can also run the app's actions (apptools.py)."""
    c = pick("", thread) if thread else None
    assistant.start(f"(Sent in the Telegram topic of the page {c['id']}.) {text}" if c else text)


def run_asks():
    """Does what Claude asked for through the app tools, once each, with the same code as the slash commands."""
    for a in core.q("SELECT * FROM asks WHERE done=0 ORDER BY id"):
        if core.q("UPDATE asks SET done=1 WHERE id=? AND done=0", a["id"]): guarded(do_ask, a["what"], json.loads(a["args"]))


def do_ask(k, x):
    """One ask from Claude; anything that posts, schedules or saves still ends in a card for the owner."""
    chans = core.channels(); c = chans.get(x.get("page", ""))
    if k in ("make_ideas", "pause_page") and not c: return tg.say(f"⚠️ I couldn't find the page {esc(x.get('page'))}.")
    if k == "make_ideas": background(from_line, c, x["line"], cid=c["id"])
    elif k == "find_ideas":
        for p in ([c] if c else chans.values()):
            tg.say("🔎 Looking for ideas. This takes a few minutes.", p["id"]); background(pl.find_ideas, p, cid=p["id"])
    elif k == "show_styles": background(stylelab.show, x.get("which", ""))
    elif k == "change_video": background(own.plan, x["video"], x["request"])
    elif k == "pause_page": set_paused(c, x["paused"])
    elif k == "page_settings": background(profile_change, x["request"], c)
    elif k == "learn_style": stylelab.start(x.get("name", ""))
    elif k == "show_versions": background(show_versions, int(x["video"]))
    elif k == "offer_post_now":
        v = one("SELECT * FROM videos WHERE id=? AND state='ready'", x["video"])
        if v: tg.say(f"📤 Post <b>#{v['id']} {esc(v['title'])}</b> now?", v["channel"], tg.keys([("📤 Post now", f"vid:now:{v['id']}"), ("Not now", f"vid:later:{v['id']}")]))
        else: tg.say(f"#{x['video']} isn't ready to post any more, so I left it alone.")


def set_voice(args):
    c = core.channels().get(args[0]) if len(args) == 3 else None
    if not c or args[1] not in c["cast"]:
        ex = next(iter(core.channels().values()), None)
        return tg.say(f"Send it like this: /voice {ex['id'] if ex else 'page'} {next(iter(ex['cast']), 'character') if ex else 'character'} VOICE_ID"
                      + (f"\nCharacters on {esc(c['name'])}: {', '.join(c['cast'])}" if c else ""))
    c["cast"][args[1]]["voice"] = args[2]; core.save_channel(c)
    q("UPDATE videos SET next_try=0 WHERE channel=? AND state='voice'", c["id"])
    tg.say(f"🎙 {esc(args[1])}'s voice is set.", c["id"])


def voices():
    if not core.secrets().get("elevenlabs"):
        return tg.say("I need your ElevenLabs key to list voices (setup page › Video studio). Or copy a voice ID from elevenlabs.io › Voices and send /voice page cast VOICE_ID.")
    r = voice.requests.get(voice.API + "/voices", headers={"xi-api-key": core.secrets()["elevenlabs"]}, timeout=60); r.raise_for_status()
    tg.say("\n".join(f"{esc(v['name'])}: <code>{v['voice_id']}</code>" for v in r.json()["voices"][:60]) or "No voices yet. Add some in ElevenLabs first.")


def on_file(m, f, name, mime):
    """A video goes to the inbox to be scheduled; any other file goes to Claude's workspace. While a new style is being learned, videos and pictures are its references."""
    text, video = (m.get("caption") or "").strip(), mime.startswith("video/")
    learn = stylelab.caption_name(text) if (video or mime.startswith("image/")) else None
    if learn is not None and not stylelab.active(): stylelab.start(learn)
    if stylelab.active() and (video or mime.startswith("image/")):
        if f.get("file_size", 0) > 20_000_000: return tg.say("That file is over 20 MB, the most Telegram lets a bot fetch. Send a shorter clip or a few screenshots of the look.")
        stylelab.folder().mkdir(parents=True, exist_ok=True); part = stylelab.folder() / ("incoming.mp4" if video else "incoming.img")
        tg.download(f["file_id"], part); return stylelab.add_file(part, mime)
    if f.get("file_size", 0) > 20_000_000:
        return tg.say(f"That file is over 20 MB, the most Telegram lets a bot fetch. On the Pi's Wi-Fi, open this and send it there (works for 30 minutes):\n{web.link('up')}" if video else "That file is over 20 MB, the most Telegram lets a bot fetch.")
    if video:
        dest = own.new_name(name); part = dest.with_suffix(".part"); tg.download(f["file_id"], part); return own.deliver(part, dest, text)
    d = assistant.workspace() / "from-telegram"; d.mkdir(exist_ok=True); dest = d / (re.sub(r"[^\w.-]+", "_", name).lstrip(".")[-80:] or "file"); tg.download(f["file_id"], dest)
    if text: assistant.start(f"The owner sent the file from-telegram/{dest.name} and says: {text}")
    else: tg.say(f"Saved as <code>from-telegram/{esc(dest.name)}</code> for Claude. Tell me what to do with it: /claude …")


def screen():
    f = desktop.shot(); tg.photo(f, "The Pi's desktop"); f.unlink()


def on_message(m):
    for k, name, mime in (("video", "video.mp4", "video/mp4"), ("animation", "video.mp4", "video/mp4"), ("document", "file", ""), ("photo", "photo.jpg", "image/jpeg")):
        if m.get(k):
            f = m[k][-1] if k == "photo" else m[k]; core.set_kv("waiting", None)
            return media.submit(guarded, on_file, m, f, f.get("file_name") or name, f.get("mime_type") or mime)
    text, thread = (m.get("text") or "").strip(), m.get("message_thread_id")
    if not text: return tg.say("I can take text, videos, photos and files.")
    wait = core.kv("waiting")
    if text.startswith("/"):
        core.set_kv("waiting", None)
        cmd, *args = text.split(); cmd = cmd[1:].split("@")[0].lower(); c = pick(args[0] if args else "", thread)
        rest = text.split(None, 1)[1].strip() if args else ""
        if cmd == "status": tg.say(status())
        elif cmd == "styles": background(stylelab.show, rest)
        elif cmd == "newstyle": stylelab.start(rest)
        elif cmd == "done" and stylelab.active(): background(stylelab.done)
        elif cmd == "types": stylelab.show_types(rest)
        elif cmd == "make":
            named = args and args[0] in core.channels(); line = rest.split(None, 1)[1] if named and len(args) > 1 else "" if named else rest; c = c or pick("", thread)
            if not line: tg.say("Send the line with it, for example: /make why Mysore Pak is called Mysore Pak")
            elif not c: tg.say("Which page? For example: /make " + next(iter(core.channels()), "page") + " " + esc(line))
            else: background(from_line, c, line, cid=c["id"])
        elif cmd == "claude": assistant.start(rest) if rest else tg.say("Send the task with it, for example: /claude check how much disk space is left")
        elif cmd == "stop": assistant.stop()
        elif cmd == "new": core.set_kv("session", None); tg.say("🆕 Claude starts a fresh conversation with your next message.")
        elif cmd == "screen": background(screen)
        elif cmd == "upload": tg.say(f"Open this on the same Wi-Fi as the Pi (works for 30 minutes):\n{web.link('up')}")
        elif cmd == "cancel": stylelab.cancel() if stylelab.active() else None; tg.say("OK, left as it was.")
        elif cmd == "edit":
            if len(args) > 1 and args[0].isdigit(): background(own.plan, int(args[0]), rest.split(None, 1)[1])
            else: tg.say("Send it like this: /edit 12 tomorrow 8pm, only Instagram")
        elif cmd == "queue": tg.say(queue())
        elif cmd == "versions":
            if args and args[0].isdigit(): background(show_versions, int(args[0]))
            else: tg.say("Send /versions and a video number, for example /versions 12. /queue shows them.")
        elif cmd == "video":
            v = one("SELECT * FROM videos WHERE id=?", int(args[0])) if args and args[0].isdigit() else None
            if v and v["idea"] is not None: progress.update(v["id"], fresh=True)
            elif v: tg.say(f"#{v['id']} is one of your own videos: the Schedule screen on the setup page shows it.")
            else: tg.say("Send /video and a number. /queue shows them.")
        elif cmd == "ideas":
            for x in ([c] if c else core.channels().values()):
                tg.say("🔎 Looking for ideas. This takes a few minutes.", x["id"]); background(pl.find_ideas, x, cid=x["id"])
        elif cmd in ("pause", "resume") and c: set_paused(c, cmd == "pause")
        elif cmd in ("pause", "resume"): tg.say("Which page? " + ", ".join(core.channels()))
        elif cmd == "post":
            v = one("SELECT * FROM videos WHERE id=? AND state='ready'", int(args[0])) if args and args[0].isdigit() else None
            if v: pl.start_posting(v, core.channels()[v["channel"]])
            else: tg.say("Send /post and the number of a ready video. /queue shows them.")
        elif cmd == "voice": set_voice(args)
        elif cmd == "voices": background(voices)
        elif cmd == "here":
            if m["chat"].get("is_forum"): tg.make_topics(m["chat"]["id"]); tg.say("Done. Each page now has its own topic here.")
            else: tg.say("Turn on Topics in this group's settings and make me an admin who can manage topics, then send /here again.")
        else: tg.say(HELP)
        return
    if wait:
        core.set_kv("waiting", None); kind, i = wait
        if kind == "own": return background(own.plan, i, text)
        if kind == "istyle": return None if pl.approve_idea(i, styles.find(text) or text[:200]) else tg.say("That idea was already handled.")
        if kind == "vstyle": return restyle(i, styles.find(text) or text[:200]) == "Already handled" and tg.say("That video has already moved on, so I left it alone.")
        if kind == "idea":
            x = one("SELECT * FROM ideas WHERE id=?", i); c = core.channels()[x["channel"]]; q("UPDATE ideas SET status='changed' WHERE id=?", i)
            return background(own_idea, c, f"{x['title']}. Change it like this: {text}", cid=c["id"])
        v = one("SELECT * FROM videos WHERE id=? AND state IN ('review','script_review','draft','ready')", i)
        if not v: return tg.say("That video has already moved on, so I left it alone.")
        if v["state"] != "script_review": versions.adopt(v)  # the video as it is now stays as a version to go back to
        core.set_video(i, state="script" if kind == "words" else "submit", notes=text, rev=v["rev"] + 1, tries=0, next_try=0)
        return tg.say(f"👍 Changing #{i}. I'll send you the new version.", v["channel"])
    if stylelab.active(): return media.submit(guarded, stylelab.add_text, text)
    if pick_idea(text): return
    background(free_text, text, thread)


def on_button(data):
    """Returns the short text shown on the phone. Each change checks the current state, so old buttons do nothing."""
    kind, act, key, *rest = data.split(":")
    if kind in ("istyle", "vstyle"):
        i = int(act)
        if key == "own": core.set_kv("waiting", [kind, i]); tg.say("Describe the look in a few words, for example: <i>watercolour storybook</i>. (/cancel to leave it)"); return ""
        if kind == "vstyle": return restyle(i, key)
        return "On it! The script is next." if pl.approve_idea(i, key) else "Already handled"
    if kind == "own": return own.on_button(act, int(key))
    if kind == "ver":
        i = int(key)
        if act == "list": background(show_versions, i); return ""
        if act == "see": media.submit(guarded, watch_version, i, int(rest[0])); return "Sending it"
        if act == "use": return use_version(i, int(rest[0]))
    if kind == "nstyle": return stylelab.on_button(act)
    if kind == "upd":
        from . import updates
        return updates.from_button(act, key)
    if kind == "ok":
        a = one("SELECT * FROM approvals WHERE id=?", int(key))
        if not a or not q("UPDATE approvals SET answer=? WHERE id=? AND answer IS NULL", "no" if act == "no" else "yes", a["id"]): return "Already handled"
        if act == "all": core.set_kv(f"trust:{a['task']}", True)
        return {"no": "Refused", "yes": "Allowed", "all": "Allowed until this task ends"}[act]
    if kind == "idea":
        i = int(key)
        if act == "yes": return "On it! The script is next." if pl.approve_idea(i) else "Already handled"
        if act == "style": x = one("SELECT * FROM ideas WHERE id=?", i); show_styles("istyle", i, x["channel"], x["title"]); return ""
        if act == "no": return "Skipped" if q("UPDATE ideas SET status='no' WHERE id=? AND status='new'", i) else "Already handled"
        core.set_kv("waiting", ["idea", i]); tg.say("What should change about this idea? (/cancel to leave it)", one("SELECT channel FROM ideas WHERE id=?", i)["channel"]); return ""
    if kind == "script": return "Recording" if q("UPDATE videos SET state='voice' WHERE id=? AND state='script_review'", int(key)) else "Already handled"
    if kind == "vid":
        i = int(key); v = one("SELECT * FROM videos WHERE id=?", i)
        if act == "ok": return own.schedule(v, own.booked(v, core.channels()[v["channel"]]), "review")
        if act == "later": return "Left as it was"
        if act == "now":
            if not v or v["state"] != "ready": return "Already handled"
            pl.start_posting(v, core.channels()[v["channel"]]); return "Posting now"
        if act in ("when", "style") and v["state"] not in ("review", "draft", "ready"): return "Already handled"
        if act == "when": core.set_kv("waiting", ["own", i]); tg.say(f"When should #{i} go out? For example: <i>tomorrow 8pm</i>. You can change the caption or platforms in the same message. (/cancel to leave it)", v["channel"]); return ""
        if act == "style": show_styles("vstyle", i, v["channel"], v["title"]); return ""
        if act == "drop": return "Dropped" if pl.drop(i) else "Already handled"
        if act == "retry": return "Trying again" if pl.retry(i) else "Already handled"
        core.set_kv("waiting", [act, i]); tg.say(f"What should change in the {'picture' if act == 'pic' else 'words'} of #{i}? (/cancel to leave it)", v["channel"]); return ""
    if kind == "post":
        i, p = int(key), rest[0]
        if act == "sent":
            ok = q("UPDATE posts SET status='sent' WHERE video=? AND platform=? AND (status IN ('manual','unsure','failed') OR (status='due' AND tries>0))", i, p); pl.finish(i); return "Great!" if ok else "Already handled"
        if act == "skip":
            ok = q("UPDATE posts SET status='skipped' WHERE video=? AND platform=? AND (status='failed' OR (status='due' AND tries>0))", i, p); pl.finish(i); return "Left out" if ok else "Already handled"
        ok = q("UPDATE posts SET status='due', tries=0, next_try=0 WHERE video=? AND platform=? AND status IN ('unsure','failed')", i, p)
        q("UPDATE videos SET state='posting' WHERE id=? AND state='posted'", i) if ok else None
        return "Posting again" if ok else "Already handled"
    if kind == "page":
        d = core.kv(key); core.set_kv(key, None)
        if act == "no" or not d: return "Cancelled" if act == "no" else "Already handled"
        core.save_channel(d); chat = core.kv("chat")
        if chat: tg.make_topics(chat)
        tg.say(f"Saved <b>{esc(d['name'])}</b>." + ("" if all(x.get("voice") for x in d["cast"].values()) else "\nChoose voices with /voices and /voice before its first video."), d["id"]); return "Saved"


def menu():
    """Fills the list Telegram shows when you type /."""
    tg.api("setMyCommands", commands=[{"command": k, "description": d} for k, d in (("make", "One line in, video ideas out"), ("styles", "Pictures of every look"), ("newstyle", "Teach me a new look"), ("types", "Look for each kind of video"), ("queue", "What is scheduled and in the works"), ("video", "Where one video is, step by step"), ("versions", "Every look a video was made in"), ("upload", "Link for a big video"),
           ("stop", "Stop Claude's answer or task"), ("new", "Fresh Claude conversation"), ("screen", "See the Pi's desktop"), ("ideas", "Find video ideas"), ("status", "All pages at a glance"), ("help", "How this works"))])


def listen():
    owner = core.secrets()["owner"]
    while True:
        try:
            for u in tg.api("getUpdates", offset=core.kv("offset", 0), timeout=70, poll=50, allowed_updates=["message", "callback_query"]):
                core.set_kv("offset", u["update_id"] + 1)
                m, b = u.get("message"), u.get("callback_query")
                if (m or b or {}).get("from", {}).get("id") != owner: continue
                try:
                    if m: on_message(m)
                    else:
                        t = on_button(b["data"]) or ""; tg.api("answerCallbackQuery", callback_query_id=b["id"], text=t)
                except Exception as e:
                    core.log("bot", repr(e)); tg.say(f"⚠️ That didn't work: {esc(str(e)[:300])}")
        except Exception as e:
            core.log("telegram", repr(e)); time.sleep(5)
