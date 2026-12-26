"""A small Telegram client that talks to one owner only."""
import html, json
from pathlib import Path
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


def video(path, caption, cid=None, buttons=None, size=(1080, 1920)):
    with open(path, "rb") as f:
        return api("sendVideo", files={"video": ("video.mp4", f, "video/mp4")}, timeout=600, caption=caption[:1024], supports_streaming="true", width=size and size[0], height=size and size[1], reply_markup=buttons, **_place(cid))["message_id"]


def photo(path, caption="", cid=None, buttons=None):
    with open(path, "rb") as f:
        return api("sendPhoto", files={"photo": (Path(path).name, f)}, timeout=120, caption=caption[:1024], reply_markup=buttons, **_place(cid))["message_id"]


def album(paths, caption="", cid=None):
    """Up to 10 pictures in one message; more are sent in groups of 10."""
    paths = list(paths)
    for g in range(0, len(paths), 10):
        chunk = paths[g:g + 10]
        if len(chunk) == 1: photo(chunk[0], caption if g == 0 else "", cid); continue
        files = {f"p{i}": (Path(p).name, open(p, "rb")) for i, p in enumerate(chunk)}
        try:
            media = [{"type": "photo", "media": f"attach://p{i}", **({"caption": caption[:1024]} if i == 0 and g == 0 and caption else {})} for i in range(len(chunk))]
            api("sendMediaGroup", files=files, timeout=300, media=media, **_place(cid))
        finally:
            for _, f in files.values(): f.close()


def document(path, caption="", cid=None):
    with open(path, "rb") as f:
        return api("sendDocument", files={"document": (Path(path).name, f)}, timeout=600, caption=caption[:1024], **_place(cid))["message_id"]


def download(file_id, dest):
    """Bots can fetch files up to 20 MB; the caller checks the size first."""
    path = api("getFile", file_id=file_id)["file_path"]
    try:
        with requests.get(f"https://api.telegram.org/file/bot{core.secrets()['telegram']}/{path}", stream=True, timeout=120) as r:
            if not r.ok: raise RuntimeError(f"Telegram download: error {r.status_code}")
            with open(dest, "wb") as f:
                for b in r.iter_content(1 << 20): f.write(b)
    except requests.RequestException as e:
        raise RuntimeError(f"Telegram download: {type(e).__name__}") from None


def make_topics(chat):
    core.set_kv("chat", chat)
    for cid, c in core.channels().items():
        if not core.kv(f"topic:{chat}:{cid}"):
            core.set_kv(f"topic:{chat}:{cid}", api("createForumTopic", chat_id=chat, name=c["name"][:120])["message_thread_id"])
