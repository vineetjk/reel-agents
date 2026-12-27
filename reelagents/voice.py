"""ElevenLabs voice and music. Either this machine records the voice with your ElevenLabs key (voice.by: pi),
or Claude in the cloud records it with your ElevenLabs connector (voice.by: cloud). The mixing is the same: see mix.py."""
import base64, json, re, unicodedata
import requests
from . import core, mix

API = "https://api.elevenlabs.io/v1"
BadAudio = mix.BadAudio


class Budget(Exception):
    pass


def by():
    """Who records the voice: "cloud" (the ElevenLabs connector in your Claude routine) or "pi" (this machine, with the key)."""
    return "pi" if str(core.config()["voice"].get("by", "cloud")).lower() == "pi" else "cloud"


def _post(path, body, **kw):
    r = requests.post(API + path, json=body, headers={"xi-api-key": core.secrets()["elevenlabs"]}, timeout=300, **kw)
    if not r.ok: raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:300]}")
    return r


ff, seconds, words = mix.ff, mix.seconds, mix.words


def lines(c, script):
    """One entry per scene: what to say, in which voice. `want` is what a recording must match to be used again."""
    cfg, out = core.config()["voice"], []
    for i, s in enumerate(script["scenes"]):
        if s["speaker"] not in c["cast"]:
            raise ValueError(f"this script was written for {s['speaker']}, who is no longer one of the page's characters ({', '.join(c['cast'])}). Tap Change words to write it again for them.")
        voice = c["cast"][s["speaker"]].get("voice")
        if not voice: raise Budget(f"No ElevenLabs voice is set for {s['speaker']}. Send: set {s['speaker']}'s voice to <voice id>")
        text = spoken(s, cfg["model"])
        want = {"text": text, "voice": voice, "model": cfg["model"], **({"language_code": c["language_code"]} if c.get("language_code") else {})}
        out.append({"line": i, "speaker": s["speaker"], "voice_id": voice, "text": text, "want": want})
    return out


TAGS = ("eleven_v3", "eleven_v4")  # models that act on voice directions like [excited] instead of reading them out


def bare(text):
    """The words alone: voice directions in square brackets and punctuation taken out, for comparing a delivery with the approved narration."""
    t = re.sub(r"\[[^\]]*\]", " ", str(text))
    return "".join(ch if unicodedata.category(ch)[0] in "LMN" or ch in "\u200c\u200d" else " " for ch in t).split()


def spoken(scene, model):
    """What the voice model is given. On a model that acts on voice directions: the script's marked-up delivery when its words are exactly
    the approved narration's, else the narration with the line's tone in front. Other models get the plain narration."""
    if not str(model).startswith(TAGS): return scene["narration"]
    dl = re.sub(r"\s+", " ", str(scene.get("delivery") or "")).strip()
    if dl and len(dl) < 3 * len(scene["narration"]) + 200 and bare(dl) == bare(scene["narration"]): return dl
    tone = re.sub(r"[^A-Za-z ,'-]", "", str(scene.get("tone") or "")).strip()[:30]
    return f"[{tone}] {scene['narration']}" if tone else scene["narration"]


def _budget(c, chars):
    cap = c.get("voice_chars_per_month", 30000)
    if core.used(c["id"], "voice") + chars > cap: raise Budget(f"This month's voice limit ({cap} characters) is reached")


def todo(c, script, d):
    """The lines that still need a recording. A line recorded before with the same words and voice is never paid for twice."""
    return [x for x in lines(c, script) if not mix.recorded(d, x["line"], x["want"])]


def speak(c, script, d):
    """This machine records every scene with the key. Returns scenes with exact times, and writes voice.mp3 and audio.m4a in d."""
    al = {}
    for x in lines(c, script):
        i, mp3 = x["line"], mix.line_file(d, x["line"]); meta = mp3.with_suffix(".json")
        if mix.recorded(d, i, x["want"]): al[i] = json.loads(meta.read_text()).get("al") if meta.exists() else None; continue
        mp3.unlink(missing_ok=True); meta.unlink(missing_ok=True)  # a broken or outdated recording is made again, not reused
        _budget(c, len(x["text"]))
        body = {"text": x["text"], "model_id": x["want"]["model"]}
        if x["want"].get("language_code"): body["language_code"] = x["want"]["language_code"]
        r = _post(f"/text-to-speech/{x['voice_id']}/with-timestamps", body).json()
        core.use(c["id"], "voice", len(x["text"]))
        audio = base64.b64decode(r.get("audio_base64") or "")
        mp3.parent.mkdir(parents=True, exist_ok=True); tmp = mp3.with_suffix(".tmp.mp3"); tmp.write_bytes(audio)
        try: mix.seconds(tmp)
        except BadAudio as e:
            tmp.unlink(missing_ok=True)
            raise BadAudio(f"ElevenLabs answered for line {i + 1} ({x['speaker']}), but the sound it sent can't be used: {e}. "
                           f"Check the voice ID and model ({x['want']['model']}) in ElevenLabs.") from None
        tmp.replace(mp3); meta.write_text(json.dumps({"want": x["want"], "al": r.get("alignment")}, ensure_ascii=False)); al[i] = r.get("alignment")
    return finish(c, script, d, al)


def finish(c, script, d, al=None):
    """Mixes recorded lines (from either place) with the page's music bed."""
    al = al or {}
    use = [(mix.line_file(d, i), al.get(i)) for i in range(len(script["scenes"]))]
    scenes, total = mix.assemble(d, script["scenes"], use, music(c, core.config()["voice"]["music_model"]))
    return scenes, total, sum(len(s["narration"]) for s in script["scenes"])


def plan_cloud(c, script, d):
    """Before a job goes to the cloud: every speaker has a voice and this month's limit has room for the lines still to record."""
    left = todo(c, script, d); _budget(c, sum(len(x["text"]) for x in left)); return left


def music(c, model):
    """Three music beds per page, made once and used in turn. Drop your own mp3 files in the folder to replace them."""
    folder = core.DATA / "music" / c["id"]; folder.mkdir(parents=True, exist_ok=True)
    have = sorted(folder.glob("*.mp3"))
    if len(have) < 3 and c.get("music") and core.secrets().get("elevenlabs") and core.kv("music_off") != core.now().strftime("%Y-%m-%d"):
        try:
            r = _post("/music", {"prompt": c["music"], "music_length_ms": 60000, "model_id": model, "force_instrumental": True})
            f = folder / f"bed{len(have) + 1}.mp3"; f.write_bytes(r.content); mix.seconds(f); return f
        except Exception as e:  # music is optional: carry on without it and try again tomorrow
            core.log("music skipped:", e); core.set_kv("music_off", core.now().strftime("%Y-%m-%d"))
            if "f" in locals(): f.unlink(missing_ok=True)
    if not have: return None
    n = core.kv("music_turn", 0); core.set_kv("music_turn", n + 1)
    return have[n % len(have)]
