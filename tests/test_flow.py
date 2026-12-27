"""Whole flow with a real git repo and the real renderer; Claude, ElevenLabs, Telegram and the platforms are stand-ins."""
import base64, json, subprocess, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import pytest
from reelagents import bot, brain, cloud, core, pipeline as pl, publish, telegram as tg, voice

ROOT = Path(__file__).resolve().parent.parent
sh = lambda *a, cwd=None: subprocess.run([str(x) for x in a], cwd=cwd, check=True, capture_output=True, text=True).stdout
IDEA = {"title": "Why the Mysore peta", "hook": "ಅಜ್ಜ, ಇದು ಏನು?", "story": "A story.", "why_now": "Festival", "format": "Q&A", "sources": ["https://example.org/a"]}
SCRIPT = {"title": "Peta", "caption": "ನಮ್ಮ ಪೇಟ", "hashtags": ["#peta"], "youtube_title": "Peta <story>", "english": "Grandpa, what is this?",
          "scenes": [{"speaker": "putti", "narration": "ಅಜ್ಜ, ಇದು ಏನು?", "visual": "x"}, {"speaker": "ajja", "narration": "ಇದು ಮೈಸೂರು ಪೇಟ!", "visual": "y"}]}


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DATA", tmp_path / "data"); monkeypatch.setattr(core, "SECRETS", tmp_path / "data/secrets.json")
    sent = []
    def api(method, files=None, timeout=60, poll=None, **kw): sent.append((method, kw)); return {"message_id": len(sent), "message_thread_id": 7}
    monkeypatch.setattr(tg, "api", api); monkeypatch.setattr(pl, "quiet", lambda: False)
    core.save_secrets(telegram="t", owner=1, elevenlabs="k", cloud={"url": "https://api.anthropic.com/v1/claude_code/routines/trig_1/fire", "token": "x"})
    core.DATA.mkdir(parents=True, exist_ok=True); (core.DATA / "config.yaml").write_text("voice: {by: pi}\n")  # these tests record on this machine; test_voice_progress covers the cloud
    c = core.channels()["kartoon_kannadiga"]
    for p in c["cast"].values(): p["voice"] = "v1"
    core.save_channel(c)
    return tmp_path, sent


def fake_brain(monkeypatch):
    def ask(prompt, schema, web=False):
        k = set(schema["properties"])
        if k == {"ideas"}: return {"ideas": [IDEA, {**IDEA, "title": "Off theme"}]}
        if k == {"verdicts"}: return {"verdicts": [{"ok": True, "reason": ""}, {"ok": False, "reason": "no"}]}
        if k == {"ok", "doubts", "script"}: return {"ok": True, "doubts": [], "script": json.loads(json.dumps(SCRIPT))}
        return json.loads(json.dumps(SCRIPT))
    monkeypatch.setattr(brain, "ask", ask)


def fake_eleven(monkeypatch, tmp):
    calls = []
    def post(path, body, **kw):
        calls.append(path); f = tmp / "tone.mp3"; n = 1.2
        sh("ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=200:d={n if 'speech' in path else 5}", f)
        class R: content = f.read_bytes()
        t = body.get("text", ""); step = n / max(1, len(t))
        R.json = lambda self=None: {"audio_base64": base64.b64encode(R.content).decode(), "alignment": {"characters": list(t), "character_start_times_seconds": [i * step for i in range(len(t))], "character_end_times_seconds": [(i + 1) * step for i in range(len(t))]}}
        return R
    monkeypatch.setattr(voice, "_post", post); return calls


