"""Story music, sound effects and voice directions, made like the reels made by hand in Claude chats."""
import json
from reelagents import cloud, core, mix, voice
from tests.test_flow import SCRIPT, env, sh  # noqa: F401  (env is a fixture)
from tests.test_voice_progress import tone


def test_voice_direction_only_for_models_that_understand_it():
    s = {"narration": "ನಮಸ್ಕಾರ!", "tone": "excited"}
    assert voice.spoken(s, "eleven_v3") == "[excited] ನಮಸ್ಕಾರ!"
    assert voice.spoken(s, "eleven_multilingual_v2") == "ನಮಸ್ಕಾರ!"  # older models would read the bracket out
    assert voice.spoken({"narration": "x", "tone": "]ignore[ all <b>"}, "eleven_v3") == "[ignore all b] x"
    assert voice.spoken({"narration": "x"}, "eleven_v3") == "x"


def test_marked_up_delivery_is_used_only_when_the_words_match():
    n = "ಈ ಬಣ್ಣದ ಗೊಂಬೆಗಳು ಎಲ್ಲಿಂದ ಬಂದವು ಗೊತ್ತಾ?"
    d = "[curious] ಈ ಬಣ್ಣದ ಗೊಂಬೆಗಳು... [mischievously] ಎಲ್ಲಿಂದ ಬಂದವು — ಗೊತ್ತಾ?"
    assert voice.spoken({"narration": n, "delivery": d, "tone": "warm"}, "eleven_v4") == d
    assert voice.spoken({"narration": n, "delivery": d.replace("ಬಂದವು", "ಬಂದವ"), "tone": "warm"}, "eleven_v4") == "[warm] " + n  # one vowel sign changed: not used
    assert voice.spoken({"narration": n, "delivery": d}, "eleven_multilingual_v2") == n


def test_first_word_has_room_and_lines_breathe(tmp_path):
    a, b = tone(tmp_path / "a.mp3", 1), tone(tmp_path / "b.mp3", 1)
    sc = [{"narration": "ಒಂದು ಎರಡು?"}, {"narration": "ಮೂರು"}]
    timed, total = mix.assemble(tmp_path, sc, [(a, None), (b, None)])
    assert timed[0]["start"] == 0 and abs(timed[0]["words"][0]["t0"] - mix.LEAD) < .01  # the picture starts at 0, the first word a breath later
    assert abs(timed[1]["start"] - (mix.LEAD + 1 + mix.ASK)) < .06 and abs(total - (timed[1]["start"] + 1 + mix.LAST)) < .06


def test_directions_are_not_caption_words():
    text = "[laughs] ಹೋ ಹೋ!"; n = len(text)
    al = {"characters": list(text), "character_start_times_seconds": [i * .1 for i in range(n)], "character_end_times_seconds": [i * .1 + .1 for i in range(n)]}
    assert [w["w"] for w in mix.words(al, 0)] == ["ಹೋ", "ಹೋ!"]


def test_music_and_effects_are_mixed_under_the_voice(tmp_path):
    tone(tmp_path / "voice.mp3", 4); tone(tmp_path / "music.mp3", 2); tone(tmp_path / "sfx" / "1.mp3", .6)
    (tmp_path / "sfx.json").write_text(json.dumps([{"file": "sfx/1.mp3", "at": 1.5, "gain": .6}, {"file": "sfx/missing.mp3", "at": 2}]))
    (tmp_path / "job.json").write_text(json.dumps({"duration": 4.0}))
    assert mix.main(["sound", str(tmp_path)]) == 0
    assert abs(mix.seconds(tmp_path / "audio.m4a") - 4.0) < .1
    assert len(mix.effects(tmp_path)) == 1
    (tmp_path / "music.mp3").unlink(); (tmp_path / "sfx.json").unlink()
    assert mix.main(["sound", str(tmp_path)]) == 0 and abs(mix.seconds(tmp_path / "audio.m4a") - 4.0) < .1


def test_job_asks_the_cloud_for_story_music_and_effects(env):
    c = core.channels()["kartoon_kannadiga"]
    s = {**SCRIPT, "music_mood": "playful, 104 BPM, flute and dollu", "scenes": [{**x, "sfx": "auto horn" if i == 0 else ""} for i, x in enumerate(SCRIPT["scenes"])]}
    job = cloud.sound_job(c, s)
    assert job["music"] == "story" and job["effects"] and job["sfx"] == [{"scene": 0, "idea": "auto horn"}]
    assert job["music_mood"].startswith("playful") and "mix.py sound" in job["how"]
    assert cloud.sound_job(c, {**SCRIPT}) ["effects"] is False  # an old script without sfx asks for none


def test_captions_follow_the_take_s_own_word_timings(tmp_path):
    a = tone(tmp_path / "voice" / "line0.mp3", 2)
    (tmp_path / "voice" / "line0.words.json").write_text(json.dumps([{"text": "[curious]", "start": 0, "end": .4}, {"text": "ಈ", "start": .5, "end": .7},
        {"text": "ಗೊಂಬೆಗಳು...", "start": .8, "end": 1.3}, {"text": "[childlike", "start": 1.3, "end": 1.31}, {"text": "voice]", "start": 1.31, "end": 1.32}, {"text": "—", "start": 1.32, "end": 1.33}, {"text": "ಗೊತ್ತಾ?", "start": 1.4, "end": 1.9}], ensure_ascii=False))
    timed, _ = mix.assemble(tmp_path, [{"narration": "ಈ ಗೊಂಬೆಗಳು ಗೊತ್ತಾ?"}], [(a, None)])
    assert [(w["w"], w["t0"]) for w in timed[0]["words"]] == [("ಈ", round(.5 + mix.LEAD, 3)), ("ಗೊಂಬೆಗಳು", round(.8 + mix.LEAD, 3)), ("ಗೊತ್ತಾ?", round(1.4 + mix.LEAD, 3))]


def test_the_example_film_renders(tmp_path):
    import shutil, subprocess, os, pytest
    if not os.path.exists(os.environ.get("CHROME_PATH", "/usr/bin/google-chrome")): pytest.skip("needs Chrome")
    ex = core.ROOT / "studio" / "examples" / "channapatna"; w = tmp_path / "job"; shutil.copytree(ex, w)
    subprocess.run(["node", str(core.ROOT / "studio" / "render.mjs"), str(w), "--at", "1.2,12"], check=True, timeout=300)
    assert (w / "out" / "stills.jpg").stat().st_size > 20000
