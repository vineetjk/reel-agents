"""Own styles learned from references, a style per content type, style pictures, and update alerts with an in-place update."""
import hashlib, io, json, sys, tarfile
from PIL import Image
from reelagents import admin, bot, brain, cloud, core, pipeline as pl, samples, styles, stylelab, telegram as tg, updates
from tests.test_flow import SCRIPT, env  # noqa: F401

REAL_API = tg.api  # before the env fixture swaps in its fake


def picture(path, color=(200, 120, 40)):
    Image.new("RGB", (400, 600), color).save(path, "PNG"); return path


def test_every_builtin_style_has_a_sample(env):
    for k in styles.STYLES:
        f = samples.sample(k); im = Image.open(f); assert im.size == (samples.W, samples.H), k
    pages = styles.grid_pages(); assert len(pages) == 5 and all(p.exists() for p in pages)


def test_looks_from_our_reels(env):
    lib = styles.library(); assert not set(styles.HOUSE) & set(styles.STYLES) and list(lib)[:33] == list(styles.STYLES)
    for k, (n, g) in styles.HOUSE.items():
        assert 3 <= len(styles.refs(k)) <= 4 and all(Image.open(p).size[1] > 1000 for p in styles.refs(k)), k
        assert styles.find(f"2 in {n.lower()}") == k and styles.guide(k) == g and not styles.is_own(k) and styles.picture_kind(k) == "reference"
    styles.set_type("devotional", "painted"); assert styles.for_kind("devotional") == "painted" and "painted: Painted Legend" in styles.menu()


def test_own_style_and_content_types(env, tmp_path):
    sid = styles.save_own("Devotional", "warm golden glow, soft painted gods", [picture(tmp_path / "a.png"), picture(tmp_path / "b.png", (20, 20, 80))], ["devotional"])
    assert sid == "my_devotional" and len(styles.refs(sid)) == 2 and styles.name(sid) == "Devotional"
    assert styles.find("devotional") == sid and styles.find("43") == sid and styles.find("2 in pixel art") == "pixel"
    assert styles.for_kind("devotional") == sid and "the owner's choice for devotional" in styles.menu() and "the owner's own style" in styles.menu()
    assert styles.preview(sid) == styles.refs(sid)[0] and styles.picture_kind(sid) == "reference" and styles.picture_kind("pixel") == "sample"
    # the same name again replaces it rather than adding a second
    again = styles.save_own("Devotional", "new guide", [picture(tmp_path / "c.png")], replace=sid); assert again == sid and styles.guide(sid) == "new guide" and len(styles.refs(sid)) == 1
    kid = styles.add_type("Song tributes"); styles.set_type(kid, "glow"); assert styles.for_kind("song_tributes") == "glow"
    styles.delete_own(sid); assert styles.for_kind("devotional") is None and sid not in styles.library() and styles.for_kind("song_tributes") == "glow"


def test_idea_uses_the_style_for_its_kind(env, tmp_path):
    c = core.channels()["kartoon_kannadiga"]; sid = styles.save_own("Devotional", "g", [picture(tmp_path / "a.png")], ["devotional"])
    base = {"title": "t", "hook": "h", "story": "s", "why_now": "w", "format": "f", "sources": []}
    assert pl.idea_style(c, {**base, "kind": "devotional", "style": "pixel", "style_from": "story"}) == sid  # the owner's choice for the kind wins over Claude's
    assert pl.idea_style(c, {**base, "kind": "devotional", "style": "clay", "style_from": "owner"}) == "clay"  # but a look the owner named wins over that
    assert pl.idea_style(c, {**base, "kind": "food", "style": "pixel", "style_from": "story"}) == "pixel"
    assert pl.style_reason(c, {**base, "kind": "devotional", "style": "pixel", "style_from": "story"}) == "your style for devotional and gods videos"
    s = brain.idea_schema()["properties"]; assert sid in s["style"]["enum"] and "devotional" in s["kind"]["enum"]
    assert f"devotional (Devotional and gods): {sid}" in brain.STYLE_RULE()


