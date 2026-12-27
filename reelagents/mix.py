"""Turns recorded voice lines into the reel's soundtrack and its exact scene timing.

The Pi uses it after recording the voice itself, and every cloud job carries a copy (work/<id>/mix.py),
so Claude in the cloud can do the same after recording the lines with the ElevenLabs connector:

    python3 work/<id>/mix.py todo work/<id>    # which lines still need a recording
    python3 work/<id>/mix.py check FILE        # is this file usable audio?
    python3 work/<id>/mix.py build work/<id>   # voice.mp3, audio.m4a, timing.json, and timed scenes in job.json
    python3 work/<id>/mix.py sound work/<id>   # audio.m4a again, after music.mp3 or sfx.json changed (timing stays)

Sound effects go in work/<id>/sfx.json: [{"file": "sfx/horn.mp3", "at": 10.4, "gain": 0.7}, ...]

It needs only Python and ffmpeg, and imports nothing from the rest of the app.
"""
import json, subprocess, sys, unicodedata
from pathlib import Path

LONGEST = 89  # seconds a reel may last
LEAD = 0.35   # quiet before the first word, so it is never clipped by a player starting up or by the cut into the video
GAP, ASK, LAST = 0.26, 0.42, 0.6  # breath after a line; a longer one after a question or an exclamation, so it can land; and after the last line


def gap(text, last=False):
    return LAST if last else ASK if text.rstrip(" .…\"'”’").endswith(("?", "!")) else GAP


class BadAudio(RuntimeError):
    """A voice file that ffprobe can't read: empty, cut short, or not audio at all."""


def ff(*a):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], capture_output=True, text=True)
    if r.returncode: raise RuntimeError("ffmpeg: " + r.stderr[-400:])


def seconds(f):
    """The length of an audio file. Raises BadAudio with ffprobe's own words when the file is broken."""
    f = Path(f)
    if not f.exists(): raise BadAudio(f"{f.name} is missing")
    size = f.stat().st_size
    if size < 200: raise BadAudio(f"{f.name} has only {size} bytes, so it holds no sound")
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True)
    try:
        d = float(r.stdout.strip())
        if r.returncode == 0 and d > 0.05: return d
    except ValueError: pass
    start = f.read_bytes()[:60]
    why = (r.stderr.strip().splitlines() or ["no length found"])[-1][:200]
    if start.lstrip()[:1] in (b"{", b"<"): why += f"; it starts with text, not sound: {start.decode(errors='replace')[:60]!r}"
    raise BadAudio(f"{f.name} ({size} bytes) can't be read as audio: {why}")


def words(al, offset):
    """Word times from ElevenLabs' character alignment. Voice directions in square brackets, like [excited], are not words."""
    out, cur, a, b, tag = [], "", 0, 0, False
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch == "[": tag = True
        if tag:
            if ch == "]": tag = False
            continue
        if ch.isspace():
            if cur: out.append((cur, a, b))
            cur = ""
        else:
            if not cur: a = s
            cur += ch; b = e
    if cur: out.append((cur, a, b))
    return [{"w": w, "t0": round(s + offset, 3), "t1": round(e + offset, 3)} for w, s, e in out]


def take_words(ws, offset):
    """Word times that the ElevenLabs connector gave with a take ([{"text", "start", "end"}]), voice directions left out."""
    out, tag = [], False
    for w in ws:
        t = str(w.get("text", "")).strip()
        if not t: continue
        if t.startswith("["): tag = True
        if tag:
            if t.endswith("]"): tag = False
            continue
        if not any(unicodedata.category(c)[0] in "LMN" for c in t): continue  # a dash or ellipsis on its own
        out.append({"w": t, "t0": round(float(w["start"]) + offset, 3), "t1": round(float(w["end"]) + offset, 3)})
    return out


def spread_words(text, spoken, offset):
    """Word times when there is no alignment (a line recorded through the connector): each word gets time by its length."""
    ws = text.split()
    if not ws: return []
    n, t, out = sum(len(w) + 1 for w in ws), offset, []
    for w in ws:
        d = spoken * (len(w) + 1) / n; out.append({"w": w, "t0": round(t, 3), "t1": round(t + d * 0.92, 3)}); t += d
    return out


