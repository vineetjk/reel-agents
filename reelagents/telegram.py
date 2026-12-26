"""A small Telegram client that talks to one owner only."""
import html, json, re, time
from pathlib import Path
import requests
from . import core

esc = lambda x: html.escape(str(x), quote=False)
WAIT = (3, 8)  # seconds before trying a dropped call again


def _reason(e, token=""):
    """A short cause for a failed call, without the address (it holds the bot token)."""
    text = str(e)
    if "Caused by " in text: text = text.split("Caused by ", 1)[1].rstrip(")")
    text = re.sub(r"<[^>]*?object at 0x[0-9a-f]+>:?\s*", "", text)
    if token: text = text.replace(token, "…")
    return f"{type(e).__name__}: {text.strip()[:160]}" if text.strip() else type(e).__name__


def api(method, files=None, timeout=60, poll=None, tries=3, **kw):
    """Calls the Bot API. A dropped connection is tried again (files are rewound), except for getUpdates, whose loop retries itself."""
    data = {k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in kw.items() if v is not None}
    if poll: data["timeout"] = poll
    token = core.secrets()["telegram"]; tries = 1 if method == "getUpdates" else max(1, tries)
    for n in range(tries):
        for v in (files or {}).values():
            f = v[1] if isinstance(v, tuple) else v
            if hasattr(f, "seek"): f.seek(0)
        try:
            r = requests.post(f"https://api.telegram.org/bot{token}/{method}", data=data, files=files, timeout=timeout).json()
            break
        except requests.ConnectionError as e:
            if n + 1 < tries: time.sleep(WAIT[min(n, len(WAIT) - 1)]); continue
            raise RuntimeError(f"Telegram {method}: {_reason(e, token)}") from None
        except requests.RequestException as e:
            raise RuntimeError(f"Telegram {method}: {_reason(e, token)}") from None  # the address holds the bot token: keep it out of logs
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
    """Up to 10 pictures in one message; more are sent in groups of 10. If Telegram won't take a group, the pictures go one by one."""
    paths = list(paths)
    for g in range(0, len(paths), 10):
        chunk, cap = paths[g:g + 10], caption if g == 0 else ""
        if len(chunk) == 1: photo(chunk[0], cap, cid); continue
        files = {f"p{i}": (Path(p).name, open(p, "rb"), "image/jpeg") for i, p in enumerate(chunk)}
        try:
            media = [{"type": "photo", "media": f"attach://p{i}", **({"caption": cap[:1024]} if i == 0 and cap else {})} for i in range(len(chunk))]
            api("sendMediaGroup", files=files, timeout=300, media=media, **_place(cid))
        except RuntimeError as e:
            core.log("telegram", f"{e}; sending the pictures one by one")
            for i, p in enumerate(chunk): photo(p, cap if i == 0 else "", cid)
        finally:
            for _, f, _ in files.values(): f.close()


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
