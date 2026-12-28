"""Instagram refused a finished reel with ProcessingFailedError: the file it gets, what happens after that answer, and what the owner is told."""
import json, time
import pytest
from reelagents import bot, core, pipeline as pl, publish
from tests.test_flow import R, SCRIPT, env  # noqa: F401
from tests.test_own import arrive, clip, planner

ACC = {"id": "I", "token": "t"}
NO = {"debug_info": {"retriable": False, "type": "ProcessingFailedError", "message": "Request processing failed"}}


def test_copy_follows_instagrams_rules(env):
    f = core.vdir(1) / "video.mp4"; clip(f, secs=4, fps=24, codec=("-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"))
    assert b"elst" in f.read_bytes()
    out = publish.instagram_copy(f); b = out.read_bytes(); st = {s["codec_type"]: s for s in core.probe(out)["streams"]}
    assert out != f and b"elst" not in b and b.find(b"moov") < b.find(b"mdat")
    assert int(st["audio"]["bit_rate"]) <= 135_000 and st["video"]["codec_name"] == "h264" and abs(float(st["video"]["duration"]) - 4) < .1
    (core.vdir(2) / "video.mp4").write_bytes(b"1234"); assert publish.instagram_copy(core.vdir(2) / "video.mp4").name == "video.mp4"  # can't be read: send it as it is


@pytest.fixture
def meta(env, monkeypatch):
    f = core.vdir(1) / "video.mp4"; f.write_bytes(b"1234"); log = []; plan = {"push": [], "status": []}
    def post(url, **k):
        what = "container" if url.endswith("/media") else "push" if "rupload" in url else "publish"; log.append(what)
        if what == "push": return plan["push"].pop(0) if plan["push"] else R({"success": True})
        return R({"id": "M" if what == "container" else "P"})
    monkeypatch.setattr(publish.requests, "post", post); monkeypatch.setattr(publish.time, "sleep", lambda s: None)
    monkeypatch.setattr(publish.requests, "get", lambda url, **k: R({"permalink": "link", "status_code": plan["status"].pop(0) if plan["status"] else "IN_PROGRESS"}))
    return f, log, plan, lambda: publish.instagram(ACC, f, "cap", {}, SCRIPT)


def test_refused_upload_that_finishes_anyway(meta):
    f, log, plan, go = meta; plan.update(push=[R(NO, 400)], status=["IN_PROGRESS", "FINISHED", "FINISHED"])
    assert go() == ("P", "link") and log == ["container", "push", "publish"]


def test_refused_once_then_accepted(meta):
    f, log, plan, go = meta; plan.update(push=[R(NO, 400), R({"success": True})], status=["IN_PROGRESS"] * 6 + ["FINISHED"])
    assert go() == ("P", "link") and log == ["container", "push", "push", "publish"]


def test_refused_for_good_is_never_published(meta):
    f, log, plan, go = meta; plan.update(push=[R(NO, 400), R(NO, 400)])
    with pytest.raises(RuntimeError, match="refused the video file"): go()
    assert "publish" not in log
    log.clear(); bad = {"debug_info": {**NO["debug_info"], "message": "unauthorized user request"}}; plan.update(push=[R(bad, 400)])
    with pytest.raises(RuntimeError, match="unauthorized"): go()
    assert log == ["container", "push"]


def failing(env, monkeypatch):
    tmp, sent = env; planner(monkeypatch); core.save_account("kartoon_kannadiga", "instagram", ACC); arrive(tmp, "x")
    core.set_video(1, state="ready", due=time.time() - 5, only=json.dumps(["instagram"])); n = []
    def bad(*a): n.append(1); raise RuntimeError("400: Request processing failed")
    monkeypatch.setattr(pl, "last_slot", lambda c, now: None); monkeypatch.setattr(publish, "SEND", {"instagram": bad}); return sent, n
post = lambda: core.one("SELECT * FROM posts")["status"]
state = lambda: core.one("SELECT state FROM videos")["state"]


def test_owner_is_told_at_once_and_failed_is_not_posted(env, monkeypatch):
    sent, n = failing(env, monkeypatch); told = lambda: [k["text"] for m, k in sent if "#1" in k.get("text", "") and "instagram" in k["text"] and "⚠️" in k["text"]]
    pl.post_once(); assert "didn't go out on instagram yet" in told()[-1] and "processing failed" in told()[-1] and len(told()) == 1
    assert "not on instagram yet" in bot.queue()
    for _ in range(3): core.q("UPDATE posts SET next_try=0"); pl.post_once()
    assert len(n) == 4 and len(told()) == 2 and "could not be posted" in told()[-1]
    assert post() == "failed" and state() == "posting" and "not on instagram yet" in bot.queue()
    assert bot.on_button("post:retry:1:instagram") == "Posting again"; monkeypatch.setattr(publish, "SEND", {"instagram": lambda *a: ("1", "u")})
    pl.post_once(); assert post() == "sent" and state() == "posted"


@pytest.mark.parametrize("act,status", [("sent", "sent"), ("skip", "skipped")])
def test_posted_by_hand_between_tries_is_not_posted_twice(env, monkeypatch, act, status):
    sent, n = failing(env, monkeypatch); pl.post_once()
    bot.on_button(f"post:{act}:1:instagram"); assert post() == status and state() == "posted"
    core.q("UPDATE posts SET next_try=0"); pl.post_once(); assert len(n) == 1
