"""A remake in another style keeps the earlier versions, and the owner picks which one is posted, in Telegram or on the Schedule screen, without a new render."""
import json, os, subprocess, time
from reelagents import bot, cloud, core, own, pipeline as pl, progress, versions
from tests.test_flow import IDEA, SCRIPT, env  # noqa: F401  (env is a fixture)


def clip(path, color):
    tmp = path.with_name("new.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:size=360x640:rate=30:d=2", "-f", "lavfi", "-i", "sine=d=2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(tmp)], check=True)
    tmp.replace(path)  # the way cloud.collect lands a new render: a new file in place of the old one
    return path.read_bytes()


def made_video(state="review"):
    idea = core.q("INSERT INTO ideas(channel,title,body,status,created) VALUES('kartoon_kannadiga','Peta',?,'yes',0)", json.dumps(IDEA))
    return core.q("INSERT INTO videos(idea,channel,title,state,style,script,created) VALUES(?,'kartoon_kannadiga','Peta',?,'cartoon3d',?,0)", idea, state, json.dumps(SCRIPT, ensure_ascii=False))


def come_back(vid):
    """What the pipeline does when Claude's render of a remake passes the checks."""
    v = core.one("SELECT * FROM videos WHERE id=?", vid); versions.save(v); core.set_video(vid, state="review")


def test_remake_keeps_the_old_look_and_picking_it_renders_nothing(env, monkeypatch):
    _, sent = env
    monkeypatch.setattr(cloud, "fire", lambda j: (_ for _ in ()).throw(AssertionError("picking must not render")))
    vid = made_video(); d = core.vdir(vid)
    first = clip(d / "video.mp4", "red"); (d / "still.jpg").write_bytes(b"old card picture"); (d / "preview.mp4").write_bytes(b"old small copy")
    (d / "film.js").write_text("// the 3D film")
    # "New style" from the review card: the video made so far becomes version 1 before the remake starts
    assert bot.restyle(vid, "pixel") == "On it"
    v = core.one("SELECT * FROM videos WHERE id=?", vid); assert v["state"] == "submit" and v["style"] == "pixel" and v["version"] == 1
    assert (versions.folder(vid) / "1/film.js").read_text() == "// the 3D film" and not (d / "film.js").exists()
    assert "The 1 version made so far stays" in sent[-1][1]["text"]
    versions.adopt(v, words=False); assert len(versions.all_of(vid)) == 1  # the pipeline's own check before submitting adds no second copy
    second = clip(d / "video.mp4", "blue"); come_back(vid)
    v = core.one("SELECT * FROM videos WHERE id=?", vid)
    kept = versions.listing(v); assert [(x["n"], x["style"], x["current"]) for x in kept] == [(1, "3D Cartoon", False), (2, "Pixel Art", True)]
    assert not (d / "preview.mp4").exists() and (d / "still.jpg").read_bytes() != b"old card picture"  # the card picture is the new version's
    assert os.path.samefile(versions.folder(vid) / "2/video.mp4", d / "video.mp4")  # the picked version costs no extra space
    # the review card offers every version; Use 1 brings the first look back as the video that goes out
    pl.show_review(v); card = sent[-1][1]
    assert sent[-1][0] == "sendVideo" and "Version 2 of 2: Pixel Art" in card["caption"] and any(b["callback_data"] == f"ver:list:{vid}" for r in card["reply_markup"]["inline_keyboard"] for b in r)
    bot.show_versions(vid)
    assert sent[-2][0] == "sendMediaGroup" and "✅ <b>2. Pixel Art</b>" in sent[-1][1]["text"] and "no credits" in sent[-1][1]["text"]
    assert [b["callback_data"] for b in sent[-1][1]["reply_markup"]["inline_keyboard"][0]] == [f"ver:use:{vid}:1", f"ver:see:{vid}:1"]
    assert bot.on_button(f"ver:use:{vid}:1") == "Using version 1"
    v = core.one("SELECT * FROM videos WHERE id=?", vid)
    assert (d / "video.mp4").read_bytes() == first and v["version"] == 1 and v["style"] == "cartoon3d" and v["state"] == "review" and (d / "film.js").read_text() == "// the 3D film"
    assert sent[-1][0] == "sendVideo" or sent[-2][0] == "sendVideo"  # the card to approve comes again, with version 1
    assert bot.on_button(f"ver:use:{vid}:1") == "Version 1 is already the one"
    # approve it: the picked version is what gets posted, and it can still be switched while scheduled
    assert bot.on_button(f"vid:ok:{vid}").startswith("Scheduled")
    row = next(x for x in own.web_list() if x["id"] == vid)
    assert row["version"] == 1 and row["can_pick"] and [x["n"] for x in row["versions"]] == [1, 2] and row["versions"][0]["current"]
    own.web_version(vid, 2); assert (d / "video.mp4").read_bytes() == second and core.one("SELECT state FROM videos WHERE id=?", vid)["state"] == "ready"
    assert "now uses version 2: Pixel Art (from the setup page)" in next(m[1]["text"] for m in reversed(sent) if m[0] == "sendMessage" and "version 2" in m[1].get("text", ""))
    assert versions.file(vid, 1, "video.mp4").read_bytes() == first and versions.file(vid, 1, "../x") is None
    # once it's posting, the version can't change
    core.set_video(vid, state="posting")
    try: versions.pick(vid, 1); raise AssertionError
    except ValueError as e: assert "posting" in str(e)
    assert core.one("SELECT version FROM videos WHERE id=?", vid)["version"] == 2


def test_older_words_are_marked_and_a_week_after_posting_only_the_picked_one_stays(env):
    vid = made_video(); d = core.vdir(vid)
    clip(d / "video.mp4", "red"); v = core.one("SELECT * FROM videos WHERE id=?", vid)
    versions.adopt(v)  # "Change words": the video with the old words is kept first
    new = {**SCRIPT, "scenes": [{**s, "narration": s["narration"] + " ಹೊಸ"} for s in SCRIPT["scenes"]]}
    core.set_video(vid, script=json.dumps(new, ensure_ascii=False)); clip(d / "video.mp4", "green"); come_back(vid)
    kept = versions.listing(core.one("SELECT * FROM videos WHERE id=?", vid)); assert [x["old_words"] for x in kept] == [True, False]
    assert versions.label(kept[0]) == "1. 3D Cartoon (earlier words)"
    # progress message: the versions button and which one goes out
    v = core.one("SELECT * FROM videos WHERE id=?", vid)
    assert progress.buttons(v)["inline_keyboard"][0][0]["callback_data"] == f"ver:list:{vid}" and "Version 2 of 2" in progress.text(v)
    core.set_video(vid, state="posted", posted_at=time.time() - 3 * 86400); versions.tidy(); assert len(versions.all_of(vid)) == 2
    core.set_video(vid, posted_at=time.time() - 8 * 86400); versions.tidy()
    assert [x["n"] for x in versions.all_of(vid)] == [2] and (d / "video.mp4").exists()


def test_a_video_with_one_version_offers_no_picker(env):
    _, sent = env
    vid = made_video(); clip(core.vdir(vid) / "video.mp4", "red")
    v = core.one("SELECT * FROM videos WHERE id=?", vid)
    assert progress.buttons(v) is None and next(x for x in own.web_list() if x["id"] == vid)["versions"] == []
    bot.show_versions(vid); assert "only one version" in sent[-1][1]["text"]
