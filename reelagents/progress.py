"""Where each made video is, step by step: one Telegram message per video that is edited as it moves, and the same steps for the setup page."""
import json, time
from datetime import datetime
from . import core, styles, telegram as tg, voice
from .core import one, vdir
from .telegram import esc

STEPS = ["Script", "Voice", "Drawing", "Your OK", "Ready to post", "Posted"]
ICON = {"done": "✅", "now": "⏳", "you": "👉", "warn": "⚠️", "failed": "⛔", "wait": "⬜"}
TRIES = 3


def _clock(ts): return datetime.fromtimestamp(ts, core.now().tzinfo).strftime("%-I:%M %p")


def _cloud_voice(v):
    """True while Claude in the cloud still has to record this video's voice."""
    return voice.by() == "cloud" and not (vdir(v["id"]) / "timing.json").exists()


def where(v, state=None):
    """(step index, status, note) for a state."""
    state = state or v["state"]
    if state == "script": return 0, "now", "Claude on this machine is writing it"
    if state == "script_review": return 0, "you", "waiting for your OK on the words"
    if state == "voice": return 1, "now", "checking the voices" if voice.by() == "cloud" else "recording it with your ElevenLabs key"
    if state == "submit":
        if _cloud_voice(v): return 1, "now", "sending it to Claude in the cloud to record"
        return 2, "now", "waiting for a free turn in Claude in the cloud"
    if state == "cloud":
        since = f" (since {_clock(v['submitted'])})" if v["submitted"] else ""
        if _cloud_voice(v): return 1, "now", f"Claude in the cloud is recording it, then draws the video{since}"
        return 2, "now", f"Claude in the cloud is drawing it{since}"
    if state == "deliver": return 3, "now", "sending you the video"
    if state == "review": return 3, "you", "the video is in this chat, waiting for your OK"
    if state == "ready": return 4, "done", "posts at " + _when(v) if v.get("due") else "goes out at the next posting time"
    if state == "posting": return 5, "now", "posting"
    if state == "posted": return 5, "done", ""
    return 0, "wait", ""


def _when(v):
    from .own import when_text
    return when_text(v["due"])


def steps(v):
    """The six steps with a status each: done, now, you, warn, failed or wait."""
    st, err = v["state"], v["error"] or ""
    failed = st == "failed"
    if failed:
        back = err.split("|")[0]; i, _, _ = where(v, back if back in ("script", "voice", "submit", "cloud", "deliver") else "script")
        status, note = "failed", f"stopped after {TRIES} tries"
    else:
        i, status, note = where(v)
        if v["tries"] and err and st in ("script", "voice", "submit", "cloud", "deliver"):
            status, note = "warn", f"try {v['tries']} of {TRIES} failed, trying again at {_clock(v['next_try'])}"
        elif err and st in ("voice", "submit", "cloud") and v["next_try"] > time.time():  # waiting for Claude or the voice budget
            status, note = "warn", f"waiting until {_clock(v['next_try'])}"
    out = []
    for k, label in enumerate(STEPS):
        if k < i: out.append({"label": label, "status": "done", "note": ""})
        elif k == i: out.append({"label": label, "status": status, "note": note})
        else: out.append({"label": label, "status": "wait", "note": ""})
    return out


def info(v):
    """What the setup page shows for one video."""
    c = core.channels().get(v["channel"]) or {}
    active = v["state"] in ("script", "voice", "submit", "cloud", "deliver")
    return {"id": v["id"], "title": v["title"], "page": c.get("name", v["channel"]), "style": styles.name(v["style"]) if v["style"] else "", "state": v["state"],
            "steps": steps(v), "error": problem(v),
            "tries": v["tries"], "next_try": v["next_try"] if active and v["next_try"] > time.time() else None, "session": v["session"] or None,
            "can_retry": v["state"] == "failed" or (active and v["next_try"] > time.time()), "can_drop": v["state"] in ("failed", "review", "script_review", "ready") or active,
            "created": v["created"]}


def problem(v):
    """The last error, while it still matters: the video stopped, or it is waiting to try again."""
    if not v["error"] or v["state"] in ("review", "ready", "posting", "posted", "dropped"): return None
    if v["state"] == "failed" or v["tries"] or v["next_try"] > time.time(): return v["error"].split("|", 1)[-1] if v["state"] == "failed" else v["error"]
    return None