def test_idea_to_posted(env, monkeypatch):
    tmp, sent = env; fake_brain(monkeypatch); calls = fake_eleven(monkeypatch, tmp)
    # a real "GitHub": a bare repo plus the clone this project would live in
    bare, home, cl = tmp / "hub.git", tmp / "home", tmp / "cloud"
    sh("git", "init", "-q", "--bare", "-b", "main", bare); sh("git", "clone", "-q", bare, home)
    for k, v in (("user.name", "Vineet"), ("user.email", "v@example.org")): sh("git", "config", k, v, cwd=home)
    (home / "README.md").write_text("x"); sh("git", "add", ".", cwd=home); sh("git", "commit", "-qm", "x", cwd=home); sh("git", "push", "-q", "origin", "HEAD:main", cwd=home)
    real = cloud.git; monkeypatch.setattr(cloud, "git", lambda *a, cwd=None, binary=False: real(*a, cwd=home if cwd == core.ROOT else cwd, binary=binary))
    fired = []; monkeypatch.setattr(cloud, "fire", lambda j: fired.append(j) or "https://claude.ai/code/s")
    cfg = core.config(); cfg["video"] = {"width": 540, "height": 960, "fps": 24}; monkeypatch.setattr(core, "config", lambda: cfg)

    pl.work_once()
    ideas = core.q("SELECT * FROM ideas"); assert [i["title"] for i in ideas] == ["Why the Mysore peta"]  # the off-theme one was stopped
    assert core.one("SELECT COUNT(*) n FROM videos")["n"] == 0  # nothing is made before approval
    assert bot.on_button(f"idea:yes:{ideas[0]['id']}").startswith("On it"); assert bot.on_button(f"idea:yes:{ideas[0]['id']}") == "Already handled"
    st = lambda: core.one("SELECT * FROM videos WHERE id=1")
    for want in ("voice", "submit", "cloud"): pl.work_once(); assert st()["state"] == want, st()["error"]
    assert calls.count("/text-to-speech/v1/with-timestamps") == 2

    # play the part of Claude in the cloud
    jid = fired[0]; sh("git", "clone", "-q", bare, cl); sh("git", "checkout", "-q", "-B", f"claude/{jid}", f"origin/job/{jid}", cwd=cl); w = cl / "work" / jid
    job = json.loads((w / "job.json").read_text()); assert "voice" not in job["channel"]["cast"]["ajja"] and job["author"]["name"] == "Vineet"
    assert job["scenes"][1]["words"][0]["t0"] >= job["scenes"][0]["end"]
    (w / "film.json").write_text(json.dumps({"scenes": [{"place": "village", "speaker": "putti", "characters": [{"id": "putti"}]}, {"place": "fort", "speaker": "ajja", "characters": [{"id": "ajja"}]}]}))
    print(sh("node", ROOT / "studio/render.mjs", w)); (w / "out/result.json").write_text('{"ok":true,"summary":"s"}')
    sh("git", "add", "-f", f"work/{jid}/film.json", f"work/{jid}/out", cwd=cl); sh("git", "-c", "user.name=V", "-c", "user.email=v@e", "commit", "-qm", "r", cwd=cl); sh("git", "push", "-q", "origin", f"claude/{jid}", cwd=cl)

    pl.work_once(); assert st()["state"] == "deliver", st()["error"]
    assert st()["version"] == 1 and (core.vdir(1) / "versions/1/video.mp4").exists()  # every finished render is kept as a version (versions.py)
    assert sh("git", "branch", "--list", cwd=bare).split() == ["*", "main"]  # both job branches are gone
    n = len(sent); pl.work_once(); assert st()["state"] == "review" and st()["style"] == "cartoon3d"
    assert [m for m, _ in sent[n:]] == ["sendVideo", "editMessageText"]  # the video, then its progress message moves on to "Your OK"
    # a picture change makes a new revision that starts from the previous film and pays for no new voice
    bot.on_button("vid:pic:1"); bot.on_message({"text": "make it evening", "chat": {}}); n = len(calls); pl.work_once()
    assert st()["state"] == "cloud" and fired[1].endswith("-r2") and len(calls) == n
    assert "film.json" in sh("git", "ls-tree", "-r", "--name-only", f"job/{fired[1]}", cwd=bare)
    core.set_video(1, state="review"); tz = ZoneInfo("Asia/Kolkata"); monkeypatch.setattr(core, "now", lambda: datetime(2026, 12, 25, 12, 0, tzinfo=tz))
    assert bot.on_button("vid:ok:1") == "Scheduled: Fri 25 Dec, 19:00" and bot.on_button("vid:ok:1") == "Already handled"

    # posting: right time, once, one platform fails and recovers
    core.save_account("kartoon_kannadiga", "instagram", {"id": "i", "token": "a"}); core.save_account("kartoon_kannadiga", "facebook", {"id": "f", "token": "b"})
    posted = []; fail = {"n": 1}
    def ig(acc, f, text, c, s): posted.append(("ig", acc["id"], text)); return "1", "u"
    def fb(acc, f, text, c, s):
        if fail["n"]: fail["n"] -= 1; raise RuntimeError("busy")
        posted.append(("fb", acc["id"], text)); return "2", "u"
    monkeypatch.setattr(publish, "SEND", {"instagram": ig, "facebook": fb})
    monkeypatch.setattr(core, "now", lambda: datetime(2026, 12, 25, 18, 59, tzinfo=tz)); pl.post_once(); assert not posted
    monkeypatch.setattr(core, "now", lambda: datetime(2026, 12, 25, 19, 1, tzinfo=tz)); pl.post_once(); pl.post_once()
    assert [p[0] for p in posted] == ["ig"] and "AI-assisted" in posted[0][2] and "#kannada" in posted[0][2]
    core.q("UPDATE posts SET next_try=0"); pl.post_once(); assert [p[0] for p in posted] == ["ig", "fb"]
    assert st()["state"] == "posting"; bot.on_button("post:sent:1:youtube"); assert st()["state"] == "posted"


