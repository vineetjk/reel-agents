"""New releases: a check every 6 hours, a banner on the setup page and a Telegram message, and an in-place update for the installed app.
The update downloads the release for this machine, checks it against the release's SHA256SUMS, swaps the app folder and restarts.
Settings and videos live in the data folder, so an update never touches them."""
import hashlib, os, re, shutil, sys, tarfile, threading, time
from pathlib import Path
import requests
from . import __version__, core

REPO = "vineetjk/reel-agents"
API = f"https://api.github.com/repos/{REPO}"
EVERY = 6 * 3600
_busy = threading.Lock()
_progress = {"step": None, "error": None}


def parse(v):
    """'v0.4.1' -> (0, 4, 1); pre-releases such as 0.4.0-rc1 count as older than 0.4.0."""
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)(.*)", str(v or "").strip())
    if not m: return (0, 0, 0, 0)
    return (int(m[1]), int(m[2]), int(m[3]), 0 if m[4] else 1)


def newer(latest, current=__version__): return parse(latest) > parse(current)


def asset_name():
    s = core.system(); arch = {"aarch64": "arm64", "arm64": "arm64", "x86_64": "x64", "amd64": "x64"}.get(s["arch"], s["arch"])
    return f"reel-agents-{'macos' if s['os'] == 'macos' else 'linux'}-{arch}.tar.gz"