def assemble(d, scenes, lines, music=None):
    """lines[i] = (mp3, alignment or None). Writes voice.mp3 and audio.m4a in d; returns the scenes with start, end and words, and the length."""
    d, parts, timed, t = Path(d), [], [], 0.0
    for i, (s, (mp3, al)) in enumerate(zip(scenes, lines)):
        lead = LEAD if i == 0 else 0.0  # the first scene starts at 0 with the picture; its voice starts a breath later
        spoken = seconds(mp3); dur = lead + spoken + gap(s["narration"], i == len(scenes) - 1)
        wav = d / f"line{i}.wav"; ms = int(lead * 1000)
        ff("-i", mp3, "-af", f"afade=t=in:d=0.008,adelay={ms}|{ms},apad", "-t", f"{dur:.3f}", "-ar", 48000, "-ac", 1, wav)
        tw = Path(mp3).with_suffix(".words.json")
        try: taken = take_words(json.loads(tw.read_text()), t + lead) if tw.exists() else []
        except (ValueError, KeyError, TypeError): taken = []
        plain = s["narration"].split()
        if len(taken) == len(plain): taken = [{**w, "w": p} for w, p in zip(taken, plain)]  # timing from the take, spelling from the approved words
        ws = words(al, t + lead) if al else taken if len(taken) == len(plain) else spread_words(s["narration"], spoken, t + lead)
        timed.append({**s, "start": round(t, 3), "end": round(t + dur, 3), "words": ws}); parts.append(wav); t += dur
    if t > LONGEST: raise ValueError(f"the voice-over is {t:.0f} s, longer than a reel allows")
    (d / "parts.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    ff("-f", "concat", "-safe", 0, "-i", d / "parts.txt", "-c:a", "libmp3lame", "-b:a", "160k", d / "voice.mp3")
    soundtrack(d, t, music)
    for p in parts: p.unlink(missing_ok=True)
    (d / "parts.txt").unlink(missing_ok=True)
    return timed, round(t, 3)


def effects(d):
    """The sound effects listed in sfx.json that are usable: (file, at, gain)."""
    f = Path(d) / "sfx.json"
    if not f.exists(): return []
    out = []
    for x in json.loads(f.read_text()):
        p = Path(d) / x["file"]
        try: seconds(p)
        except BadAudio as e: print(f"skipping sound effect: {e}", file=sys.stderr); continue
        out.append((p, max(0.0, float(x.get("at", 0))), min(1.5, max(0.0, float(x.get("gain", 0.7))))))
    return out


def soundtrack(d, total, music=None):
    """audio.m4a = voice.mp3, the music under it (it ducks while someone speaks) and any sound effects, at -14 LUFS."""
    d = Path(d); fx = effects(d); ins = ["-i", d / "voice.mp3"]; chain = ["[0:a]asplit[v][k]"]; mixin = ["[v]"]
    if music:
        ins += ["-stream_loop", -1, "-i", music]
        chain += [f"[1:a]volume=0.28,atrim=0:{total:.3f},afade=t=out:st={max(0, total - 1.2):.2f}:d=1.2[m]", "[m][k]sidechaincompress=threshold=0.04:ratio=5:release=350[d]"]; mixin.append("[d]")
    else: chain[0] = "[0:a]anull[v]"
    for j, (f, at, g) in enumerate(fx):
        n = (2 if music else 1) + j
        ins += ["-i", f]; ms = int(at * 1000); chain.append(f"[{n}:a]aformat=channel_layouts=mono,volume={g:.2f},adelay={ms}|{ms}[s{j}]"); mixin.append(f"[s{j}]")
    chain.append(f"{''.join(mixin)}amix=inputs={len(mixin)}:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000")
    ff(*ins, "-filter_complex", ";".join(chain), "-t", f"{total:.3f}", "-ac", 2, "-c:a", "aac", "-b:a", "192k", d / "audio.m4a")


def sound(job_dir):
    d = Path(job_dir); job = json.loads((d / "job.json").read_text())
    if not job.get("duration"): raise BadAudio("the voice is not built yet: run build first")
    soundtrack(d, job["duration"], d / "music.mp3" if (d / "music.mp3").exists() else None)
    return job["duration"]


# ---- a cloud job: work/<id>/job.json with "voice": {"by": "cloud", "lines": [...]} ----
def line_file(job_dir, i): return Path(job_dir) / "voice" / f"line{i}.mp3"


def recorded(job_dir, i, want):
    """True when line i is on disk, readable, and was recorded from exactly these words, voice and model."""
    mp3, meta = line_file(job_dir, i), line_file(job_dir, i).with_suffix(".json")
    try: ok = json.loads(meta.read_text()).get("want") == want if meta.exists() else True
    except ValueError: ok = False
    if not (mp3.exists() and ok): return False
    try: seconds(mp3); return True
    except BadAudio: return False


def todo(job_dir):
    job = json.loads((Path(job_dir) / "job.json").read_text())
    return [x for x in job["voice"]["lines"] if not recorded(job_dir, x["line"], x["want"])]


def build(job_dir):
    d = Path(job_dir); job = json.loads((d / "job.json").read_text()); lines = job["voice"]["lines"]
    missing = [x["line"] + 1 for x in lines if not recorded(d, x["line"], x["want"])]
    if missing: raise BadAudio("these lines have no usable recording yet: " + ", ".join(map(str, missing)))
    for x in lines: line_file(d, x["line"]).with_suffix(".json").write_text(json.dumps({"want": x["want"]}, ensure_ascii=False))
    music = d / "music.mp3"
    scenes, total = assemble(d, job["scenes"], [(line_file(d, x["line"]), None) for x in lines], music if music.exists() else None)
    job["scenes"], job["duration"] = scenes, total
    (d / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=1))
    (d / "timing.json").write_text(json.dumps({"scenes": scenes, "duration": total}, ensure_ascii=False))
    return total


def main(argv):
    if len(argv) != 2 or argv[0] not in ("todo", "check", "build", "sound"): print(__doc__); return 2
    try:
        if argv[0] == "check": print(f"ok, {seconds(argv[1]):.2f} s")
        elif argv[0] == "todo":
            left = todo(argv[1]); print(json.dumps(left, ensure_ascii=False, indent=1) if left else "all lines are recorded")
        elif argv[0] == "sound": print(f"mixed: {sound(argv[1]):.2f} s with {len(effects(argv[1]))} sound effects")
        else: print(f"built: {build(argv[1]):.2f} s of sound")
        return 0
    except (BadAudio, ValueError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr); return 1


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
