"""Your own videos, the upload page, and Claude Code on the Pi. ffmpeg, HTTP and the Claude Code program are real; its API, Telegram and the platforms are stand-ins."""
import json, os, shutil, sqlite3, subprocess, sys, threading, time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo
import pytest, requests
from reelagents import assistant, bot, brain, core, desktop, own, pipeline as pl, publish, telegram as tg, web
from tests.test_flow import env  # noqa: F401

TZ = ZoneInfo("Asia/Kolkata")


def clip(f, size="1080x1920", secs=4, fps=30, sound=True, codec=("-c:v", "libx264", "-pix_fmt", "yuv420p")):
    a = ["-f", "lavfi", "-i", f"sine=f=300:d={secs}", "-shortest"] if sound else []
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s={size}:r={fps}:d={secs}", *a, *codec, str(f)], check=True); return f


def planner(monkeypatch, **kw):
    seen = []
    def f(text, chans, before=None):
        seen.append((text, before)); return {"page": "kartoon_kannadiga", "when": "", "platforms": [], "title": "Dasara", "caption": "ದಸರಾ!", "hashtags": ["#dasara"], **kw}
    monkeypatch.setattr(brain, "plan_post", f); return seen


def arrive(tmp, text=""):
    f = clip(tmp / "a.mp4"); own.deliver(f, own.new_name("My clip.MP4"), text); own.watch(); own.watch()


def test_video_is_scheduled_and_posted_on_time(env, monkeypatch):
    tmp, sent = env; at = datetime.now(TZ).replace(microsecond=0, second=0).timestamp() + 7200
    planner(monkeypatch, when=f"{datetime.fromtimestamp(at, TZ):%Y-%m-%dT%H:%M}", platforms=["instagram"])
    core.save_account("kartoon_kannadiga", "instagram", {"id": "i", "token": "a"}); out = []
    monkeypatch.setattr(publish, "SEND", {"instagram": lambda acc, f, text, c, s: out.append((f.exists(), text, c["ai_label"])) or ("1", "u")})
    arrive(tmp, "Dasara, in two hours, Instagram")
    v = lambda: core.one("SELECT * FROM videos WHERE id=1")
    assert v()["state"] == "draft" and v()["due"] == at and not list(own.inbox().glob("*.*"))
    pl.post_once(); assert bot.on_button("own:ai:1") == "AI label off"
    assert bot.on_button("own:ok:1").startswith("Scheduled") and bot.on_button("own:ok:1") == "Already handled"
    monkeypatch.setattr(pl, "last_slot", lambda c, now: now)  # a normal slot must not take a video with its own time
    pl.post_once(); assert v()["state"] == "ready" and not out
    real = core.now; monkeypatch.setattr(core, "now", lambda: real() + timedelta(seconds=7230)); pl.post_once(); pl.post_once()
    assert v()["state"] == "posted" and len(out) == 1 and out[0][0] and out[0][2] is False and "AI-assisted" not in out[0][1]
    assert [p["platform"] for p in core.q("SELECT * FROM posts")] == ["instagram"]


def test_missed_time_is_asked_about(env, monkeypatch):
    tmp, sent = env; planner(monkeypatch); arrive(tmp, "x"); core.set_video(1, state="ready", due=time.time() - 5 * 3600)
    monkeypatch.setattr(pl, "last_slot", lambda c, now: None)  # otherwise it also says "no video is ready" when run in the evening
    pl.post_once(); assert core.one("SELECT state FROM videos")["state"] == "draft" and "missed this time" in sent[-1][1]["text"]
    assert bot.on_button("own:ok:1") == "Pick a new time"


def test_video_without_words_and_changes(env, monkeypatch):
    tmp, sent = env; seen = planner(monkeypatch); monkeypatch.setattr(bot, "background", lambda f, *a, cid=None: f(*a))
    arrive(tmp); assert core.kv("waiting") == ["own", 1] and not seen
    bot.on_message({"text": "about Dasara", "chat": {}}); assert "19:00" in sent[-1][1]["text"] and "you to post" in sent[-1][1]["text"]
    bot.on_message({"text": "/edit 1 only YouTube", "chat": {}}); assert seen[-1][0] == "only YouTube" and seen[-1][1]["caption"] == "ದಸರಾ!"
    monkeypatch.setattr(brain, "plan_post", lambda *a: (_ for _ in ()).throw(brain.Busy("limit"))); before = core.one("SELECT * FROM videos")
    own.plan(1, "8pm"); assert core.one("SELECT * FROM videos") == before
    planner(monkeypatch, when="2020-01-01T10:00"); own.plan(1, "x"); assert "already passed" in sent[-1][1]["text"]


