"""A small Telegram client that talks to one owner only."""
import html, json
import requests
from . import core

esc = lambda x: html.escape(str(x), quote=False)


def api(method, files=None, timeout=60, poll=None, **kw):
    data = {k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in kw.items() if v is not None}
    if poll: data["timeout"] = poll
    try:
        r = requests.post(f"https://api.telegram.org/bot{core.secrets()['telegram']}/{method}", data=data, files=files, timeout=timeout).json()
    except requests.RequestException as e:
        raise RuntimeError(f"Telegram {method}: {type(e).__name__}") from None  # the address holds the bot token: keep it out of logs
    if not r.get("ok"): raise RuntimeError(f"Telegram {method}: {r.get('description')}")
    return r["result"]


def _place(cid):
    chat = core.kv("chat") or core.secrets()["owner"]
    topic = core.kv(f"topic:{chat}:{cid}") if cid else None
    return {"chat_id": chat, "message_thread_id": topic}


def keys(*rows):
    return {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in rows]}


def say(text, cid=None, buttons=None):
    """text is Telegram HTML; long messages are cut to Telegram's limit at a line end."""
    if len(text) > 4000: text = text[:3900].rsplit("\n", 1)[0] + "\n…"
    return api("sendMessage", text=text, parse_mode="HTML", link_preview_options={"is_disabled": True}, reply_markup=buttons, **_place(cid))["message_id"]


def video(path, caption, cid=None, buttons=None):
    with open(path, "rb") as f:
        return api("sendVideo", files={"video": ("video.mp4", f, "video/mp4")}, timeout=600, caption=caption[:1024], supports_streaming="true", width=1080, height=1920, reply_markup=buttons, **_place(cid))["message_id"]


def make_topics(chat):
    core.set_kv("chat", chat)
    for cid, c in core.channels().items():
        if not core.kv(f"topic:{chat}:{cid}"):
            core.set_kv(f"topic:{chat}:{cid}", api("createForumTopic", chat_id=chat, name=c["name"][:120])["message_thread_id"])