def make_ready(channel="kartoon_kannadiga"):
    i = core.q("INSERT INTO ideas(channel,title,body,status) VALUES(?,?,?,?)", channel, "t", "{}", "yes")
    return core.q("INSERT INTO videos(idea,channel,title,state,script,ready_at) VALUES(?,?,?,?,?,1)", i, channel, "t", "ready", json.dumps(SCRIPT))


def test_unsure_is_never_posted_twice(env, monkeypatch):
    v = make_ready(); core.save_account("kartoon_kannadiga", "instagram", {"id": "i", "token": "a"}); n = []
    def ig(*a): n.append(1); raise publish.Unsure("lost")
    monkeypatch.setattr(publish, "SEND", {"instagram": ig}); monkeypatch.setattr(tg, "video", lambda *a, **k: 1)
    pl.start_posting(core.one("SELECT * FROM videos WHERE id=?", v), core.channels()["kartoon_kannadiga"])
    pl.post_once(); pl.post_once(); assert len(n) == 1
    core.q("UPDATE posts SET status='sending' WHERE platform='instagram'"); pl.recover(); pl.post_once(); assert len(n) == 1


def test_pages_stay_separate(env, monkeypatch):
    c = core.channels()["kartoon_kannadiga"]; core.save_channel({**c, "id": "space_page", "name": "Space", "schedule": {"days": core.DAYS, "times": ["09:00"]}})
    make_ready("space_page"); monkeypatch.setattr(tg, "video", lambda *a, **k: 1); seen = []
    core.save_account("kartoon_kannadiga", "instagram", {"id": "KANNADA", "token": "a"}); core.save_account("space_page", "instagram", {"id": "SPACE", "token": "b"})
    monkeypatch.setattr(publish, "SEND", {"instagram": lambda acc, *a: seen.append(acc["id"]) or ("1", "")})
    monkeypatch.setattr(core, "now", lambda: datetime(2026, 12, 25, 9, 5, tzinfo=ZoneInfo("Asia/Kolkata"))); pl.post_once(); assert seen == ["SPACE"]


