"""One line -> ideas with a style each -> pick -> job in that style -> approval -> scheduled."""
import json, subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
from reelagents import bot, brain, cloud, core, own, pipeline as pl, styles, telegram as tg
from tests.test_flow import IDEA, ROOT, SCRIPT, env, make_ready  # noqa: F401

THREE = [{**IDEA, "title": f"Idea {n}", "style": s, "style_why": "fits"} for n, s in enumerate(("cutout", "newspaper", "pixel"), 1)]


def ready(monkeypatch):
    monkeypatch.setattr(brain, "ask", lambda p, schema, web=False: {"ideas": json.loads(json.dumps(THREE))}); monkeypatch.setattr(bot, "background", lambda f, *a, cid=None: f(*a))
    monkeypatch.setattr(core, "now", lambda: datetime(2026, 12, 25, 12, 0, tzinfo=ZoneInfo("Asia/Kolkata")))


def test_line_to_ideas_to_choice(env, monkeypatch):
    _, sent = env; ready(monkeypatch); routed = []; monkeypatch.setattr(bot, "free_text", lambda t, th: routed.append(t))
    say = lambda t: bot.on_message({"text": t, "chat": {}}); vids = lambda: [(v["title"], v["style"]) for v in core.q("SELECT * FROM videos ORDER BY id")]
    say("/make why Mysore Pak is called that"); assert "1. <b>Idea 1" in sent[1][1]["text"] and "Paper Cutout Puppet" in sent[1][1]["text"] and not vids()
    say("2 days ago I had a thought"); say("4 in clay"); assert len(routed) == 2 and not vids()  # neither is a choice
    say("2 in stop motion clay"); assert vids() == [("Idea 2", "clay")]
    say("2"); assert "already handled" in sent[-1][1]["text"] and len(vids()) == 1
    say("1 in watercolour storybook style"); assert vids()[-1] == ("Idea 1", "watercolour storybook")
    bot.on_button("idea:style:3"); buttons = [b for r in sent[-1][1]["reply_markup"]["inline_keyboard"] for b in r]
    assert len(buttons) == len(styles.library()) + 1 <= 100 and all(len(b["callback_data"].encode()) <= 64 for b in buttons)
    assert bot.on_button("istyle:3:blueprint").startswith("On it") and vids()[-1] == ("Idea 3", "blueprint") and bot.on_button("istyle:3:clay") == "Already handled"


def test_new_style_and_slots(env, monkeypatch):
    _, sent = env; ready(monkeypatch); a, b = make_ready(), make_ready()
    for v in (a, b): core.set_video(v, state="review", style="cartoon3d")
    (core.vdir(a) / "film.json").write_text("{}"); assert bot.on_button(f"vstyle:{a}:pixel") == "On it"
    v = core.one("SELECT * FROM videos WHERE id=?", a); assert (v["state"], v["style"], v["rev"]) == ("submit", "pixel", 2) and not (core.vdir(a) / "film.json").exists()
    core.set_video(a, state="review"); assert bot.on_button(f"vid:ok:{a}") == "Scheduled: Fri 25 Dec, 19:00" and bot.on_button(f"vid:ok:{b}") == "Scheduled: Sun 27 Dec, 19:00"
    # approving with another time keeps the words of the video
    monkeypatch.setattr(brain, "plan_post", lambda t, c, before=None: {"page": "", "when": "2026-12-26T20:00", "platforms": [], **{k: before[k] for k in ("title", "caption", "hashtags")}})
    core.set_video(b, state="review"); bot.on_button(f"vid:when:{b}"); bot.on_message({"text": "tomorrow 8pm", "chat": {}}); assert bot.on_button(f"own:ok:{b}") == "Scheduled: Sat 26 Dec, 20:00"
    assert len(json.loads(core.one("SELECT script FROM videos WHERE id=?", b)["script"])["scenes"]) == 2


def test_used_slot_gives_no_empty_warning(env, monkeypatch):
    _, sent = env; ready(monkeypatch); monkeypatch.setattr(tg, "video", lambda *a, **k: 1); v = make_ready(); core.set_video(v, due=core.now().replace(hour=19).timestamp()); w = make_ready(); sent.clear()
    monkeypatch.setattr(core, "now", lambda: datetime(2026, 12, 25, 19, 1, tzinfo=ZoneInfo("Asia/Kolkata"))); pl.post_once(); pl.post_once()
    assert core.one("SELECT state FROM videos WHERE id=?", w)["state"] == "ready" and not any("no video is ready" in k.get("text", "") for _, k in sent)


def test_job_carries_the_style(env, monkeypatch, tmp_path):
    r = tmp_path / "r"; r.mkdir(); monkeypatch.setattr(cloud, "repo", lambda: r); monkeypatch.setattr(cloud, "git", lambda *a, **k: "x"); monkeypatch.setattr(cloud, "fire", lambda j: "u"); d = core.vdir(1)
    for f in ("voice.mp3", "audio.m4a"): (d / f).write_bytes(b"x")
    c = core.channels()["kartoon_kannadiga"]
    for style, want, word in (("woodcut", "woodcut", "carved"), (None, "cartoon3d", "smooth"), ("watercolour", "watercolour", "watercolour")):
        cloud.submit({"channel": c["id"], "id": 1, "rev": 1, "notes": "", "style": style}, c, SCRIPT, [], 5, d); j = json.loads(next(r.glob("work/*/job.json")).read_text()); assert j["style"] == want and word in j["style_guide"]


def test_own_look_renders(tmp_path):
    """A film.js in a 2D style goes through the real renderer."""
    w = tmp_path / "work/x-1-r1"; w.mkdir(parents=True); subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=d=1", w / "voice.mp3"], check=True); subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", w / "voice.mp3", w / "audio.m4a"], check=True)
    (w / "job.json").write_text(json.dumps({"id": "x-1-r1", "title": "t", "size": {"width": 270, "height": 480}, "fps": 24, "duration": 1, "style": "stick", "notes": "", "channel": {"name": "n", "cast": {"a": {}}, "accent": "#ffd23f"}, "scenes": [{"speaker": "a", "narration": "hi", "visual": "x", "start": 0, "end": 1, "words": []}]}))
    (w / "film.js").write_text("export async function create({W,H}){const c=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d');return{renderAt(t){g.fillStyle='#00ff00';g.fillRect(0,0,W,H);g.fillStyle='#000';g.fillRect(t*50,50,20,20);return c}}}")
    r = subprocess.run(["node", ROOT / "studio/render.mjs", w], capture_output=True, text=True); assert r.returncode == 0, r.stderr
    px = subprocess.run(["ffmpeg", "-v", "error", "-i", w / "out/video.mp4", "-frames:v", "1", "-vf", "crop=10:10:200:300,scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout; assert px[1] > 200 and px[0] < 60
