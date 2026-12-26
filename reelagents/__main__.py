"""reel-agents <command>

  serve            the setup page, and the agents once Telegram is paired (what the service runs)
  setup-url        print the setup page's address (with the one-time code on first use)
  service install  start on boot (systemd on Linux, launchd on macOS); also: uninstall, status
  doctor           say what still needs fixing
  test-cloud       send one tiny real job to Claude in the cloud
  version

Older terminal commands still work: setup, connect <page> meta|youtube, run (same as serve)."""
import getpass, json, secrets as rnd, shutil, subprocess, sys, threading, time
from urllib.parse import parse_qs, urlencode, urlparse
import requests
from . import cloud, core, publish, telegram as tg


def setup():
    core.channel_dir(); s = core.secrets()
    if not (core.DATA / "config.yaml").exists(): shutil.copy(core.ROOT / "config.example.yaml", core.DATA / "config.yaml")
    keep = lambda k, label: core.save_secrets(**{k: v}) if (v := getpass.getpass(f"{label}{' (Enter keeps the saved one)' if k in s else ''}: ").strip()) else None
    keep("telegram", "Telegram bot token from @BotFather")
    if "owner" not in s:
        code = str(rnd.randbelow(900000) + 100000); print(f"\nIn Telegram, open your bot and send it this code: {code}"); off, end = 0, time.time() + 600
        while time.time() < end and "owner" not in core.secrets():
            for u in tg.api("getUpdates", offset=off, timeout=40, poll=25):
                off = u["update_id"] + 1; m = u.get("message", {})
                if m.get("text", "").strip() == code and m["chat"]["type"] == "private": core.save_secrets(owner=m["from"]["id"]); core.set_kv("offset", off); tg.say("👋 Connected. I'll only listen to you."); print("Connected.")
        if "owner" not in core.secrets(): sys.exit("No code arrived in 10 minutes. Run setup again.")
    print("\nThe next two are only for making videos. Press Enter to skip them if you just want to schedule your own.")
    keep("elevenlabs", "ElevenLabs API key")
    url = input("Claude scheduled task Fire URL (Enter to keep or skip): ").strip()
    if url: core.save_secrets(cloud={"url": url, "token": getpass.getpass("Its token: ").strip()})
    print("\nSaved. Next: python -m reelagents doctor")


def connect(cid, what):
    if cid not in core.channels(): sys.exit(f"No page called {cid}. Pages: {', '.join(core.channels())}")
    if what == "meta":
        app, sec, tok = input("Meta app ID: ").strip(), getpass.getpass("Meta app secret: ").strip(), getpass.getpass("User token from Graph API Explorer: ").strip()
        g = publish._graph()
        long = publish._ok(requests.get(f"{g}/oauth/access_token", params={"grant_type": "fb_exchange_token", "client_id": app, "client_secret": sec, "fb_exchange_token": tok}, timeout=60))["access_token"]
        pages = publish._ok(requests.get(f"{g}/me/accounts", params={"fields": "id,name,access_token,instagram_business_account{id,username}", "limit": 100, "access_token": long}, timeout=60))["data"]
        if not pages: sys.exit("This token can see no Facebook Pages. Tick your Page when you create the token.")
        for i, p in enumerate(pages, 1): print(f"{i}. {p['name']}  (Instagram: {p.get('instagram_business_account', {}).get('username', 'none linked')})")
        p = pages[int(input("Number of the Page for this channel: ")) - 1]
        core.save_account(cid, "facebook", {"id": p["id"], "name": p["name"], "token": p["access_token"]})
        ig = p.get("instagram_business_account")
        if ig: core.save_account(cid, "instagram", {"id": ig["id"], "name": ig["username"], "token": p["access_token"]})
        print("Connected Facebook" + (" and Instagram @" + ig["username"] if ig else ". No professional Instagram account is linked to this Page yet."))
    elif what == "youtube":
        if "google" not in core.secrets(): core.save_secrets(google={"client_id": input("Google OAuth client ID (Desktop app): ").strip(), "client_secret": getpass.getpass("Client secret: ").strip()})
        a, state, back = core.secrets()["google"], rnd.token_urlsafe(16), "http://localhost:8765"
        print("\nOpen this on your phone or PC, choose the right YouTube channel and allow access:\n\nhttps://accounts.google.com/o/oauth2/v2/auth?" + urlencode({"client_id": a["client_id"], "redirect_uri": back, "response_type": "code", "access_type": "offline", "prompt": "consent", "state": state,
              "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"}))
        u = parse_qs(urlparse(input("\nThe browser then shows a page that can't load. Paste its whole address here: ").strip()).query)
        if u.get("state") != [state]: sys.exit("That address is from another attempt. Run this again.")
        t = publish._ok(requests.post("https://oauth2.googleapis.com/token", data={**a, "code": u["code"][0], "redirect_uri": back, "grant_type": "authorization_code"}, timeout=60))
        me = publish._ok(requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"}, headers={"Authorization": "Bearer " + t["access_token"]}, timeout=60)).get("items")
        if not me: sys.exit("That Google account has no YouTube channel.")
        core.save_account(cid, "youtube", {"refresh_token": t["refresh_token"], "name": me[0]["snippet"]["title"]}); print("Connected YouTube:", me[0]["snippet"]["title"])
    else: sys.exit("Use meta or youtube")


def doctor():
    def test(name, f):
        try: r = f(); print(f"OK   {name}" + (f": {r}" if isinstance(r, str) and r else "")); return True
        except Exception as e: print(f"FIX  {name}: {str(e)[:250]}"); return False
    def claude():
        from . import brain
        return "answers" if brain.ask("Return ok=true", brain.obj(ok=brain.B))["ok"] else ""
    def eleven():
        r = requests.get("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": core.secrets()["elevenlabs"]}, timeout=60); r.raise_for_status(); return f"{len(r.json()['voices'])} voices"
    def has(x):
        if not shutil.which(x): raise RuntimeError("not installed")
    def private_repo():
        cloud.repo(); cloud.git("push", "-q", "--dry-run", "origin", "HEAD:refs/heads/job/doctor")
    def screen():
        from . import desktop
        f = desktop.shot(); f.unlink(); return f"display {core.config()['assistant']['display']}"
    ok = [test("ffmpeg", lambda: has("ffmpeg")), test("Claude on the Pi", claude), test("Telegram", lambda: "@" + tg.api("getMe")["username"]), test("Pi desktop", screen)]
    if not core.studio(): print("SKIP making videos: ElevenLabs or Claude cloud is not set up. Scheduling your own videos works without them")
    else: ok += [test("ElevenLabs", eleven), test("GitHub repo can be pushed to", private_repo), test("Claude cloud link", lambda: urlparse(core.secrets()["cloud"]["url"]).path and "saved (try test-cloud)")]
    for c in core.channels().values():
        ok.append(test(f"page {c['id']}", lambda: (_ for _ in ()).throw(RuntimeError("; ".join(b))) if (b := core.check_channel(c)) else ""))
        for k, p in c["cast"].items():
            if core.studio() and not p.get("voice"): print(f"TODO page {c['id']}: choose a voice for {k} (/voices, then /voice {c['id']} {k} VOICE_ID)")
        for p, m in c["platforms"].items():
            if m == "api" and not core.accounts(c["id"]).get(p): print(f"TODO page {c['id']}: {p} is not connected, so I'll send you those videos to post yourself")
    sys.exit(0 if all(ok) else 1)


