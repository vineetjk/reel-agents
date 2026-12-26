"""Broken voice files, the voice recorded by Claude in the cloud, and the progress shown for each video."""
import json, subprocess, time
from pathlib import Path
import pytest
from reelagents import admin, bot, cloud, core, mix, pipeline as pl, progress, voice
from tests.test_flow import IDEA, SCRIPT, env, fake_brain, fake_eleven, sh  # noqa: F401  (env is a fixture)


def tone(f, n=1.0):
    Path(f).parent.mkdir(parents=True, exist_ok=True); sh("ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=220:d={n}", f); return Path(f)


def test_broken_audio_is_named_not_hidden(tmp_path):
    (tmp_path / "empty.mp3").write_bytes(b"")
    (tmp_path / "text.mp3").write_bytes(b'{"detail":{"status":"quota_exceeded"}}' + b" " * 300)
    with pytest.raises(mix.BadAudio, match="0 bytes"): mix.seconds(tmp_path / "empty.mp3")
    with pytest.raises(mix.BadAudio, match="starts with text"): mix.seconds(tmp_path / "text.mp3")
    with pytest.raises(mix.BadAudio, match="missing"): mix.seconds(tmp_path / "none.mp3")
    assert 0.9 < mix.seconds(tone(tmp_path / "ok.mp3")) < 1.2


def test_a_broken_saved_line_is_recorded_again(env, monkeypatch):
    tmp, _ = env; calls = fake_eleven(monkeypatch, tmp); c = core.channels()["kartoon_kannadiga"]; d = core.vdir(1)
    want = voice.lines(c, SCRIPT)[0]["want"]
    mix.line_file(d, 0).parent.mkdir(parents=True); mix.line_file(d, 0).write_bytes(b"")  # what video 1 had: a saved line that can't be read
    mix.line_file(d, 0).with_suffix(".json").write_text(json.dumps({"want": want, "al": None}))
    scenes, dur, _ = voice.speak(c, SCRIPT, d)
    assert calls.count("/text-to-speech/v1/with-timestamps") == 2 and dur > 2 and scenes[1]["start"] > 0
    voice.speak(c, SCRIPT, d); assert calls.count("/text-to-speech/v1/with-timestamps") == 2  # good lines are never paid for twice


def test_unusable_audio_from_elevenlabs_says_so(env, monkeypatch):
    c = core.channels()["kartoon_kannadiga"]
    class Empty:
        def json(self): return {"audio_base64": "", "alignment": None}
    monkeypatch.setattr(voice, "_post", lambda *a, **k: Empty())
    with pytest.raises(mix.BadAudio, match="ElevenLabs answered for line 1"): voice.speak(c, SCRIPT, core.vdir(1))
    assert not mix.line_file(core.vdir(1), 0).exists()  # nothing broken is kept for the next try


def git_world(tmp, monkeypatch):
    bare, home = tmp / "hub.git", tmp / "home"
    sh("git", "init", "-q", "--bare", "-b", "main", bare); sh("git", "clone", "-q", bare, home)
    for k, v in (("user.name", "Vineet"), ("user.email", "v@example.org")): sh("git", "config", k, v, cwd=home)
    (home / "README.md").write_text("x"); sh("git", "add", ".", cwd=home); sh("git", "commit", "-qm", "x", cwd=home); sh("git", "push", "-q", "origin", "HEAD:main", cwd=home)
    real = cloud.git; monkeypatch.setattr(cloud, "git", lambda *a, cwd=None, binary=False: real(*a, cwd=home if cwd == core.ROOT else cwd, binary=binary))
    fired = []; monkeypatch.setattr(cloud, "fire", lambda j: fired.append(j) or "https://claude.ai/code/session_x")
    return bare, fired


def play_cloud(bare, jid, where, record=True, render=True, size=(540, 960)):
    """Does what CLAUDE.md asks of Claude in the cloud, with tones for voices and a plain picture for the film."""
    cl = where / jid; sh("git", "clone", "-q", bare, cl); sh("git", "checkout", "-q", "-B", f"claude/{jid}", f"origin/job/{jid}", cwd=cl); w = cl / "work" / jid
    job = json.loads((w / "job.json").read_text())
    if record:
        left = json.loads(sh("python3", w / "mix.py", "todo", w)) if "all lines" not in sh("python3", w / "mix.py", "todo", w) else []
        for x in left: tone(w / "voice" / f"line{x['line']}.mp3", 1.1)
        print(sh("python3", w / "mix.py", "build", w))
    if render:
        job = json.loads((w / "job.json").read_text()); (w / "out").mkdir(exist_ok=True)
        sh("ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c=blue:s={size[0]}x{size[1]}:d={job['duration']}:r=24", "-i", w / "audio.m4a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", w / "out/video.mp4")
        (w / "out/result.json").write_text('{"ok":true,"summary":"s"}')
    else: (w / "out").mkdir(exist_ok=True); (w / "out/result.json").write_text('{"ok":false,"error":"the contact sheet showed a cropped face"}')
    sh("git", "add", "-f", f"work/{jid}", cwd=cl); sh("git", "-c", "user.name=V", "-c", "user.email=v@e", "commit", "-qm", "r", cwd=cl); sh("git", "push", "-q", "-f", "origin", f"claude/{jid}", cwd=cl)
    return job