def test_files_are_made_acceptable(env):
    tmp, _ = env
    a = own.prepare(clip(tmp / "ok.mp4"), tmp / "1.mp4"); assert (a["width"], a["height"]) == (1080, 1920)
    b = own.prepare(clip(tmp / "big.mkv", "1440x2560", 3, 15, False, ("-c:v", "mpeg4")), tmp / "2.mp4"); assert (b["width"], b["height"]) == (1080, 1920)
    st = own.probe(tmp / "2.mp4")["streams"]; assert {s["codec_name"] for s in st} == {"h264", "aac"} and st[0]["avg_frame_rate"] == "30/1"
    with pytest.raises(ValueError, match="seconds"): own.prepare(clip(tmp / "s.mp4", secs=1), tmp / "3.mp4")
    (own.inbox() / "bad.mp4").write_text("not a video"); own.watch(); own.watch(); assert (own.inbox() / "failed/bad.mp4").exists()


def test_old_database_is_upgraded(env):
    core.DATA.mkdir(exist_ok=True); c = sqlite3.connect(core.DATA / "reels.db"); c.execute("CREATE TABLE videos(id INTEGER PRIMARY KEY, idea INTEGER, channel TEXT, title TEXT, state TEXT)"); c.execute("INSERT INTO videos(title) VALUES('old')"); c.commit(); c.close()
    v = core.one("SELECT * FROM videos"); assert v["title"] == "old" and v["due"] is None


def test_upload_page(env, monkeypatch):
    tmp, _ = env; cfg = core.config() | {"upload_port": 18088}; monkeypatch.setattr(core, "config", lambda: cfg); monkeypatch.setattr(web, "address", lambda: "127.0.0.1"); s = web.serve(); net = requests.Session(); net.trust_env = False
    try:
        u = web.link("up"); assert "Send a video" in net.get(u).text and net.get(u[:-3] + "xxx").status_code == 404
        r = net.put(u, data=b"abc", headers={"X-Name": "..%2F..%2Fevil.mp4", "X-Text": "%E0%B2%95 tomorrow"}); assert r.status_code == 200
        f, = own.inbox().glob("*.mp4"); assert f.read_bytes() == b"abc" and f.with_suffix(".txt").read_text() == "ಕ tomorrow"
        assert net.put(u, data=b"abc", headers={"X-Name": "x.sh"}).status_code == 415
        (core.vdir(4) / "video.mp4").write_bytes(b"film"); d = web.link("down", 4); assert net.get(d).content == b"film" and net.put(d, data=b"a").status_code == 404
        assert net.get(web.link("up", minutes=-1)).status_code == 404
    finally: s.shutdown(); s.server_close()