def _headers(binary=False):
    h = {"Accept": "application/octet-stream" if binary else "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "reel-agents"}
    tok = core.secrets().get("github_token")
    if tok: h["Authorization"] = f"Bearer {tok}"
    return h


def save_token(t):
    t = str(t or "").strip()
    if not re.fullmatch(r"(github_pat_|ghp_|gho_)[A-Za-z0-9_]{20,250}", t): raise ValueError("That doesn't look like a GitHub token. A fine-grained token starts with github_pat_.")
    core.save_secrets(github_token=t); core.set_kv("update", None); return check(force=True)


def forget_token(): core.save_secrets(github_token=None); core.set_kv("update", None); return state()


def check(force=False):
    """Asks GitHub for the latest release. Cached for 6 hours unless forced. Sends one Telegram message per new version."""
    last = core.kv("update") or {}
    if not force and last.get("checked", 0) > time.time() - EVERY + 60: return state()
    info = {"checked": time.time(), "latest": last.get("latest"), "notes": last.get("notes"), "url": last.get("url"), "published": last.get("published"), "error": None}
    try:
        r = requests.get(f"{API}/releases/latest", headers=_headers(), timeout=30)
        if r.status_code in (401, 403) and core.secrets().get("github_token"): info["error"] = "GitHub refused the saved token. Make a new one with read access to this repo's contents."
        elif r.status_code == 404: info["error"] = "GitHub needs a token to show releases while the repo is private." if not core.secrets().get("github_token") else "No release found yet."
        elif not r.ok: info["error"] = f"GitHub answered {r.status_code}. I'll try again later."
        else:
            j = r.json(); info.update(latest=j.get("tag_name"), notes=(j.get("body") or "")[:3000], url=j.get("html_url"), published=j.get("published_at"),
                                      assets={a["name"]: a["id"] for a in j.get("assets", [])})
    except requests.RequestException as e: info["error"] = f"Couldn't reach GitHub ({type(e).__name__}). I'll try again later."
    core.set_kv("update", info)
    if info["latest"] and newer(info["latest"]) and core.kv("update_told") != info["latest"]: _tell(info)
    return state()


def _tell(info):
    if not {"telegram", "owner"} <= set(core.secrets()): return
    from . import telegram as tg
    can = core.FROZEN
    try:
        tg.say(f"⬆️ Reel agents <b>{tg.esc(info['latest'])}</b> is out. You have v{__version__}.\n"
               + ("Tap below to update. Your settings and videos stay as they are, and I'm back in about a minute." if can else "This copy runs from a git checkout: update it with <code>git pull</code>, then restart."),
               buttons=tg.keys([("⬆️ Update now", f"upd:go:{info['latest']}"), ("Later", "upd:later:0")]) if can else None)
        core.set_kv("update_told", info["latest"])
    except Exception as e: core.log("updates", f"couldn't send the message: {e!r}")


def state():
    u = core.kv("update") or {}
    return {"current": __version__, "latest": u.get("latest"), "newer": bool(u.get("latest") and newer(u["latest"])), "notes": u.get("notes"), "url": u.get("url"),
            "published": u.get("published"), "checked": u.get("checked"), "error": u.get("error"), "can_update": core.FROZEN, "token_saved": bool(core.secrets().get("github_token")),
            "busy": _busy.locked(), "step": _progress["step"], "failed": _progress["error"]}


def _step(t): _progress["step"] = t; core.log("update", t)


def _download(asset_id, dest):
    with requests.get(f"{API}/releases/assets/{asset_id}", headers=_headers(binary=True), stream=True, timeout=600) as r:
        if not r.ok: raise RuntimeError(f"GitHub answered {r.status_code} for the download.")
        with open(dest, "wb") as f:
            for b in r.iter_content(1 << 20): f.write(b)


def _install(version):
    """Runs in its own thread. Leaves the running app as it was if anything fails."""
    app = Path(sys.executable).resolve().parent; home = app.parent
    check(force=True); info = core.kv("update") or {}
    if info.get("latest") != version or not newer(version): raise RuntimeError("That version is no longer the newest release.")
    assets = info.get("assets") or {}; name = asset_name()
    if name not in assets: raise RuntimeError(f"The release has no {name} for this machine.")
    if "SHA256SUMS" not in assets: raise RuntimeError("The release has no SHA256SUMS to check the download against.")
    work = home / "update.tmp"; shutil.rmtree(work, ignore_errors=True); work.mkdir()
    try:
        _step(f"Downloading {version}"); _download(assets[name], work / name); _download(assets["SHA256SUMS"], work / "SHA256SUMS")
        want = next((ln.split()[0] for ln in (work / "SHA256SUMS").read_text().splitlines() if ln.strip().endswith(name)), None)
        got = hashlib.sha256((work / name).read_bytes()).hexdigest()
        if not want or want != got: raise RuntimeError("The download doesn't match the release's checksum, so I didn't install it.")
        _step("Unpacking"); new = work / "app"
        with tarfile.open(work / name) as t:
            for m in t.getmembers():
                if Path(m.name).is_absolute() or ".." in Path(m.name).parts: raise RuntimeError("The download holds an unsafe path.")
            try: t.extractall(work / "x", filter="data")  # also refuses links that point outside the folder (macOS builds hold symlinks inside it)
            except TypeError: t.extractall(work / "x")
        top = next((work / "x").iterdir()); shutil.move(str(top), new)
        if not (new / "reel-agents").exists(): raise RuntimeError("The download doesn't hold reel-agents.")
        if sys.platform == "darwin": os.system(f'xattr -dr com.apple.quarantine "{new}" 2>/dev/null')
        import subprocess
        out = subprocess.run([str(new / "reel-agents"), "version"], capture_output=True, text=True, timeout=120)
        if out.returncode or parse(out.stdout.strip()) != parse(version): raise RuntimeError(f"The new version didn't start on this machine: {(out.stderr or out.stdout)[-200:]}")
        _step("Switching over"); old = home / "app.old"; shutil.rmtree(old, ignore_errors=True)
        app.rename(old)
        try: new.rename(app)
        except OSError: old.rename(app); raise
        core.set_kv("updated_to", version)
    finally: shutil.rmtree(work, ignore_errors=True)
    _step("Restarting")
    from . import admin
    admin.restart(1.5)


def apply(version):
    """Starts the update in the background; the setup page and Telegram follow it through state()."""
    if not core.FROZEN: raise ValueError("This copy runs from a git checkout. Update it with git pull, then restart.")
    if not _busy.acquire(blocking=False): return state()
    _progress.update(step="Starting", error=None)

    def run():
        try: _install(version)
        except Exception as e:
            _progress.update(step=None, error=str(e)[:300]); core.log("update", f"failed: {e!r}")
            try:
                from . import telegram as tg
                tg.say(f"⚠️ The update didn't work: {tg.esc(str(e)[:300])}\nNothing changed; you're still on v{__version__}.")
            except Exception: pass
        finally: _busy.release()
    threading.Thread(target=run, daemon=True, name="update").start()
    return state()


def from_button(act, version):
    if act == "later": return "OK. It's on the setup page whenever you want it."
    if act != "go": return ""
    try: apply(version)
    except ValueError as e: return str(e)[:190]
    from . import telegram as tg
    tg.say(f"⬆️ Updating to {tg.esc(version)}. I'll message you when I'm back."); return "Updating"


def after_start():
    """Called once the program starts: says hello after an update and clears the old app folder."""
    done = core.kv("updated_to")
    if core.FROZEN: shutil.rmtree(Path(sys.executable).resolve().parent.parent / "app.old", ignore_errors=True)
    if done and parse(done) == parse(__version__):
        core.set_kv("updated_to", None)
        try:
            from . import telegram as tg
            if {"telegram", "owner"} <= set(core.secrets()): tg.say(f"✅ Updated to v{__version__}. Everything else is as it was.")
        except Exception as e: core.log("updates", repr(e))


def watch():
    """The background check, every 6 hours, from the moment the program starts."""
    def run():
        time.sleep(20); after_start()
        while True:
            try: check()
            except Exception as e: core.log("updates", repr(e))
            time.sleep(EVERY)
    threading.Thread(target=run, daemon=True, name="updates").start()