def test_failures_stop_and_tell(env, monkeypatch):
    tmp, sent = env; monkeypatch.setattr(pl, "wants_ideas", lambda c: False); make_ready(); core.set_video(1, state="script")
    monkeypatch.setattr(brain, "script", lambda *a: (_ for _ in ()).throw(ValueError("bad"))); core.q("UPDATE videos SET next_try=0")
    for _ in range(4): pl.work_once(); core.q("UPDATE videos SET next_try=0")
    assert core.one("SELECT state FROM videos")["state"] == "failed" and "stopped" in sent[-1][1]["text"]
    assert bot.on_button("vid:retry:1") == "Trying again" and core.one("SELECT state FROM videos")["state"] == "script"
    monkeypatch.setattr(brain, "script", lambda *a: (_ for _ in ()).throw(brain.Busy("limit"))); pl.work_once()
    assert core.one("SELECT tries FROM videos")["tries"] == 0  # a plan limit is waiting, not failing


def test_voice_budget(env, monkeypatch):
    tmp, _ = env; calls = fake_eleven(monkeypatch, tmp); c = core.channels()["kartoon_kannadiga"]; c["voice_chars_per_month"] = 5
    with pytest.raises(voice.Budget): voice.speak(c, SCRIPT, core.vdir(1))
    assert not calls


def test_strangers_and_bad_input(env, monkeypatch):
    seen = []; monkeypatch.setattr(bot, "on_message", lambda m: seen.append(m["text"]))
    ups = [{"update_id": 1, "message": {"from": {"id": 666}, "text": "bad"}}, {"update_id": 2, "message": {"from": {"id": 1}, "text": "good"}}]
    def api(method, **k):
        if ups: r = ups[:]; ups.clear(); return r
        raise KeyboardInterrupt
    monkeypatch.setattr(tg, "api", api)
    with pytest.raises(KeyboardInterrupt): bot.listen()
    assert seen == ["good"]
    c = core.channels()["kartoon_kannadiga"]
    for bad in ({"id": "../x"}, {"seconds": 500}, {"schedule": {"days": ["someday"], "times": ["19:00"]}}, {"evil": 1}): assert core.check_channel({**c, **bad})
    assert (core.SECRETS.stat().st_mode & 0o777) == 0o600


class R:
    def __init__(s, d, code=200, h=None): s.d, s.status_code, s.ok, s.headers, s.text = d, code, code < 400, h or {}, json.dumps(d)
    def json(s): return s.d


def test_platform_requests(env, monkeypatch):
    f = core.vdir(1) / "video.mp4"; f.write_bytes(b"1234"); log = []; core.save_secrets(google={"client_id": "c", "client_secret": "s"})
    def post(url, **k):
        log.append((url, k))
        if url.endswith("/media"): return R({"id": "M"})
        if "rupload" in url: return R({"success": True})
        if "oauth2" in url: return R({"access_token": "T"})
        if "googleapis.com/upload" in url: return R({}, h={"Location": "https://up"})
        return R({"id": "P", "video_id": "V", "success": True})
    monkeypatch.setattr(publish.requests, "post", post); monkeypatch.setattr(publish.requests, "get", lambda url, **k: R({"status_code": "FINISHED", "permalink": "link"}))
    monkeypatch.setattr(publish.requests, "put", lambda *a, **k: R({"id": "Y", "status": {"privacyStatus": "private"}}))
    c = core.channels()["kartoon_kannadiga"]
    assert publish.instagram({"id": "I", "token": "t"}, f, "cap", c, SCRIPT) == ("P", "link")
    assert log[0][1]["data"]["is_ai_generated"] == "true" and log[1][1]["headers"]["file_size"] == "4"
    assert publish.facebook({"id": "F", "token": "t"}, f, "cap", c, SCRIPT)[0] == "V"
    i, url = publish.youtube({"refresh_token": "r"}, f, "cap", c, SCRIPT); assert i == "Y" and "private" in url
    assert "<" not in log[-1][1]["json"]["snippet"]["title"]
    monkeypatch.setattr(publish.requests, "post", lambda url, **k: R({}, 503) if "media_publish" in url else post(url, **k))
    with pytest.raises(publish.Unsure): publish.instagram({"id": "I", "token": "t"}, f, "cap", c, SCRIPT)