# ---- Claude Code on the Pi ----
class FakeClaude(BaseHTTPRequestHandler):
    """Plays the model: hands out the scripted turns in order."""
    turns, seen = [], []

    def log_message(self, *a): pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "/messages" not in self.path or "count_tokens" in self.path or not body.get("tools"): block = {"type": "text", "text": "ok"}
        else:
            FakeClaude.seen.append(body); block = FakeClaude.turns.pop(0) if FakeClaude.turns else {"type": "text", "text": "finished"}
        tool = block["type"] == "tool_use"
        if tool: block = {"id": f"toolu_{len(self.seen)}", **block}
        ev = [("message_start", {"message": {"id": "m", "type": "message", "role": "assistant", "model": body.get("model", "x"), "content": [], "stop_reason": None, "usage": {"input_tokens": 1, "output_tokens": 1}}}),
              ("content_block_start", {"index": 0, "content_block": {**block, "input": {}} if tool else {"type": "text", "text": ""}}),
              ("content_block_delta", {"index": 0, "delta": {"type": "input_json_delta", "partial_json": json.dumps(block["input"])} if tool else {"type": "text_delta", "text": block["text"]}}),
              ("content_block_stop", {"index": 0}), ("message_delta", {"delta": {"stop_reason": "tool_use" if tool else "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 1}}), ("message_stop", {})]
        out = "".join(f"event: {k}\ndata: {json.dumps({'type': k, **v})}\n\n" for k, v in ev).encode()
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)


use = lambda name, **i: {"type": "tool_use", "name": name, "input": i}


@pytest.mark.skipif(not shutil.which("claude"), reason="Claude Code is not installed")
def test_claude_code_asks_before_acting(env, monkeypatch, tmp_path):
    """The real program, end to end: a refused command does not run, an allowed one does, and the key file is never open."""
    tmp, sent = env; ws = tmp_path / "ws"; (core.DATA / "config.yaml").write_text(f"assistant: {{workspace: {ws}, display: ':77'}}")
    api = ThreadingHTTPServer(("127.0.0.1", 0), FakeClaude); threading.Thread(target=api.serve_forever, daemon=True).start()
    tele = Telegram.start()
    for k in list(os.environ):
        if k.startswith(("CLAUDE", "ANTHROPIC")): monkeypatch.delenv(k)
    home = tmp_path / "home"; home.mkdir()
    for k, v in {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{api.server_port}", "ANTHROPIC_API_KEY": "test", "HOME": str(home), "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "FAKE_TELEGRAM": f"http://127.0.0.1:{tele.server_port}",
                 "PYTHONSTARTUP": ""}.items(): monkeypatch.setenv(k, v)
    # the tool server is another process, so its Telegram address is swapped by a small start file
    (tmp_path / "sitecustomize.py").write_text("import os, requests\n_p = requests.post\nrequests.post = lambda u, **k: _p(u.replace('https://api.telegram.org', os.environ['FAKE_TELEGRAM']), **k)\n")
    real = assistant.command
    def command(task, session):
        c = real(task, session); i = c.index("--mcp-config") + 1; m = json.loads(c[i]); m["mcpServers"]["pi"]["env"]["PYTHONPATH"] += f":{tmp_path}"; c[i] = json.dumps(m); return c
    monkeypatch.setattr(assistant, "command", command)
    answers = iter(["no", "yes", "all"])
    def owner():
        while True:
            for a in core.q("SELECT * FROM approvals WHERE answer IS NULL"): bot.on_button(f"ok:{next(answers)}:{a['id']}")
            time.sleep(0.2)
    threading.Thread(target=owner, daemon=True).start()
    FakeClaude.seen.clear(); FakeClaude.turns[:] = [use("Bash", command=f"touch {tmp_path}/refused", description="a"), use("Bash", command=f"touch {tmp_path}/allowed", description="b"), use("Write", file_path=str(ws / "note.txt"), content="hi"),
        use("Read", file_path=str(core.SECRETS)), use("Bash", command=f"cat {core.SECRETS}", description="c"), use("mcp__pi__send_file", path="note.txt", note="here"), use("mcp__pi__send_file", path="../data/secrets.json", note=""),
        use("Bash", command=f"touch {tmp_path}/more", description="d"), use("Bash", command=f"touch {tmp_path}/trusted", description="e"), {"type": "text", "text": "All <done>"}]
    assistant._now["task"] = "t1"
    try: r = assistant.work("do things", None)
    finally: assistant._now["task"] = None; api.shutdown(); tele.shutdown()
    assert r == {"answers": ["All <done>"], "error": None}, r
    assert not (tmp_path / "refused").exists() and (tmp_path / "allowed").exists() and (tmp_path / "more").exists() and (tmp_path / "trusted").exists() and (ws / "note.txt").read_text() == "hi"
    assert core.one("SELECT COUNT(*) n FROM approvals")["n"] == 3 and Telegram.seen.count("sendDocument") == 1 and Telegram.seen.count("sendMessage") == 3
    assert '"elevenlabs": "k"' not in json.dumps(FakeClaude.seen).replace('\\"', '"') and core.kv("session")


class Telegram(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a): pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"])); Telegram.seen.append(self.path.split("/")[-1]); b = b'{"ok":true,"result":{"message_id":1}}'
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    @classmethod
    def start(cls):
        cls.seen.clear(); s = ThreadingHTTPServer(("127.0.0.1", 0), cls); threading.Thread(target=s.serve_forever, daemon=True).start(); return s


@pytest.mark.skipif(not all(map(shutil.which, ("Xtigervnc", "openbox", "xdotool", "scrot", "xterm"))), reason="desktop programs are not installed")
def test_real_desktop(env, tmp_path):
    (core.DATA / "config.yaml").write_text(f"assistant: {{workspace: {tmp_path}, display: ':77'}}")
    p = subprocess.Popen(["bash", str(core.ROOT / "deploy/desktop.sh"), ":77"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); x = None
    try:
        for _ in range(50):
            try: desktop._do("xdotool", "getdisplaygeometry"); break
            except RuntimeError: time.sleep(0.2)
        time.sleep(1); x = subprocess.Popen(["xterm", "-geometry", "100x30+100+100"], env=desktop._env(), cwd=tmp_path); time.sleep(2)
        desktop.click(300, 250); desktop.type_text("echo ok --x > typed.txt"); pic = desktop.press("Return"); assert pic[0]["mimeType"] == "image/png"
        assert (tmp_path / "typed.txt").read_text() == "ok --x\n"
        with pytest.raises(ValueError): desktop.click(5000, 1)
        with pytest.raises(ValueError): desktop.press("a; reboot")
        with pytest.raises(ValueError): desktop.open_url("file:///etc/passwd")
        shots = []; tg_photo, tg.photo = tg.photo, lambda f, *a: shots.append(f.stat().st_size)
        try: assert desktop.mark({"x": 5, "y": 5}, None) and shots[0] > 0
        finally: tg.photo = tg_photo
    finally:
        x and x.kill(); os.killpg(p.pid, 15)


def test_only_one_task_and_files(env, monkeypatch, tmp_path):
    tmp, sent = env; (core.DATA / "config.yaml").write_text(f"assistant: {{workspace: {tmp_path / 'ws'}}}"); ran = []; go = threading.Event()
    monkeypatch.setattr(assistant, "work", lambda t, s: ran.append(t) or go.wait(5) and {"answers": ["y" * 8000], "error": None})
    assistant.start("one"); time.sleep(.1); assistant.start("two"); assert "still on your last message" in sent[-1][1]["text"]; go.set(); time.sleep(.3)
    assert ran == ["one"] and not assistant.busy() and sum(len(k.get("text", "")) for m, k in sent) >= 8000
    monkeypatch.setattr(tg, "download", lambda i, d: d.write_bytes(b"x")); bot.on_file({}, {"file_id": "1"}, "../../a b.pdf", "application/pdf")
    assert [f.name for f in (tmp_path / "ws/from-telegram").iterdir()] == ["_.._a_b.pdf"]
    monkeypatch.setattr(web, "link", lambda k: "LINK"); bot.on_file({}, {"file_id": "1", "file_size": 30_000_000}, "a.mp4", "video/mp4"); assert "LINK" in sent[-1][1]["text"]


def test_programs_get_the_machines_own_libraries():
    """The installed Linux app's starter sets LD_LIBRARY_PATH to its own libraries; ffmpeg and the rest must not inherit that."""
    assert core.system_env({"LD_LIBRARY_PATH": "/app/_internal", "LD_LIBRARY_PATH_ORIG": "/usr/lib/extra", "A": "1"}, bundle="/app/_internal") == {"LD_LIBRARY_PATH": "/usr/lib/extra", "A": "1"}
    assert core.system_env({"LD_LIBRARY_PATH": "/app/_internal", "A": "1"}, bundle="/app/_internal") == {"A": "1"}


def test_a_restarted_app_does_not_hand_its_bundle_back(tmp_path):
    """After "Update now" the new copy is started by the old one, so the saved original setting points at an app bundle too."""
    new, old = tmp_path / "app/_internal", tmp_path / "app.old/_internal"
    for d in (new, old): d.mkdir(parents=True); (d / "base_library.zip").write_bytes(b"")
    env = {"LD_LIBRARY_PATH": str(new), "LD_LIBRARY_PATH_ORIG": str(new)}
    assert core.system_env(env, bundle=str(new)) == {}
    env = {"LD_LIBRARY_PATH": str(new), "LD_LIBRARY_PATH_ORIG": f"{old}{os.pathsep}/opt/cuda/lib"}
    assert core.system_env(env, bundle=str(new)) == {"LD_LIBRARY_PATH": "/opt/cuda/lib"}


def test_an_unreadable_file_says_why(tmp_path):
    f = tmp_path / "clip.mov"; f.write_bytes(b"not a video at all" * 100)
    with pytest.raises(ValueError, match="ffprobe couldn't read clip.mov: .*Invalid data"): own.prepare(f, tmp_path / "out.mp4")