def test_claude_in_the_cloud_records_the_voice(env, monkeypatch):
    tmp, sent = env; fake_brain(monkeypatch); calls = fake_eleven(monkeypatch, tmp)
    (core.DATA / "config.yaml").write_text("voice: {by: cloud}\nvideo: {width: 540, height: 960, fps: 24}\n")
    core.save_secrets(elevenlabs=None); assert core.studio()  # no key needed when the cloud records the voice
    bare, fired = git_world(tmp, monkeypatch); monkeypatch.setattr(pl, "wants_ideas", lambda c: False)
    i = pl.add_idea(core.channels()["kartoon_kannadiga"], IDEA); assert bot.on_button(f"idea:yes:{i}").startswith("On it")
    st = lambda: core.one("SELECT * FROM videos WHERE id=1")
    assert "⏳ Script" in sent[-1][1]["text"] and core.kv("progress:1")  # the progress message starts at once
    for want in ("voice", "submit", "cloud"): pl.work_once(); assert st()["state"] == want, st()["error"]
    assert not calls  # nothing went to ElevenLabs from this machine
    edits = [k for m, k in sent if m == "editMessageText"]
    assert "Claude in the cloud is recording it" in edits[-1]["text"] and "https://claude.ai/code/session_x" in edits[-1]["text"]

    # first cloud run: voice recorded, but the film failed. The voice comes back and is not recorded again.
    job = play_cloud(bare, fired[0], tmp / "c1", render=False)
    assert job["voice"]["by"] == "cloud" and job["voice"]["to_record"] == [0, 1] and job["voice"]["lines"][1]["voice_id"] == "v1" and "connector" in job["voice"]["how"]
    pl.work_once(); assert st()["state"] == "submit" and st()["tries"] == 1, st()["error"]
    assert core.used("kartoon_kannadiga", "voice") == sum(len(s["narration"]) for s in SCRIPT["scenes"])
    assert (core.vdir(1) / "timing.json").exists() and mix.recorded(core.vdir(1), 1, voice.lines(core.channels()["kartoon_kannadiga"], SCRIPT)[1]["want"])
    assert "⚠️ Drawing: try 1 of 3 failed" in progress.text(st()) and "cropped face" in progress.text(st())
    assert pl.retry(1) and st()["next_try"] == 0  # "Try now" skips the wait

    pl.work_once(); assert st()["state"] == "cloud"
    job2 = play_cloud(bare, fired[1], tmp / "c2", record=False)
    assert "voice" not in job2 and job2["scenes"][1]["start"] > 0  # the second job only draws: the voice was already done
    pl.work_once(); assert st()["state"] == "deliver", st()["error"]
    assert core.used("kartoon_kannadiga", "voice") == sum(len(s["narration"]) for s in SCRIPT["scenes"])  # counted once
    pl.work_once(); assert st()["state"] == "review" and "👉 Your OK" in progress.text(st())


def test_stopped_video_resumes_and_shows_on_the_setup_page(env, monkeypatch):
    tmp, sent = env
    i = core.q("INSERT INTO ideas(channel,title,body,status) VALUES(?,?,?,?)", "kartoon_kannadiga", "t", json.dumps(IDEA), "yes")
    core.q("INSERT INTO videos(idea,channel,title,state,script,error,session,created) VALUES(?,?,?,?,?,?,?,?)", i, "kartoon_kannadiga", "Peta", "failed", json.dumps(SCRIPT),
           "voice|line0.mp3 (0 bytes) can't be read as audio", None, time.time())
    rows = progress.made(); assert rows[0]["can_retry"] and rows[0]["steps"][1]["status"] == "failed" and "0 bytes" in rows[0]["error"]
    assert "⛔ Voice: stopped after 3 tries" in progress.text(core.one("SELECT * FROM videos")) and "Try again picks up" in progress.text(core.one("SELECT * FROM videos"))
    assert bot.on_button("vid:retry:1") == "Trying again" and core.one("SELECT state FROM videos")["state"] == "voice"
    assert bot.on_button("vid:retry:1") == "Already handled"
    bot.on_message({"text": "/video 1", "chat": {}}); assert "🎬" in sent[-1][1]["text"] and "⏳ Voice" in sent[-1][1]["text"]
    assert pl.drop(1) and core.one("SELECT state FROM videos")["state"] == "dropped"
