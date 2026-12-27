"""The setup page: `reel-agents serve` runs a small web server where everything is set up and connected.

The agents themselves (Telegram bot, scheduler, posting) start in the same program as soon as Telegram is paired.
Secrets typed into the page go to data/secrets.json (readable by this user only) and are never sent back to the browser.

Access: on first start the program writes a one-time setup code to data/setup-code and prints the address with it.
Whoever opens that address chooses the password; after that the page needs the password."""
import hashlib, hmac, json, mimetypes, os, re, secrets as rnd, shutil, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse
from zoneinfo import ZoneInfo
import requests, yaml
from . import __version__, core, telegram as tg

UI = core.ROOT / "reelagents" / "webui"
AUTH = lambda: core.DATA / "admin.json"
CODE = lambda: core.DATA / "setup-code"
SESSION_DAYS = 30
COOKIE = "reel_session"
_lock = threading.RLock()
_state = {"agents": False, "since": None, "pair": None, "meta": {}, "google": {}, "fails": {}}


class Problem(Exception):
    """A message for the person at the page (HTTP 400)."""


# ---- password and sessions ----
def _auth():
    try: return json.loads(AUTH().read_text())
    except (OSError, ValueError): return {}


def _save_auth(a):
    core.DATA.mkdir(parents=True, exist_ok=True); tmp = AUTH().with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f: json.dump(a, f)
    os.replace(tmp, AUTH())


def _hash(pw, salt): return hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32).hex()


def claimed(): return bool(_auth().get("hash"))