def test_cloud():
    """Sends a tiny silent job through the real cloud path."""
    d = core.DATA / "test"; d.mkdir(parents=True, exist_ok=True); from .voice import ff
    c = next(iter(core.channels().values())); who = next(iter(c["cast"])); v = {"channel": "test", "id": int(time.time()), "rev": 1, "notes": "This is a connection test: keep it simple and quick."}
    for f, codec in (("voice.mp3", "libmp3lame"), ("audio.m4a", "aac")): ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", 5, "-c:a", codec, d / f)
    sc = [{"speaker": who, "narration": "ನಮಸ್ಕಾರ!", "visual": "The host waves hello in a village", "start": 0, "end": 5, "words": [{"w": "ನಮಸ್ಕಾರ!", "t0": .5, "t1": 1.6}]}]
    print("Sent. Watch it at", cloud.submit(v, c, {"title": "Connection test"}, sc, 5.0, d)); end = time.time() + 3600
    while time.time() < end:
        time.sleep(30); r = cloud.collect(v, d)
        if r:
            cloud.cleanup(v); return print(("It works! " + str(d / "video.mp4")) if r.get("ok") and not cloud.check_video(d / "video.mp4", 5, core.config()["video"]) else f"Claude reported: {r}")
        print(".", end="", flush=True)
    print("\nNothing came back in an hour. Open the link above to see why.")


def loop(f, every):
    def run():
        while True:
            try: f()
            except Exception as e: core.log(f.__name__, repr(e))
            time.sleep(every)
    threading.Thread(target=run, daemon=True, name=f.__name__).start()


def run():
    from . import admin
    admin.serve()


def main(a=None):
    a = (sys.argv[1:] if a is None else a) or ["help"]
    from . import __version__, admin, service
    cmds = {"setup": setup, "doctor": doctor, "test-cloud": test_cloud, "run": run, "serve": run, "setup-url": lambda: print(admin.setup_url()),
            "version": lambda: print(__version__), "--version": lambda: print(__version__)}
    if a[0] == "connect" and len(a) == 3: connect(a[1], a[2])
    elif a[0] == "service" and len(a) == 2 and a[1] in ("install", "uninstall", "status"): getattr(service, a[1])()
    elif a[0] == "desktop-mcp":
        from . import desktop
        desktop.main()
    elif a[0] in cmds: cmds[a[0]]()
    else: print(__doc__)


if __name__ == "__main__": main()