def test_learn_a_style_over_telegram(env, monkeypatch, tmp_path):
    _, sent = env; monkeypatch.setattr(bot, "background", lambda f, *a, cid=None: f(*a))
    monkeypatch.setattr(bot.media, "submit", lambda f, *a, **k: f(*a, **k))
    def download(fid, dest): picture(dest)
    monkeypatch.setattr(tg, "download", download)
    seen = []
    def study(folder, links, name, notes=""):
        seen.append((sorted(p.name for p in folder.glob("*.jpg")), links, name, notes))
        return {"ok": True, "problem": "", "name": "x", "guide": "soft golden light, painted look, warm reds", "kinds": ["devotional", "nonsense"], "summary": "Warm and glowing."}
    monkeypatch.setattr(brain, "study_style", study)
    monkeypatch.setattr(stylelab.requests, "get", lambda *a, **k: (_ for _ in ()).throw(stylelab.requests.ConnectionError()))
    # a photo with the caption starts it, a link and words add to it
    bot.on_message({"photo": [{"file_id": "p1", "file_size": 1000}], "caption": "new style Devotional", "chat": {}})
    assert stylelab.active() and stylelab.state()["name"] == "Devotional" and len(stylelab._pics()) == 1
    bot.on_message({"text": "https://www.instagram.com/reel/abc golden light and soft glow", "chat": {}})
    bot.on_message({"text": "/done", "chat": {}})
    assert seen[0][0] == ["ref-01.jpg"] and seen[0][1] == ["https://www.instagram.com/reel/abc"] and seen[0][2] == "Devotional" and "golden" in seen[0][3]
    last = sent[-1][1]; assert "Devotional" in last["text"] and "devotional" in last["text"].lower() and last["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "nstyle:save:0"
    assert bot.on_button("nstyle:save:0") == "Saved" and bot.on_button("nstyle:save:0") == "Already handled"
    sid = styles.find("Devotional"); assert styles.is_own(sid) and styles.for_kind("devotional") == sid and not stylelab.active()
    # a plain photo afterwards is not a reference any more
    calls = []; monkeypatch.setattr(stylelab, "add_file", lambda *a: calls.append(a)); monkeypatch.setattr(bot.assistant, "workspace", lambda: tmp_path)
    bot.on_message({"photo": [{"file_id": "p2", "file_size": 1000}], "chat": {}}); assert not calls


def test_styles_command_sends_pictures(env, monkeypatch):
    _, sent = env; monkeypatch.setattr(bot, "background", lambda f, *a, cid=None: f(*a))
    bot.on_message({"text": "/styles", "chat": {}}); groups = [k for m, k in sent if m == "sendMediaGroup"]
    assert len(groups) == 1 and len(groups[0]["media"]) == 5 and groups[0]["media"][0]["caption"]
    bot.on_message({"text": "/styles 29", "chat": {}}); assert sent[-2][0] == "sendPhoto" and "Pixel Art" in sent[-1][1]["text"] and "sample sketch" in sent[-1][1]["text"]
    bot.on_message({"text": "/types devotional 29", "chat": {}}); assert styles.for_kind("devotional") == "pixel"
    bot.on_message({"text": "/types", "chat": {}}); assert "29. Pixel Art" in sent[-1][1]["text"]
    bot.on_message({"text": "/types devotional none", "chat": {}}); assert styles.for_kind("devotional") is None


def test_job_takes_the_references(env, monkeypatch, tmp_path):
    r = tmp_path / "r"; r.mkdir(); monkeypatch.setattr(cloud, "repo", lambda: r); monkeypatch.setattr(cloud, "git", lambda *a, **k: "x"); monkeypatch.setattr(cloud, "fire", lambda j: "u")
    d = core.vdir(1)
    for f in ("voice.mp3", "audio.m4a"): (d / f).write_bytes(b"x")
    sid = styles.save_own("Devotional", "warm glow", [picture(tmp_path / "a.png"), picture(tmp_path / "b.png")])
    c = core.channels()["kartoon_kannadiga"]; cloud.submit({"channel": c["id"], "id": 1, "rev": 1, "notes": "", "style": sid}, c, SCRIPT, [], 5, d)
    w = next(r.glob("work/*")); j = json.loads((w / "job.json").read_text())
    assert j["style_guide"] == "warm glow" and j["style_refs"] == ["style/ref-1.jpg", "style/ref-2.jpg"] and (w / "style/ref-2.jpg").exists()
    cloud.submit({"channel": c["id"], "id": 2, "rev": 1, "notes": "", "style": "painted"}, c, SCRIPT, [], 5, d)  # a look from our reels brings its pictures too
    w = next(r.glob("work/*-2-*")); j = json.loads((w / "job.json").read_text())
    assert j["style"] == "painted" and "watercolour" in j["style_guide"] and len(j["style_refs"]) == 4 and all((w / p).exists() for p in j["style_refs"])


def test_setup_page_styles_api(env, tmp_path):
    out = admin.styles_get(); assert len(out["styles"]) == 42 and out["styles"][28]["name"] == "Pixel Art" and out["types"][0]["id"] == "devotional"
    out = admin._styles_do(lambda: styles.set_type("devotional", "glow")); assert out["types"][0]["style"] == "glow"


class Resp:
    def __init__(self, status=200, data=None, body=b""): self.status_code, self._d, self.body, self.ok, self.headers = status, data, body, status < 400, {}
    def json(self): return self._d
    def iter_content(self, n): yield self.body
    def __enter__(self): return self
    def __exit__(self, *a): pass


def test_update_check_and_alert(env, monkeypatch):
    _, sent = env
    assert updates.newer("v0.4.0", "0.3.0") and not updates.newer("v0.3.0", "0.3.0") and not updates.newer("v0.4.0-rc1", "0.4.0") and updates.newer("v0.10.0", "0.9.9")
    release = {"tag_name": "v9.0.0", "body": "New styles", "html_url": "https://github.com/x", "published_at": "2026-12-27T00:00:00Z", "assets": []}
    got = []; monkeypatch.setattr(updates.requests, "get", lambda url, **k: got.append(k["headers"]) or Resp(200, release))
    s = updates.check(force=True); assert s["newer"] and s["latest"] == "v9.0.0" and not s["can_update"]
    told = [k for m, k in sent if m == "sendMessage" and "v9.0.0" in k["text"]]; assert len(told) == 1 and "git pull" in told[0]["text"]
    updates.check(force=True); assert len([k for m, k in sent if m == "sendMessage" and "v9.0.0" in k["text"]]) == 1  # told once per version
    assert "Authorization" not in got[0]
    core.save_secrets(github_token="github_pat_" + "a" * 40); updates.check(force=True); assert got[-1]["Authorization"].startswith("Bearer github_pat_")
    monkeypatch.setattr(updates.requests, "get", lambda url, **k: Resp(404)); core.save_secrets(github_token=None)
    s = updates.check(force=True); assert "token" in s["error"] and s["latest"] == "v9.0.0"  # the last known release is kept
    assert admin.overview()["update"]["newer"]


def test_update_in_place(env, monkeypatch, tmp_path):
    home = tmp_path / "home"; app = home / "app"; app.mkdir(parents=True); (app / "reel-agents").write_text("old"); (app / "keep").write_text("old")
    monkeypatch.setattr(core, "FROZEN", True); monkeypatch.setattr(sys, "executable", str(app / "reel-agents"))
    name = updates.asset_name(); buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        exe = b"#!/bin/sh\necho 9.0.0\n"; info = tarfile.TarInfo("reel-agents/reel-agents"); info.size = len(exe); info.mode = 0o755; t.addfile(info, io.BytesIO(exe))
    tar = buf.getvalue(); sums = f"{hashlib.sha256(tar).hexdigest()}  {name}\n".encode()
    release = {"tag_name": "v9.0.0", "body": "", "html_url": "u", "published_at": "", "assets": [{"name": name, "id": 1}, {"name": "SHA256SUMS", "id": 2}]}
    monkeypatch.setattr(updates.requests, "get", lambda url, **k: Resp(200, release) if url.endswith("/latest") else Resp(200, body=tar if url.endswith("/1") else sums))
    restarted = []; monkeypatch.setattr(admin, "restart", lambda d=0.8: restarted.append(d))
    updates._install("v9.0.0")
    assert (app / "reel-agents").read_text().startswith("#!/bin/sh") and not (app / "keep").exists() and restarted and core.kv("updated_to") == "v9.0.0"
    # a download that doesn't match its checksum is never installed
    (app / "reel-agents").write_text("current"); bad = f"{'0' * 64}  {name}\n".encode()
    monkeypatch.setattr(updates.requests, "get", lambda url, **k: Resp(200, release) if url.endswith("/latest") else Resp(200, body=tar if url.endswith("/1") else bad))
    try: updates._install("v9.0.0"); raise AssertionError("should have refused")
    except RuntimeError as e: assert "checksum" in str(e)
    assert (app / "reel-agents").read_text() == "current" and not (home / "update.tmp").exists()
    _, sent = env
    monkeypatch.setattr(updates, "__version__", "9.0.0"); core.set_kv("updated_to", "v9.0.0"); updates.after_start()
    assert "Updated to v9.0.0" in sent[-1][1]["text"] and core.kv("updated_to") is None and not (home / "app.old").exists()


def clip(path, seconds=4):
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=360x640:rate=30:d={seconds}", "-f", "lavfi", "-i", f"sine=d={seconds}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


def test_schedule_own_videos_from_the_setup_page(env, monkeypatch, tmp_path):
    import os, time as t, requests
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from reelagents import own
    _, sent = env
    monkeypatch.setattr(core, "now", lambda: datetime(2026, 12, 26, 12, 0, tzinfo=ZoneInfo("Asia/Kolkata")))
    monkeypatch.setenv("REEL_PORT", "8197"); server = admin.start_server("127.0.0.1"); token = admin.new_session()
    try:
        data = clip(tmp_path / "Dasara facts.mp4").read_bytes()
        h = {"X-Reel": "1", "X-Name": "Dasara%20facts.mp4", "Content-Type": "application/octet-stream"}
        s = requests.Session(); s.trust_env = False
        assert s.put("http://127.0.0.1:8197/api/videos/upload", data=data, headers=h).status_code == 401  # signed out
        s.cookies.set(admin.COOKIE, token)
        assert s.put("http://127.0.0.1:8197/api/videos/upload", data=data, headers={**h, "X-Reel": "0"}).status_code == 403
        r = s.put("http://127.0.0.1:8197/api/videos/upload", data=data, headers=h); assert r.status_code == 200, r.text; vid = r.json()["id"]
        for _ in range(60):
            if core.one("SELECT state FROM videos WHERE id=?", vid)["state"] != "intake": break
            t.sleep(0.2)
        v = next(x for x in own.web_list() if x["id"] == vid); assert v["state"] == "draft" and v["title"] == "Dasara facts" and v["info"]["seconds"] == 4 and v["still"]
        assert s.get(f"http://127.0.0.1:8197/api/videos/{vid}/still").headers["Content-Type"] == "image/jpeg"
        assert (core.vdir(vid) / "video.mp4").read_bytes()[:64] and not list((core.DATA / "uploads").glob("*"))
    finally: server.shutdown()
    # details are kept exactly as typed
    try: own.web_set(vid, {"page": "kartoon_kannadiga", "caption": "", "platforms": ["instagram"]}); raise AssertionError
    except ValueError as e: assert "caption" in str(e)
    try: own.web_set(vid, {"page": "kartoon_kannadiga", "caption": "x", "platforms": ["youtube"], "when": "2026-12-26T09:00"}); raise AssertionError
    except ValueError as e: assert "passed" in str(e)
    assert next(x for x in own.web_list() if x["id"] == vid)["post_title"] == ""  # the file's name is never offered as the title
    try: own.web_set(vid, {"page": "kartoon_kannadiga", "caption": "x", "platforms": ["youtube"]}); raise AssertionError
    except ValueError as e: assert "title" in str(e)
    own.web_set(vid, {"page": "kartoon_kannadiga", "title": "  Mysuru   Dasara facts ", "caption": "ಮೈಸೂರು ದಸರಾ!\nLine two", "hashtags": "dasara #mysuru", "platforms": ["instagram", "youtube"], "when": "2026-12-27T19:30", "ai": False})
    v = next(x for x in own.web_list() if x["id"] == vid)
    sc = json.loads(core.one("SELECT script FROM videos WHERE id=?", vid)["script"])
    assert v["post_title"] == "Mysuru Dasara facts" and sc["youtube_title"] == "Mysuru Dasara facts" and sc["title"] == "Mysuru Dasara facts"
    assert v["caption"] == "ಮೈಸೂರು ದಸರಾ!\nLine two" and v["hashtags"] == ["#dasara", "#mysuru"] and v["platforms"] == ["instagram", "youtube"] and not v["ai"] and v["when"] == "Sun 27 Dec, 19:30"
    assert v["preview"].startswith("ಮೈಸೂರು ದಸರಾ!\nLine two") and "#dasara" in v["preview"] and "AI-assisted" not in v["preview"]
    assert own.web_schedule(vid) == "Sun 27 Dec, 19:30" and "scheduled for Sun 27 Dec, 19:30" in sent[-1][1]["text"]
    try: own.web_schedule(vid); raise AssertionError
    except ValueError: pass
    own.web_set(vid, {"page": "kartoon_kannadiga", "title": "Dasara", "caption": "new", "platforms": ["instagram"], "when": ""})  # still scheduled, now at the next free slot
    row = core.one("SELECT * FROM videos WHERE id=?", vid); assert row["state"] == "ready" and row["due"] > 0
    own.web_unschedule(vid); assert core.one("SELECT state FROM videos WHERE id=?", vid)["state"] == "draft"
    own.web_drop(vid); assert core.one("SELECT state FROM videos WHERE id=?", vid)["state"] == "dropped" and not any(x["id"] == vid for x in own.web_list())
    # a file that isn't a video ends up as "couldn't use it", with the reason
    bad = core.DATA / "uploads" / "x.mp4"; bad.parent.mkdir(exist_ok=True); bad.write_bytes(b"not a video"); i = own.web_take(bad, "x.mp4")
    for _ in range(50):
        if core.one("SELECT state FROM videos WHERE id=?", i)["state"] == "failed": break
        t.sleep(0.1)
    assert next(x for x in own.web_list() if x["id"] == i)["error"]


def test_telegram_upload_retries_and_falls_back(env, monkeypatch):
    """A dropped upload is tried again with the files rewound; a group Telegram won't take goes one picture at a time; errors never show the token."""
    import requests
    core.save_secrets(telegram="123:SECRET", owner=1); monkeypatch.setattr(tg, "WAIT", (0, 0)); monkeypatch.setattr(tg, "api", REAL_API)
    calls = []

    class Ok:
        def json(self): return {"ok": True, "result": {"message_id": 7}}

    def post(url, data=None, files=None, timeout=None):
        method = url.rsplit("/", 1)[1]; body = {k: v[1].read() for k, v in (files or {}).items()}
        calls.append((method, body))
        if method == "sendMediaGroup": raise requests.ConnectionError(f"HTTPSConnectionPool(host='api.telegram.org', port=443): Max retries exceeded with url: {url} (Caused by ProtocolError('Connection aborted.', ConnectionResetError(104, 'Connection reset by peer')))")
        if method == "sendPhoto" and sum(m == "sendPhoto" for m, _ in calls) == 1: raise requests.ConnectionError("reset")
        return Ok()

    monkeypatch.setattr(requests, "post", post); monkeypatch.setattr(tg.requests, "post", post)
    pages = styles.grid_pages()[:3]
    tg.album(pages, "Every style")
    groups = [b for m, b in calls if m == "sendMediaGroup"]; photos = [b for m, b in calls if m == "sendPhoto"]
    assert len(groups) == 3 and all(len(b["p0"]) > 1000 for b in groups)  # each try sent the whole files, not an empty rewound-less body
    assert len(photos) == 4 and photos[0]["photo"] == photos[1]["photo"] == pages[0].read_bytes()  # first photo dropped once, sent again whole
    try: tg.api("sendMediaGroup", media=[])
    except RuntimeError as e: msg = str(e)
    assert "SECRET" not in msg and "Connection reset by peer" in msg and msg.startswith("Telegram sendMediaGroup: ConnectionError")


def test_videos_scheduled_in_telegram_show_on_the_schedule_screen(env, monkeypatch, tmp_path):
    """A video Claude made and the owner approved in Telegram is on the Schedule screen, plays there, and changes made there reach the bot."""
    import json, requests
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from reelagents import bot, own, pipeline as pl
    from tests.test_flow import IDEA, SCRIPT
    _, sent = env
    monkeypatch.setattr(core, "now", lambda: datetime(2026, 12, 26, 12, 0, tzinfo=ZoneInfo("Asia/Kolkata")))  # a Saturday; the page posts Sun/Mon/Wed/Fri at 19:00
    idea = core.q("INSERT INTO ideas(channel,title,body,status,created) VALUES('kartoon_kannadiga','Peta',?,'yes',0)", json.dumps(IDEA))
    vid = core.q("INSERT INTO videos(idea,channel,title,state,style,script,created) VALUES(?,'kartoon_kannadiga','Peta','review','cartoon3d',?,0)", idea, json.dumps(SCRIPT, ensure_ascii=False))
    clip(core.vdir(vid) / "video.mp4")
    v = next(x for x in own.web_list() if x["id"] == vid); assert v["state"] == "review" and v["made"]  # still waiting for the owner's OK: shown as waiting, with a Schedule button
    assert bot.on_button(f"vid:ok:{vid}").startswith("Scheduled")  # approved in Telegram: its own time is the next free slot
    v = next(x for x in own.web_list() if x["id"] == vid)
    assert v["made"] and v["state"] == "ready" and v["when"] == "Sun 27 Dec, 19:00" and v["caption"] == "ನಮ್ಮ ಪೇಟ" and v["hashtags"] == ["#peta"]
    assert v["post_title"] == "Peta <story>" and v["video"] and v["still"] and v["style"] and v["platforms"] and v["preview"].startswith("ನಮ್ಮ ಪೇಟ")
    # the picture is taken from the video the first time it's asked for; the video plays in pieces
    monkeypatch.setenv("REEL_PORT", "8198"); server = admin.start_server("127.0.0.1"); token = admin.new_session()
    try:
        s = requests.Session(); s.trust_env = False; s.cookies.set(admin.COOKIE, token); base = f"http://127.0.0.1:8198/api/videos/{vid}"
        assert s.get(base + "/still").headers["Content-Type"] == "image/jpeg" and (core.vdir(vid) / "still.jpg").exists()
        size = (core.vdir(vid) / "video.mp4").stat().st_size
        full = s.get(base + "/video"); assert full.status_code == 200 and len(full.content) == size and full.headers["Accept-Ranges"] == "bytes"
        part = s.get(base + "/video", headers={"Range": "bytes=10-19"}); assert part.status_code == 206 and part.content == full.content[10:20] and part.headers["Content-Range"] == f"bytes 10-19/{size}"
        tail = s.get(base + "/video", headers={"Range": "bytes=-5"}); assert tail.status_code == 206 and tail.content == full.content[-5:]
        assert s.get(base + "/video", headers={"Range": f"bytes={size}-"}).status_code == 416
        assert s.get("http://127.0.0.1:8198/api/videos/999/video").status_code == 400
        s.cookies.clear(); assert s.get(base + "/video").status_code == 401
    finally: server.shutdown()
    # edited on the page: the caption is kept as typed, the YouTube title Claude wrote stays, the bot is told the new time
    try: own.web_set(vid, {"page": "other_page", "caption": "x", "platforms": ["instagram"]}); raise AssertionError
    except ValueError as e: assert "stays on the page" in str(e)
    own.web_set(vid, {"page": "kartoon_kannadiga", "title": "Peta <story>", "caption": "ಹೊಸ caption", "hashtags": "#mysuru", "platforms": ["instagram"], "when": "2026-12-28T08:30"})
    row = core.one("SELECT * FROM videos WHERE id=?", vid); sc = json.loads(row["script"])
    assert row["state"] == "ready" and sc["caption"] == "ಹೊಸ caption" and sc["hashtags"] == ["#mysuru"] and sc["youtube_title"] == "Peta <story>" and sc["scenes"] == SCRIPT["scenes"]
    assert any("now goes out Mon 28 Dec, 08:30 (from the setup page)" in m[1].get("text", "") for m in sent[-3:])
    assert core.kv(f"progress:{vid}")  # the made video's progress message shows the new time
    # "next posting time": it goes back in the page's queue, and the page says when that is
    own.web_set(vid, {"page": "kartoon_kannadiga", "title": "Why the Mysore peta", "caption": "ಹೊಸ caption", "platforms": ["instagram"], "when": ""})
    assert json.loads(core.one("SELECT script FROM videos WHERE id=?", vid)["script"])["youtube_title"] == "Why the Mysore peta"
    assert core.one("SELECT due FROM videos WHERE id=?", vid)["due"] is None
    v = next(x for x in own.web_list() if x["id"] == vid); assert v["state"] == "ready" and v["slot"] == "Sun 27 Dec, 19:00"
    # unscheduled here: waiting for the OK again, so Telegram's Approve works; scheduled again from the page
    own.web_unschedule(vid); assert core.one("SELECT state FROM videos WHERE id=?", vid)["state"] == "review"
    assert next(x for x in own.web_list() if x["id"] == vid)["state"] == "review"
    assert own.web_schedule(vid) == "Sun 27 Dec, 19:00" and core.one("SELECT state FROM videos WHERE id=?", vid)["state"] == "ready"
    monkeypatch.setattr(pl, "last_slot", lambda c, now: now); out = []
    monkeypatch.setattr(pl, "start_posting", lambda v, c: out.append(v["id"])); pl.post_once(); assert out == [vid]  # the queue still posts it
    own.web_drop(vid); assert core.one("SELECT state FROM videos WHERE id=?", vid)["state"] == "dropped" and not any(x["id"] == vid for x in own.web_list())