def setup_code():
    """The one-time code for the first visit; made once, removed when the password is chosen."""
    if claimed(): return None
    if not CODE().exists():
        core.DATA.mkdir(parents=True, exist_ok=True)
        fd = os.open(CODE(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: f.write("-".join(rnd.token_hex(2) for _ in range(3)))
    return CODE().read_text().strip()


def set_password(pw):
    if len(pw) < 8: raise Problem("Use at least 8 characters for the password.")
    salt = rnd.token_hex(16)
    with _lock: a = _auth(); a.update(hash=_hash(pw, salt), salt=salt, sessions={}); _save_auth(a)
    CODE().unlink(missing_ok=True)


def check_password(pw):
    a = _auth()
    return bool(a.get("hash")) and hmac.compare_digest(_hash(pw, a["salt"]), a["hash"])


def new_session():
    t = rnd.token_urlsafe(32)
    with _lock:
        a = _auth(); now = time.time()
        a["sessions"] = {k: v for k, v in a.get("sessions", {}).items() if v > now}
        a["sessions"][hashlib.sha256(t.encode()).hexdigest()] = now + SESSION_DAYS * 86400; _save_auth(a)
    return t


def valid_session(t):
    if not t: return False
    return _auth().get("sessions", {}).get(hashlib.sha256(t.encode()).hexdigest(), 0) > time.time()


def end_session(t):
    with _lock:
        a = _auth(); a.get("sessions", {}).pop(hashlib.sha256((t or "").encode()).hexdigest(), None); _save_auth(a)


# ---- addresses ----
def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("10.255.255.255", 1)); return s.getsockname()[0]
    except OSError: return "127.0.0.1"
    finally: s.close()


def port(): return int(os.environ.get("REEL_PORT") or core.config().get("setup_port") or 8090)


def addresses():
    host = socket.gethostname().split(".")[0]
    return [f"http://{lan_ip()}:{port()}", f"http://{host}.local:{port()}", f"http://localhost:{port()}"]


def setup_url():
    code = setup_code()
    return addresses()[0] + (f"/#/welcome?code={code}" if code else "/")


# ---- what is set up ----
def _run(*cmd, timeout=20, env=None):
    try:
        r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, env=env)
        return r.returncode, (r.stdout or r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e: return 1, str(e)


def claude_state():
    path = core.find_tool("claude")
    if not path: return {"installed": False, "version": None, "signed_in": False, "method": None}
    _, ver = _run(path, "--version")
    rc, out = _run(path, "auth", "status", "--json", env=core.claude_env())
    try: st = json.loads(out) if rc == 0 else {}
    except ValueError: st = {}
    token = bool(core.secrets().get("claude_token"))
    signed = bool(st.get("loggedIn")) or token
    return {"installed": True, "version": ver.split()[0] if ver else None, "signed_in": signed, "token_saved": token,
            "method": "token" if token else st.get("authMethod"), "last_test": core.kv("claude_test")}


def _hint(tool):
    mac, apt = sys.platform == "darwin", shutil.which("apt-get")
    pkgs = {"ffmpeg": "ffmpeg", "git": "git", "ssh-keygen": "openssh-client", "Xtigervnc": "tigervnc-standalone-server", "xdotool": "xdotool", "scrot": "scrot"}
    if tool == "claude": return "curl -fsSL https://claude.ai/install.sh | bash"
    if mac: return f"brew install {'openssh' if tool == 'ssh-keygen' else tool}"
    return f"sudo apt-get install -y {pkgs.get(tool, tool)}" if apt else f"Install {tool} with your system's package manager"


def _starts(path):
    """None when the program runs from here; otherwise what it said. A found program can still fail to start (wrong libraries)."""
    try: r = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e: return f"won't start: {e}"[:200]
    if r.returncode == 0: return None
    first = next((x.strip() for x in r.stderr.splitlines() if x.strip()), f"exit code {r.returncode}")
    return f"won't start: {first}"[:200]


def system_checks():
    out = []
    for t, why, need in (("ffmpeg", "checks and converts videos", True), ("ffprobe", "reads video details", True), ("git", "sends video jobs to Claude in the cloud", False),
                         ("ssh-keygen", "makes the deploy key for the jobs repo", False)):
        p = core.find_tool(t); bad = _starts(p) if p and t in ("ffmpeg", "ffprobe") else None
        out.append({"id": t, "label": t, "why": why, "ok": bool(p) and not bad, "required": need, "detail": bad or p or "not found",
                    "fix": None if p and not bad else f"Run {t} -version in a terminal: if it fails there too, reinstall ffmpeg" if bad else _hint("ffmpeg" if t == "ffprobe" else t)})
    if sys.platform.startswith("linux"):
        miss = [t for t in ("Xtigervnc", "xdotool", "scrot") if not core.find_tool(t)]
        out.append({"id": "desktop", "label": "Claude's desktop", "why": "lets Claude Code see and use a screen on this machine", "ok": not miss, "required": False,
                    "detail": "ready" if not miss else "missing " + ", ".join(miss), "fix": None if not miss else _hint(miss[0]) + "".join(" " + _hint(m).split()[-1] for m in miss[1:])})
    else:
        out.append({"id": "desktop", "label": "Claude's desktop", "why": "only on Linux and Raspberry Pi; /claude still works for files and commands", "ok": True, "required": False, "detail": "not used on macOS", "fix": None})
    free = shutil.disk_usage(core.DATA if core.DATA.exists() else Path.home()).free
    out.append({"id": "disk", "label": "Free space", "why": "videos are kept for a while before posting", "ok": free > 2e9, "required": True, "detail": f"{free / 1e9:.1f} GB free", "fix": None if free > 2e9 else "Free some space"})
    return out


def overview():
    s, chans = core.secrets(), core.channels()
    cl = claude_state(); system = system_checks()
    conn = {cid: {p: bool(core.accounts(cid).get(p)) for p in ("instagram", "facebook", "youtube")} for cid in chans}
    steps = [
        {"id": "system", "title": "This machine", "done": all(c["ok"] for c in system if c["required"]), "optional": False},
        {"id": "claude", "title": "Claude Code", "done": cl["installed"] and cl["signed_in"], "optional": False},
        {"id": "telegram", "title": "Telegram bot", "done": {"telegram", "owner"} <= set(s), "optional": False},
        {"id": "pages", "title": "Pages", "done": bool(chans) and not any(core.check_channel(c) for c in chans.values()), "optional": False},
        {"id": "accounts", "title": "Instagram, Facebook and YouTube", "done": any(any(v.values()) for v in conn.values()), "optional": True},
        {"id": "studio", "title": "Video studio", "done": core.studio(), "optional": True},
    ]
    from . import updates
    return {"version": __version__, "system": core.system(), "data_dir": str(core.DATA), "addresses": addresses(), "update": updates.state(),
            "agents": {"running": _state["agents"], "since": _state["since"]}, "steps": steps, "claude": cl, "connections": conn,
            "bot": core.kv("bot_name"), "owner": core.kv("owner_name")}


# ---- agents ----
def agents_ready(): return {"telegram", "owner"} <= set(core.secrets())


def start_agents():
    """Starts the bot, the scheduler and posting once; does nothing until Telegram is paired."""
    with _lock:
        if _state["agents"] or not agents_ready(): return False
        _state.update(agents=True, since=time.time())
    from . import assistant, bot, own, pipeline, progress, web
    from .__main__ import loop
    for f in (pipeline.recover, assistant.recover, bot.menu):
        try: f()
        except Exception as e: core.log("start", repr(e))
    try: web.serve()
    except OSError as e: core.log("the upload page could not start:", e)
    loop(own.watch, 5); loop(bot.run_asks, 2); loop(pipeline.work_once, 20); loop(pipeline.post_once, 30); loop(pipeline.daily, 1800); loop(progress.sync, 30)
    threading.Thread(target=bot.listen, daemon=True, name="bot").start()
    core.log("agents are running"); return True


def restart(delay=0.8):
    """Starts this program again so that new settings (port, bot token) take effect. A service manager would also restart it."""
    def go():
        time.sleep(delay); core.log("restarting"); sys.stdout.flush()
        cmd = core.self_cmd("serve"); os.execve(cmd[0], cmd, {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    threading.Thread(target=go, daemon=True).start()


# ---- Claude ----
def claude_token(body):
    t = str(body.get("token") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_\-]{20,400}", t): raise Problem("That doesn't look like a token from `claude setup-token`. Copy the whole line it prints.")
    core.save_secrets(claude_token=t); core.set_kv("claude_test", None); return claude_state()


def claude_test():
    from . import brain
    try:
        ok = brain.ask("Reply with ok=true.", brain.obj(ok=brain.B))["ok"]
        r = {"ok": bool(ok), "message": "Claude answered.", "at": time.time()}
    except Exception as e:
        r = {"ok": False, "message": str(e)[:300], "at": time.time()}
    core.set_kv("claude_test", r); return r


# ---- Telegram ----
def telegram_token(body):
    t = str(body.get("token") or "").strip()
    if not re.fullmatch(r"\d{5,15}:[A-Za-z0-9_\-]{30,60}", t): raise Problem("A bot token looks like 123456789:ABC… Copy it from @BotFather.")
    try: me = requests.get(f"https://api.telegram.org/bot{t}/getMe", timeout=30).json()
    except requests.RequestException as e: raise Problem(f"Couldn't reach Telegram ({type(e).__name__}). Check this machine's internet.") from None
    if not me.get("ok"): raise Problem("Telegram doesn't know that token. Copy it again from @BotFather.")
    changed = core.secrets().get("telegram") != t
    core.save_secrets(telegram=t, **({"owner": None} if changed else {}))
    core.set_kv("bot_name", "@" + me["result"]["username"])
    restarting = changed and _state["agents"]
    if changed: core.set_kv("owner_name", None); core.set_kv("offset", 0)
    if restarting: restart()  # the running bot still listens with the old token
    return {"bot": core.kv("bot_name"), "paired": "owner" in core.secrets(), "restarting": restarting}


def pair_start():
    if "telegram" not in core.secrets(): raise Problem("Save the bot token first.")
    if _state["agents"]: raise Problem("The bot is running. Disconnect Telegram first, then pair again.")
    with _lock:
        p = _state["pair"]
        if p and p["until"] > time.time() and p["status"] == "waiting": return _pair_view()
        _state["pair"] = {"code": str(rnd.randbelow(900000) + 100000), "until": time.time() + 600, "status": "waiting"}
    threading.Thread(target=_pair_wait, args=(_state["pair"],), daemon=True, name="pair").start()
    return _pair_view()


def _pair_wait(p):
    off = 0
    while p["until"] > time.time() and p["status"] == "waiting":
        try:
            for u in tg.api("getUpdates", offset=off, timeout=40, poll=25):
                off = u["update_id"] + 1; m = u.get("message", {})
                if m.get("text", "").strip() == p["code"] and m.get("chat", {}).get("type") == "private":
                    f = m["from"]; core.save_secrets(owner=f["id"]); core.set_kv("offset", off)
                    core.set_kv("owner_name", " ".join(x for x in (f.get("first_name"), f.get("last_name")) if x) or f.get("username") or str(f["id"]))
                    p["status"] = "paired"; tg.say("👋 Connected. I'll only listen to you."); start_agents(); return
        except Exception as e:
            core.log("pairing", repr(e)); time.sleep(3)
    if p["status"] == "waiting": p["status"] = "expired"


def _pair_view():
    p = _state["pair"] or {}
    return {"code": p.get("code"), "status": "paired" if "owner" in core.secrets() else p.get("status", "idle"), "until": p.get("until"),
            "bot": core.kv("bot_name"), "owner": core.kv("owner_name")}


def telegram_disconnect():
    core.save_secrets(owner=None); core.set_kv("owner_name", None); _state["pair"] = None
    was = _state["agents"]
    if was: restart()
    return {"restarting": was}


# ---- settings (data/config.yaml) ----
TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
SETTINGS = {  # path: (type, check)
    "timezone": (str, lambda v: ZoneInfo(v) and True), "claude.model": (str, lambda v: re.fullmatch(r"[\w.\-\[\]]{2,60}", v)),
    "claude.timeout_s": (int, lambda v: 60 <= v <= 3600), "approve_script": (bool, None),
    "quiet_hours": (list, lambda v: len(v) == 2 and all(TIME.fullmatch(str(x)) for x in v)), "keep_days": (int, lambda v: 1 <= v <= 365),
    "upload_port": (int, lambda v: 1024 <= v <= 65535), "setup_port": (int, lambda v: 1024 <= v <= 65535),
    "assistant.model": (str, lambda v: re.fullmatch(r"[\w.\-\[\]]{2,60}", v)), "assistant.workspace": (str, lambda v: 0 < len(v) < 300),
    "assistant.timeout_min": (int, lambda v: 5 <= v <= 600), "render.parallel": (int, lambda v: 1 <= v <= 4), "render.timeout_min": (int, lambda v: 10 <= v <= 600),
}


def _get(d, path):
    for k in path.split("."): d = (d or {}).get(k)
    return d


def settings_get():
    c = core.config(); return {k: _get(c, k) for k in SETTINGS}


def settings_put(body):
    f = core.DATA / "config.yaml"; mine = (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}
    before = settings_get(); bad = []
    for k, v in body.items():
        if k not in SETTINGS: continue
        kind, ok = SETTINGS[k]
        try:
            v = kind(v) if kind is not list else list(v)
            if ok and not ok(v): raise ValueError
        except Exception: bad.append(k); continue
        *head, last = k.split("."); d = mine
        for h in head: d = d.setdefault(h, {})
        d[last] = v
    if bad: raise Problem("Please check: " + ", ".join(bad))
    core.DATA.mkdir(parents=True, exist_ok=True); tmp = f.with_suffix(".tmp")
    tmp.write_text(yaml.safe_dump(mine, allow_unicode=True, sort_keys=False)); os.replace(tmp, f)
    after = settings_get()
    return {"settings": after, "restart": any(before[k] != after[k] for k in ("setup_port", "upload_port"))}


# ---- pages ----
FORM = ("name", "theme", "audience", "language", "language_code", "tone", "style", "seconds", "hashtags", "footer", "ai_label", "made_for_kids", "paused", "queue_target")


def _summary(c):
    acc = core.accounts(c["id"])
    return {**c, "problems": core.check_channel(c), "accounts": {p: (acc[p].get("name") if acc.get(p) else None) for p in ("instagram", "facebook", "youtube")},
            "yaml": yaml.safe_dump(c, allow_unicode=True, sort_keys=False)}


def pages(): return [_summary(c) for c in core.channels().values()]


def _cast(old, new):
    """The characters as edited on the setup page: name, who they are and their voice. A character kept by name keeps its drawn look."""
    if not isinstance(new, dict) or not new: raise Problem("A page needs at least one character, for example a narrator.")
    out = {}
    for k, v in new.items():
        k = str(k).strip().lower()
        if not re.fullmatch(r"[a-z0-9_]{1,30}", k): raise Problem(f"Character names are 1 to 30 of a–z, 0–9 and _ (got {k[:30]!r}).")
        v = v if isinstance(v, dict) else {}
        out[k] = {**(old.get(k) or {}), "about": str(v.get("about") or "").strip()[:200], "voice": str(v.get("voice") or "").strip()[:80]}
    return out


def page_put(cid, body):
    chans = core.channels()
    if cid not in chans: raise Problem("No such page.")
    c = dict(chans[cid])
    for k in FORM:
        if k in body: c[k] = body[k]
    if "schedule" in body: c["schedule"] = {"days": list(body["schedule"].get("days") or []), "times": sorted(str(t) for t in body["schedule"].get("times") or [])}
    if "platforms" in body: c["platforms"] = {p: m for p, m in body["platforms"].items() if p in ("instagram", "facebook", "youtube")}
    for k in ("topics", "avoid"):
        if k in body: c[k] = [str(x).strip() for x in (body[k] or []) if str(x).strip()][:30]
    if "cast" in body: c["cast"] = _cast(c.get("cast") or {}, body["cast"])
    if isinstance(c.get("hashtags"), str): c["hashtags"] = [h if h.startswith("#") else "#" + h for h in c["hashtags"].split()]
    for k in ("seconds", "queue_target"):
        if k in c and c[k] not in (None, ""): c[k] = int(c[k])
    try: core.save_channel(c)
    except ValueError as e: raise Problem(str(e)) from None
    return _summary(c)


def page_yaml(cid, body):
    try: c = yaml.safe_load(body.get("yaml") or "")
    except yaml.YAMLError as e: raise Problem(f"That isn't valid YAML: {str(e)[:200]}") from None
    if not isinstance(c, dict) or c.get("id") != cid: raise Problem(f"The YAML must describe one page with id: {cid}")
    try: core.save_channel(c)
    except ValueError as e: raise Problem(str(e)) from None
    return _summary(c)


def page_new(body):
    cid = str(body.get("id") or "").strip().lower(); name = str(body.get("name") or "").strip()
    if cid in core.channels(): raise Problem("A page with that id already exists.")
    tpl = next((core.ROOT / "channels").glob("*.yaml"), None)
    c = yaml.safe_load(tpl.read_text()) if tpl else {}
    c.update(id=cid, name=name or cid, platforms={"instagram": "manual", "facebook": "off", "youtube": "manual"},
             cast={"narrator": {"about": "warm off-screen storyteller, voice only, never drawn", "voice": ""}})  # the example page's characters are not copied
    try: core.save_channel(c)
    except ValueError as e: raise Problem(str(e)) from None
    return _summary(c)


def page_delete(cid):
    f = core.channel_dir() / f"{cid}.yaml"
    if not f.exists(): raise Problem("No such page.")
    f.unlink(); a = core.secrets().get("accounts", {}); a.pop(cid, None); core.save_secrets(accounts=a); return {"ok": True}


def account_delete(cid, platform):
    a = core.secrets().get("accounts", {}); (a.get(cid) or {}).pop(platform, None); core.save_secrets(accounts=a); return {"ok": True}


# ---- Instagram and Facebook ----
def meta_pages(body):
    from . import publish
    app, sec, tok = (str(body.get(k) or "").strip() for k in ("app_id", "app_secret", "user_token"))
    if not (app and sec and tok): raise Problem("Fill in the app ID, app secret and user token.")
    g = publish._graph()
    try:
        long = publish._ok(requests.get(f"{g}/oauth/access_token", params={"grant_type": "fb_exchange_token", "client_id": app, "client_secret": sec, "fb_exchange_token": tok}, timeout=60))["access_token"]
        found = publish._ok(requests.get(f"{g}/me/accounts", params={"fields": "id,name,access_token,instagram_business_account{id,username}", "limit": 100, "access_token": long}, timeout=60))["data"]
    except Exception as e: raise Problem(f"Meta said: {str(e)[:250]}") from None
    if not found: raise Problem("This token can see no Facebook Pages. Tick your Page when you create the token.")
    nonce = rnd.token_urlsafe(12); _state["meta"] = {nonce: {"pages": found, "until": time.time() + 900}}
    return {"nonce": nonce, "pages": [{"id": p["id"], "name": p["name"], "instagram": (p.get("instagram_business_account") or {}).get("username")} for p in found]}


def meta_connect(body):
    hold = _state["meta"].get(str(body.get("nonce")))
    if not hold or hold["until"] < time.time(): raise Problem("That list has expired. Find the pages again.")
    cid = body.get("page"); p = next((x for x in hold["pages"] if x["id"] == body.get("facebook_page")), None)
    if cid not in core.channels() or not p: raise Problem("Choose a page.")
    core.save_account(cid, "facebook", {"id": p["id"], "name": p["name"], "token": p["access_token"]})
    ig = p.get("instagram_business_account")
    if ig: core.save_account(cid, "instagram", {"id": ig["id"], "name": ig["username"], "token": p["access_token"]})
    _state["meta"] = {}
    return {"facebook": p["name"], "instagram": ig and ig["username"]}


# ---- YouTube ----
def google_client(body):
    cid, sec = str(body.get("client_id") or "").strip(), str(body.get("client_secret") or "").strip()
    if not cid.endswith(".apps.googleusercontent.com") or not sec: raise Problem("Paste the OAuth client ID (it ends in .apps.googleusercontent.com) and its secret.")
    core.save_secrets(google={"client_id": cid, "client_secret": sec}); return {"saved": True}


def google_start(body):
    a = core.secrets().get("google")
    if not a: raise Problem("Save the Google OAuth client first.")
    if body.get("page") not in core.channels(): raise Problem("Choose a page.")
    state, back = rnd.token_urlsafe(16), f"http://localhost:{port()}/api/oauth/google"
    _state["google"] = {state: {"page": body["page"], "back": back, "until": time.time() + 900}}
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({"client_id": a["client_id"], "redirect_uri": back, "response_type": "code", "access_type": "offline",
          "prompt": "consent", "state": state, "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"})
    return {"url": url, "redirect": back}


def google_finish(address):
    from . import publish
    u = parse_qs(urlparse(str(address).strip()).query); st = (u.get("state") or [""])[0]
    hold = _state["google"].get(st)
    if not hold or hold["until"] < time.time(): raise Problem("That address is from another or an old attempt. Start the sign-in again.")
    if u.get("error"): raise Problem(f"Google said: {u['error'][0]}")
    if not u.get("code"): raise Problem("That address has no code in it. Copy the whole address from the browser's address bar.")
    a = core.secrets()["google"]
    try:
        t = publish._ok(requests.post("https://oauth2.googleapis.com/token", data={**a, "code": u["code"][0], "redirect_uri": hold["back"], "grant_type": "authorization_code"}, timeout=60))
        me = publish._ok(requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"}, headers={"Authorization": "Bearer " + t["access_token"]}, timeout=60)).get("items")
    except Exception as e: raise Problem(f"Google said: {str(e)[:250]}") from None
    if not me: raise Problem("That Google account has no YouTube channel.")
    if not t.get("refresh_token"): raise Problem("Google gave no lasting sign-in. Remove the app's access in your Google account settings and try again.")
    core.save_account(hold["page"], "youtube", {"refresh_token": t["refresh_token"], "name": me[0]["snippet"]["title"]}); _state["google"] = {}
    return {"youtube": me[0]["snippet"]["title"], "page": hold["page"]}


# ---- video studio ----
def _pub():
    from . import cloud
    f = cloud.KEY().with_suffix(".pub"); return f.read_text().strip() if f.exists() else None


def _progress():
    from . import progress
    return progress


def _pl():
    from . import pipeline
    return pipeline


def _voice_by():
    from . import voice
    return voice.by()


def _making(f, i, no):
    if not f(i): raise Problem(no)
    return {"videos": _progress().made()}


def studio_get():
    s = core.secrets(); st = core.config().get("studio") or {}
    cl = s.get("cloud") or {}
    return {"elevenlabs": bool(s.get("elevenlabs")), "cloud_url": cl.get("url", ""), "cloud_token": bool(cl.get("token")),
            "repo": st.get("repo", ""), "branch": st.get("branch", "main"), "git_name": st.get("git_name", ""), "git_email": st.get("git_email", ""),
            "deploy_key": _pub(), "ready": core.studio(), "voice_by": _voice_by(),
            "sound_music": str((core.config().get("sound") or {}).get("music", "story")), "sound_effects": bool((core.config().get("sound") or {}).get("effects", True))}


def studio_put(body):
    s = core.secrets()
    if body.get("elevenlabs"): core.save_secrets(elevenlabs=str(body["elevenlabs"]).strip())
    url = str(body.get("cloud_url") or "").strip()
    if url:
        if not re.fullmatch(r"https://api\.anthropic\.com/v1/claude_code/routines/[\w-]+/fire", url): raise Problem("The Fire URL should look like https://api.anthropic.com/v1/claude_code/routines/…/fire")
        tok = str(body.get("cloud_token") or "").strip() or (s.get("cloud") or {}).get("token")
        if not tok: raise Problem("Paste the token that was shown with the Fire URL.")
        core.save_secrets(cloud={"url": url, "token": tok})
    if body.get("voice_by") in ("cloud", "pi"):
        f = core.DATA / "config.yaml"; mine = (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}
        mine.setdefault("voice", {})["by"] = body["voice_by"]; core.DATA.mkdir(parents=True, exist_ok=True); f.write_text(yaml.safe_dump(mine, allow_unicode=True, sort_keys=False))
    snd = {**({"music": body["sound_music"]} if body.get("sound_music") in ("story", "bed", "off") else {}), **({"effects": body["sound_effects"]} if isinstance(body.get("sound_effects"), bool) else {})}
    if snd:
        f = core.DATA / "config.yaml"; mine = (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}
        mine.setdefault("sound", {}).update(snd); core.DATA.mkdir(parents=True, exist_ok=True); f.write_text(yaml.safe_dump(mine, allow_unicode=True, sort_keys=False))
    rep = {k: str(body[k]).strip() for k in ("repo", "branch", "git_name", "git_email") if k in body}
    if rep.get("repo") and not re.fullmatch(r"(git@[\w.\-]+:[\w.\-]+/[\w.\-]+?(\.git)?|https://[\w.\-]+/[\w.\-]+/[\w.\-]+?(\.git)?)", rep["repo"]): raise Problem("The repo should look like git@github.com:you/reel-agents.git")
    if rep.get("git_email") and "@" not in rep["git_email"]: raise Problem("That email address doesn't look right.")
    if rep:
        f = core.DATA / "config.yaml"; mine = (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}
        mine.setdefault("studio", {}).update(rep); core.DATA.mkdir(parents=True, exist_ok=True); f.write_text(yaml.safe_dump(mine, allow_unicode=True, sort_keys=False))
    return studio_get()


def studio_forget(what):
    if what == "elevenlabs": core.save_secrets(elevenlabs=None)
    elif what == "cloud": core.save_secrets(cloud=None)
    else: raise Problem("Unknown item.")
    return studio_get()


def deploy_key():
    from . import cloud
    kg = core.find_tool("ssh-keygen")
    if not kg: raise Problem("ssh-keygen is missing on this machine. " + _hint("ssh-keygen"))
    k = cloud.KEY()
    if not k.exists():
        core.DATA.mkdir(parents=True, exist_ok=True)
        rc, out = _run(kg, "-t", "ed25519", "-N", "", "-q", "-C", f"reel-agents@{socket.gethostname()}", "-f", k)
        if rc: raise Problem(f"ssh-keygen failed: {out[-200:]}")
    return studio_get()


def studio_check():
    from . import cloud
    res = []
    s = core.secrets()
    if s.get("elevenlabs"):
        try:
            r = requests.get("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": s["elevenlabs"]}, timeout=60); r.raise_for_status()
            res.append({"id": "elevenlabs", "ok": True, "message": f"{len(r.json().get('voices', []))} voices"})
        except Exception as e: res.append({"id": "elevenlabs", "ok": False, "message": str(e)[:200]})
    try:
        cloud.repo(); cloud.git("push", "-q", "--dry-run", "origin", "HEAD:refs/heads/job/setup-check")
        res.append({"id": "repo", "ok": True, "message": "can push jobs"})
    except Exception as e: res.append({"id": "repo", "ok": False, "message": str(e)[:300]})
    return {"checks": res}


# ---- the web server ----
ROUTES = []


def route(method, pattern, public=False):
    def add(f): ROUTES.append((method, re.compile(f"^{pattern}$"), f, public)); return f
    return add


route("GET", "/api/overview")(lambda h, m, b: overview())
route("GET", "/api/system")(lambda h, m, b: {"checks": system_checks(), "claude": claude_state()})
route("PUT", "/api/claude/token")(lambda h, m, b: claude_token(b))
route("DELETE", "/api/claude/token")(lambda h, m, b: (core.save_secrets(claude_token=None), claude_state())[1])
route("POST", "/api/claude/test")(lambda h, m, b: claude_test())
route("PUT", "/api/telegram/token")(lambda h, m, b: telegram_token(b))
route("POST", "/api/telegram/pair")(lambda h, m, b: pair_start())
route("GET", "/api/telegram/pair")(lambda h, m, b: _pair_view())
route("POST", "/api/telegram/disconnect")(lambda h, m, b: telegram_disconnect())
route("GET", "/api/settings")(lambda h, m, b: settings_get())
route("PUT", "/api/settings")(lambda h, m, b: settings_put(b))
route("GET", "/api/pages")(lambda h, m, b: pages())
route("POST", "/api/pages")(lambda h, m, b: page_new(b))
route("PUT", r"/api/pages/([a-z0-9_]{3,30})")(lambda h, m, b: page_put(m[1], b))
route("PUT", r"/api/pages/([a-z0-9_]{3,30})/yaml")(lambda h, m, b: page_yaml(m[1], b))
route("DELETE", r"/api/pages/([a-z0-9_]{3,30})")(lambda h, m, b: page_delete(m[1]))
route("DELETE", r"/api/pages/([a-z0-9_]{3,30})/accounts/(instagram|facebook|youtube)")(lambda h, m, b: account_delete(m[1], m[2]))
route("POST", "/api/meta/pages")(lambda h, m, b: meta_pages(b))
route("POST", "/api/meta/connect")(lambda h, m, b: meta_connect(b))
route("GET", "/api/google/client")(lambda h, m, b: {"saved": bool(core.secrets().get("google")), "client_id": (core.secrets().get("google") or {}).get("client_id", "")})
route("PUT", "/api/google/client")(lambda h, m, b: google_client(b))
route("POST", "/api/google/start")(lambda h, m, b: google_start(b))
route("POST", "/api/google/finish")(lambda h, m, b: google_finish(b.get("address", "")))
route("GET", "/api/studio")(lambda h, m, b: studio_get())
route("PUT", "/api/studio")(lambda h, m, b: studio_put(b))
route("DELETE", "/api/studio/(elevenlabs|cloud)")(lambda h, m, b: studio_forget(m[1]))
route("POST", "/api/studio/deploy-key")(lambda h, m, b: deploy_key())
route("POST", "/api/studio/check")(lambda h, m, b: studio_check())
route("POST", "/api/agents/restart")(lambda h, m, b: (restart(), {"restarting": True})[1])
route("GET", "/api/styles")(lambda h, m, b: styles_get())
route("PUT", r"/api/styles/types/([a-z0-9_]{1,30})")(lambda h, m, b: _styles_do(lambda: __import__("reelagents.styles", fromlist=["x"]).set_type(m[1], b.get("style") or None)))
route("POST", "/api/styles/types")(lambda h, m, b: _styles_do(lambda: __import__("reelagents.styles", fromlist=["x"]).add_type(b.get("label", ""))))
route("DELETE", r"/api/styles/types/([a-z0-9_]{1,30})")(lambda h, m, b: _styles_do(lambda: __import__("reelagents.styles", fromlist=["x"]).remove_type(m[1])))
route("DELETE", r"/api/styles/(my_[a-z0-9_]{1,30})")(lambda h, m, b: _styles_do(lambda: __import__("reelagents.styles", fromlist=["x"]).delete_own(m[1])))
route("GET", "/api/videos")(lambda h, m, b: _own().web_list())
route("PUT", r"/api/videos/(\d+)")(lambda h, m, b: _own_do(lambda: _own().web_set(int(m[1]), b)))
route("POST", r"/api/videos/(\d+)/schedule")(lambda h, m, b: _own_do(lambda: _own().web_schedule(int(m[1]))))
route("POST", r"/api/videos/(\d+)/unschedule")(lambda h, m, b: _own_do(lambda: _own().web_unschedule(int(m[1]))))
route("DELETE", r"/api/videos/(\d+)")(lambda h, m, b: _own_do(lambda: _own().web_drop(int(m[1]))))
route("POST", r"/api/videos/(\d+)/version")(lambda h, m, b: _own_do(lambda: _own().web_version(int(m[1]), int((b or {}).get("n") or 0))))
route("GET", "/api/update")(lambda h, m, b: _updates().state())
route("POST", "/api/update/check")(lambda h, m, b: _updates().check(force=True))
route("POST", "/api/update/apply")(lambda h, m, b: _update_apply(b))
route("PUT", "/api/update/token")(lambda h, m, b: _update_token(b))
route("DELETE", "/api/update/token")(lambda h, m, b: _updates().forget_token())
route("GET", "/api/making")(lambda h, m, b: {"videos": _progress().made(), "voice_by": _voice_by()})
route("POST", r"/api/making/(\d+)/retry")(lambda h, m, b: _making(_pl().retry, int(m[1]), "This video has already moved on."))
route("POST", r"/api/making/(\d+)/drop")(lambda h, m, b: _making(_pl().drop, int(m[1]), "This video can't be dropped now."))
route("GET", "/api/logs")(lambda h, m, b: {"lines": [{"t": t, "text": x} for t, x in core.recent_logs()[-200:]]})


def styles_get():
    from . import styles
    lib, nums = styles.library(), {k: n for n, k in styles.numbered()}
    return {"styles": [{"id": k, "number": nums[k], "name": n, "guide": g, "own": styles.is_own(k), "picture": styles.picture_kind(k), "kinds": styles.kinds(k)} for k, (n, g) in lib.items()],
            "types": styles.types()}


def _styles_do(f):
    try: f()
    except ValueError as e: raise Problem(str(e)) from None
    return styles_get()


def _own():
    from . import own
    return own


def _own_do(f):
    try: f()
    except ValueError as e: raise Problem(str(e)) from None
    return _own().web_list()


@route("GET", r"/api/videos/(\d+)/still")
def _video_still(h, m, b):
    f = _own().still(int(m[1])) if (core.DATA / "videos" / m[1]).is_dir() else None
    if not f: raise Problem("No picture yet.")
    h.send(200, f.read_bytes(), "image/jpeg", {"Cache-Control": "no-cache"})


@route("GET", r"/api/videos/(\d+)/versions/(\d+)/still")
def _version_still(h, m, b):
    from . import versions
    f = versions.file(int(m[1]), int(m[2]), "still.jpg")
    if not f: raise Problem("No picture for that version.")
    h.send(200, f.read_bytes(), "image/jpeg", {"Cache-Control": "max-age=86400"})


@route("GET", r"/api/videos/(\d+)/versions/(\d+)/video")
def _version_file(h, m, b):
    from . import versions
    f = versions.file(int(m[1]), int(m[2]), "video.mp4")
    if not f: raise Problem("That version isn't here any more.")
    _send_video(h, f)


@route("GET", r"/api/videos/(\d+)/video")
def _video_file(h, m, b):
    """The video itself, for the player on the Schedule screen. Byte ranges, so phones can play and seek without loading all of it."""
    f = core.DATA / "videos" / m[1] / "video.mp4"
    if not f.is_file(): raise Problem("No video yet.")
    _send_video(h, f)


def _send_video(h, f):
    size = f.stat().st_size; start, end, code = 0, size - 1, 200
    r = re.fullmatch(r"bytes=(\d*)-(\d*)", (h.headers.get("Range") or "").strip())
    if r and (r[1] or r[2]):
        if r[1]: start, end = int(r[1]), min(int(r[2]) if r[2] else size - 1, size - 1)
        else: start = max(0, size - int(r[2]))
        if start > end or start >= size:
            h.send_response(416); h.send_header("Content-Range", f"bytes */{size}"); h.send_header("Content-Length", "0"); h.end_headers(); return
        code = 206
    h.send_response(code)
    head = {**SECURITY, "Content-Type": "video/mp4", "Content-Length": str(end - start + 1), "Accept-Ranges": "bytes", "Cache-Control": "no-cache"}
    if code == 206: head["Content-Range"] = f"bytes {start}-{end}/{size}"
    for k, v in head.items(): h.send_header(k, v)
    h.end_headers()
    if h.command == "HEAD": return
    with open(f, "rb") as src:
        src.seek(start); left = end - start + 1
        while left:
            chunk = src.read(min(left, 1 << 20))
            if not chunk: break
            h.wfile.write(chunk); left -= len(chunk)


UPLOAD_LIMIT = 2_000_000_000


def upload(h):
    """PUT /api/videos/upload: the raw video file, its name in X-Name. Streams to disk, then the video is checked in the background."""
    from urllib.parse import unquote
    own = _own(); n = int(h.headers.get("Content-Length") or 0)
    if not 0 < n <= UPLOAD_LIMIT: return h.json(413, {"error": "That file is empty or over 2 GB."})
    if shutil.disk_usage(core.DATA).free < 3 * n + 500_000_000: return h.json(507, {"error": "This machine doesn't have enough free space for that."})
    name = unquote(h.headers.get("X-Name", ""))[:200]
    try: dest = own.new_name(name)
    except ValueError as e: return h.json(415, {"error": str(e)})
    part = core.DATA / "uploads" / (dest.name + ".part"); part.parent.mkdir(parents=True, exist_ok=True); left = n
    try:
        with open(part, "wb") as o:
            while left:
                chunk = h.rfile.read(min(left, 1 << 20))
                if not chunk: raise ConnectionError("the upload stopped early")
                o.write(chunk); left -= len(chunk)
    except Exception:
        part.unlink(missing_ok=True); raise
    final = part.with_name(dest.name); part.replace(final)
    h.json(200, {"id": own.web_take(final, name), "videos": own.web_list()})


def _updates():
    from . import updates
    return updates


def _update_apply(b):
    try: return _updates().apply(str(b.get("version") or ""))
    except ValueError as e: raise Problem(str(e)) from None


def _update_token(b):
    try: return _updates().save_token(b.get("token"))
    except ValueError as e: raise Problem(str(e)) from None


@route("GET", r"/api/styles/([a-z0-9_]{1,40})/picture")
def _style_picture(h, m, b):
    from . import styles
    if m[1] not in styles.library(): raise Problem("No such style.")
    f = styles.preview(m[1])
    if not f: raise Problem("No picture.")
    h.send(200, Path(f).read_bytes(), "image/jpeg", {"Cache-Control": "no-cache"})


@route("GET", "/api/session", public=True)
def _session(h, m, b):
    return {"claimed": claimed(), "signed_in": h.signed_in(), "version": __version__}


@route("POST", "/api/auth/claim", public=True)
def _claim(h, m, b):
    code = setup_code()
    h.slow_down()
    if not code: raise Problem("A password is already set. Sign in instead.")
    if not hmac.compare_digest(str(b.get("code", "")).strip().lower(), code): h.failed(); raise Problem("That setup code is wrong. It is printed where the program started, and in the setup-code file.")
    set_password(str(b.get("password", ""))); h.cookie(new_session()); return {"ok": True}


@route("POST", "/api/auth/login", public=True)
def _login(h, m, b):
    h.slow_down()
    if not check_password(str(b.get("password", ""))): h.failed(); raise Problem("Wrong password.")
    h.cookie(new_session()); return {"ok": True}


@route("POST", "/api/auth/logout", public=True)
def _logout(h, m, b):
    end_session(h.token()); h.cookie(""); return {"ok": True}


@route("POST", "/api/auth/password")
def _password(h, m, b):
    if not check_password(str(b.get("current", ""))): raise Problem("The current password is wrong.")
    set_password(str(b.get("new", ""))); h.cookie(new_session()); return {"ok": True}


@route("GET", "/api/oauth/google", public=True)
def _google_back(h, m, b):
    try: r = google_finish(h.path); msg = f"YouTube channel <b>{r['youtube']}</b> is connected. You can close this tab."
    except Problem as e: msg = f"That didn't work: {e}"
    h.send(200, f"<!doctype html><meta name=viewport content='width=device-width'><title>Reel agents</title><body style='font:16px system-ui;max-width:32rem;margin:3rem auto;padding:0 1rem'><p>{msg}</p><p><a href='/#/accounts'>Back to setup</a></p>".encode(), "text/html")
    return None


SECURITY = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}


class Handler(BaseHTTPRequestHandler):
    server_version = "reel-agents"
    sys_version = ""
    timeout = 60

    def log_message(self, *a): pass

    def token(self):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE: return v
        return None

    def signed_in(self): return valid_session(self.token())

    def cookie(self, value):
        self._cookie = f"{COOKIE}={value}; HttpOnly; SameSite=Lax; Path=/; Max-Age={SESSION_DAYS * 86400 if value else 0}"

    def ip(self): return self.client_address[0]

    def slow_down(self):
        n = _state["fails"].get(self.ip(), 0)
        if n >= 5: time.sleep(min(30, 2 ** (n - 4)))

    def failed(self): _state["fails"][self.ip()] = _state["fails"].get(self.ip(), 0) + 1

    def send(self, code, body, kind, extra=None):
        self.send_response(code)
        for k, v in {**SECURITY, "Content-Type": kind + ("; charset=utf-8" if kind.startswith(("text/", "application/json", "application/javascript")) else ""),
                     "Content-Length": str(len(body)), **(extra or {})}.items(): self.send_header(k, v)
        if getattr(self, "_cookie", None): self.send_header("Set-Cookie", self._cookie)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)

    def json(self, code, data): self.send(code, json.dumps(data, ensure_ascii=False).encode(), "application/json", {"Cache-Control": "no-store"})

    def api(self):
        path = urlparse(self.path).path
        if path == "/api/videos/upload" and self.command == "PUT":  # the one route that takes a raw file instead of JSON
            o = self.headers.get("Origin")
            if self.headers.get("X-Reel") != "1" or (o and urlparse(o).netloc != self.headers.get("Host")): return self.json(403, {"error": "Refused."})
            if not self.signed_in(): return self.json(401, {"error": "Please sign in."})
            try: upload(self)
            except (BrokenPipeError, ConnectionResetError, ConnectionError): pass
            except Exception as e: core.log("upload", repr(e)); self.json(500, {"error": "Something went wrong on this machine. The log has the details."})
            return
        if self.command != "GET":
            # Cross-site forms can't set this header or send JSON without a CORS preflight, which this server never allows.
            if self.headers.get("X-Reel") != "1" or not (self.headers.get("Content-Type") or "").startswith("application/json"): return self.json(403, {"error": "Refused."})
            o = self.headers.get("Origin")
            if o and urlparse(o).netloc != self.headers.get("Host"): return self.json(403, {"error": "Refused."})
        for method, pat, f, public in ROUTES:
            m = pat.match(path)
            if not m or method != self.command: continue
            if not public and not self.signed_in(): return self.json(401, {"error": "Please sign in."})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n > 1_000_000: return self.json(413, {"error": "Too big."})
                body = json.loads(self.rfile.read(n) or b"{}") if n else {}
                if not isinstance(body, dict): raise Problem("Bad request.")
                out = f(self, m, body)
                if out is not None: self.json(200, out)
            except Problem as e: self.json(400, {"error": str(e)})
            except (BrokenPipeError, ConnectionResetError): pass  # the browser went away
            except Exception as e:
                core.log("setup page", path, repr(e)); self.json(500, {"error": "Something went wrong on this machine. The log has the details."})
            return
        self.json(404, {"error": "Not found."})

    def static(self):
        rel = urlparse(self.path).path.lstrip("/") or "index.html"
        root = UI.resolve(); f = (root / rel).resolve()
        if not f.is_relative_to(root) or not f.is_file(): f = root / "index.html"
        if not f.exists():
            return self.send(503, b"The setup page isn't built. In a checkout run: npm ci --prefix web && npm run build --prefix web", "text/plain")
        kind = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        cache = "public, max-age=31536000, immutable" if "/assets/" in f.as_posix() else "no-cache"
        self.send(200, f.read_bytes(), kind, {"Cache-Control": cache})

    def handle_one(self):
        try: (self.api if urlparse(self.path).path.startswith("/api/") else self.static)()
        except (BrokenPipeError, ConnectionResetError): pass

    do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = handle_one


def start_server(host=None):
    host = host or os.environ.get("REEL_HOST") or "0.0.0.0"
    s = ThreadingHTTPServer((host, port()), Handler); s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True, name="setup-page").start(); return s


def serve():
    """The service's main command: the setup page, plus the agents once Telegram is paired."""
    import fcntl
    core.DATA.mkdir(parents=True, exist_ok=True); os.chmod(core.DATA, 0o700); core.channel_dir()
    if not (core.DATA / "config.yaml").exists(): shutil.copy(core.ROOT / "config.example.yaml", core.DATA / "config.yaml")
    lock = open(core.DATA / "run.lock", "w")
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: sys.exit("Reel agents is already running. Open the setup page: " + setup_url())
    try: start_server()
    except OSError as e: sys.exit(f"The setup page can't use port {port()}: {e}. Set another with REEL_PORT=8091.")
    core.log(f"Reel agents {__version__}. Data folder: {core.DATA}")
    core.log("Setup page: " + setup_url() + ("" if claimed() else "  (first visit: this address holds your one-time setup code)"))
    from . import updates
    updates.watch()
    if agents_ready(): start_agents()
    else: core.log("Waiting for setup: pair Telegram on the setup page to start the agents.")
    threading.Event().wait()
