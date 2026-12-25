"""ElevenLabs voice and music, mixed on the Pi. The key never leaves the Pi."""
import base64, json, subprocess
import requests
from . import core

API = "https://api.elevenlabs.io/v1"


class Budget(Exception):
    pass


def _post(path, body, **kw):
    r = requests.post(API + path, json=body, headers={"xi-api-key": core.secrets()["elevenlabs"]}, timeout=300, **kw)
    if not r.ok: raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:300]}")
    return r


def ff(*a):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], capture_output=True, text=True)
    if r.returncode: raise RuntimeError("ffmpeg: " + r.stderr[-400:])


def seconds(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, check=True).stdout)


def words(al, offset):
    out, cur, a, b = [], "", 0, 0
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur: out.append((cur, a, b))
            cur = ""
        else:
            if not cur: a = s
            cur += ch; b = e
    if cur: out.append((cur, a, b))
    return [{"w": w, "t0": round(s + offset, 3), "t1": round(e + offset, 3)} for w, s, e in out]


def speak(c, script, d):
    """Voice every scene. Returns scenes with exact times, and writes voice.mp3 and audio.m4a in d."""
    cfg = core.config()["voice"]
    total = sum(len(s["narration"]) for s in script["scenes"])
    parts, scenes, t = [], [], 0.0
    for i, s in enumerate(script["scenes"]):
        voice = c["cast"][s["speaker"]].get("voice")
        if not voice: raise Budget(f"No ElevenLabs voice is set for {s['speaker']}. Send: set {s['speaker']}'s voice to <voice id>")
        mp3, meta = d / f"line{i}.mp3", d / f"line{i}.json"
        want = {"text": s["narration"], "voice": voice, "model": cfg["model"]}
        if not (mp3.exists() and meta.exists() and json.loads(meta.read_text())["want"] == want):  # a retry never pays twice
            if core.used(c["id"], "voice") + len(s["narration"]) > c.get("voice_chars_per_month", 30000):
                raise Budget(f"This month's voice limit ({c.get('voice_chars_per_month', 30000)} characters) is reached")
            body = {"text": s["narration"], "model_id": cfg["model"]}
            if c.get("language_code"): body["language_code"] = c["language_code"]
            r = _post(f"/text-to-speech/{voice}/with-timestamps", body).json()
            core.use(c["id"], "voice", len(s["narration"]))
            mp3.write_bytes(base64.b64decode(r["audio_base64"])); meta.write_text(json.dumps({"want": want, "al": r["alignment"]}))
        dur = seconds(mp3) + (0.55 if i == len(script["scenes"]) - 1 else 0.22)
        wav = d / f"line{i}.wav"; ff("-i", mp3, "-af", "apad", "-t", f"{dur:.3f}", "-ar", 48000, "-ac", 1, wav)
        al = json.loads(meta.read_text())["al"]
        scenes.append({**s, "start": round(t, 3), "end": round(t + dur, 3), "words": words(al, t) if al else []}); parts.append(wav); t += dur
    if t > 89: raise ValueError(f"the voice-over is {t:.0f} s, longer than a reel allows")
    (d / "parts.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    ff("-f", "concat", "-safe", 0, "-i", d / "parts.txt", "-c:a", "libmp3lame", "-b:a", "160k", d / "voice.mp3")
    m = music(c, core.config()["voice"]["music_model"])
    tail = "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000"
    if m:
        ff("-i", d / "voice.mp3", "-stream_loop", -1, "-i", m, "-filter_complex",
           f"[0:a]asplit[v][k];[1:a]volume=0.22,atrim=0:{t:.3f},afade=t=out:st={max(0, t - 1.2):.2f}:d=1.2[m];[m][k]sidechaincompress=threshold=0.04:ratio=6:release=350[d];[v][d]amix=inputs=2:duration=first:normalize=0,{tail}",
           "-t", f"{t:.3f}", "-ac", 2, "-c:a", "aac", "-b:a", "192k", d / "audio.m4a")
    else:
        ff("-i", d / "voice.mp3", "-af", tail, "-ac", 2, "-c:a", "aac", "-b:a", "192k", d / "audio.m4a")
    return scenes, round(t, 3), total


def music(c, model):
    """Three music beds per page, made once and used in turn. Drop your own mp3 files in the folder to replace them."""
    folder = core.DATA / "music" / c["id"]; folder.mkdir(parents=True, exist_ok=True)
    have = sorted(folder.glob("*.mp3"))
    if len(have) < 3 and c.get("music") and core.kv("music_off") != core.now().strftime("%Y-%m-%d"):
        try:
            r = _post("/music", {"prompt": c["music"], "music_length_ms": 60000, "model_id": model, "force_instrumental": True})
            f = folder / f"bed{len(have) + 1}.mp3"; f.write_bytes(r.content); return f
        except Exception as e:  # music is optional: carry on without it and try again tomorrow
            core.log("music skipped:", e); core.set_kv("music_off", core.now().strftime("%Y-%m-%d"))
    if not have: return None
    n = core.kv("music_turn", 0); core.set_kv("music_turn", n + 1)
    return have[n % len(have)]