def text(v):
    c = core.channels().get(v["channel"]) or {}
    lines = [f"🎬 <b>#{v['id']} {esc(v['title'])}</b>", f"<i>{esc(c.get('name', v['channel']))}{' · ' + esc(styles.name(v['style'])) if v['style'] else ''}</i>", ""]
    for s in steps(v):
        lines.append(f"{ICON[s['status']]} {s['label']}" + (f": {esc(s['note'])}" if s["note"] else ""))
    err = problem(v)
    if err: lines += ["", f"<i>{esc(err[:500])}</i>"]
    if v["session"]: lines += ["", f"Claude's run in the cloud: {esc(v['session'])}"]
    from . import versions
    kept = versions.listing(v) if v["state"] in versions.PICKABLE else []
    cur = next((x for x in kept if x["current"]), None)
    if cur and len(kept) > 1: lines += ["", f"🗂 Version {cur['n']} of {len(kept)} ({esc(cur['style'] or 'same look')}) is the one that goes out."]
    if v["state"] == "failed": lines += ["", "Try again picks up at the step that stopped, and keeps the script and every voice line already made."]
    return "\n".join(lines)


def buttons(v):
    if v["state"] == "failed": return tg.keys([("🔁 Try again", f"vid:retry:{v['id']}"), ("🗑 Drop", f"vid:drop:{v['id']}")])
    if v["state"] in ("script", "voice", "submit", "cloud") and v["tries"] and v["next_try"] > time.time(): return tg.keys([("▶️ Try now", f"vid:retry:{v['id']}")])
    from . import versions
    if v["state"] in versions.PICKABLE:
        n = len(versions.all_of(v["id"]))
        if n > 1: return tg.keys([(f"🗂 Versions ({n})", f"ver:list:{v['id']}")])
    return None


def update(vid, fresh=False):
    """Edits the video's progress message, or sends one. Never lets a Telegram hiccup stop the pipeline."""
    try:
        v = one("SELECT * FROM videos WHERE id=?", vid)
        if not v or v["idea"] is None: return  # your own uploaded videos have the Schedule screen instead
        if v["state"] == "dropped":
            body, keys = f"🗑 <b>#{v['id']} {esc(v['title'])}</b> was dropped.", None
        else: body, keys = text(v), buttons(v)
        mark = json.dumps([body, keys], ensure_ascii=False)
        msg = core.kv(f"progress:{vid}")
        if msg and not fresh and core.kv(f"progress_text:{vid}") == mark: return
        if msg and not fresh:
            try:
                tg.api("editMessageText", chat_id=tg._place(v["channel"])["chat_id"], message_id=msg, text=body, parse_mode="HTML",
                       link_preview_options={"is_disabled": True}, reply_markup=keys or {"inline_keyboard": []})
                core.set_kv(f"progress_text:{vid}", mark); return
            except RuntimeError as e:
                if "not modified" in str(e): core.set_kv(f"progress_text:{vid}", mark); return
                core.log("progress", vid, e)  # the message was deleted or is too old to edit: send a new one
        core.set_kv(f"progress:{vid}", tg.say(body, v["channel"], keys)); core.set_kv(f"progress_text:{vid}", mark)
    except Exception as e:
        core.log("progress", vid, repr(e))


def made(days=14):
    """Videos Claude makes, newest first, for the setup page: everything still on its way, plus the last two weeks of finished ones."""
    rows = core.q("SELECT * FROM videos WHERE idea IS NOT NULL AND (state NOT IN ('posted','dropped') OR created>?) ORDER BY id DESC LIMIT 60", time.time() - days * 86400)
    return [info(v) for v in rows]


def sync():
    """Keeps every progress message current, whoever moved the video (a button, the setup page, Claude). Only changed messages are edited."""
    for v in core.q("SELECT id FROM videos WHERE idea IS NOT NULL AND state NOT IN ('posted','dropped') AND created>?", time.time() - 30 * 86400):
        if core.kv(f"progress:{v['id']}"): update(v["id"])
