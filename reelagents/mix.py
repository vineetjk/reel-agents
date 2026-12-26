"""Turns recorded voice lines into the reel's soundtrack and its exact scene timing.

The Pi uses it after recording the voice itself, and every cloud job carries a copy (work/<id>/mix.py),
so Claude in the cloud can do the same after recording the lines with the ElevenLabs connector:

    python3 work/<id>/mix.py todo work/<id>    # which lines still need a recording
    python3 work/<id>/mix.py check FILE        # is this file usable audio?
    python3 work/<id>/mix.py build work/<id>   # voice.mp3, audio.m4a, timing.json, and timed scenes in job.json

It needs only Python and ffmpeg, and imports nothing from the rest of the app.
"""
import json, subprocess, sys
from pathlib import Path

LONGEST = 89  # seconds a reel may last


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
    """Word times from ElevenLabs' character alignment."""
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
        spoken = seconds(mp3); dur = spoken + (0.55 if i == len(scenes) - 1 else 0.22)
        wav = d / f"line{i}.wav"; ff("-i", mp3, "-af", "apad", "-t", f"{dur:.3f}", "-ar", 48000, "-ac", 1, wav)
        ws = words(al, t) if al else spread_words(s["narration"], spoken, t)
        timed.append({**s, "start": round(t, 3), "end": round(t + dur, 3), "words": ws}); parts.append(wav); t += dur
    if t > LONGEST: raise ValueError(f"the voice-over is {t:.0f} s, longer than a reel allows")
    (d / "parts.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    ff("-f", "concat", "-safe", 0, "-i", d / "parts.txt", "-c:a", "libmp3lame", "-b:a", "160k", d / "voice.mp3")
    tail = "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000"
    if music:
        ff("-i", d / "voice.mp3", "-stream_loop", -1, "-i", music, "-filter_complex",
           f"[0:a]asplit[v][k];[1:a]volume=0.22,atrim=0:{t:.3f},afade=t=out:st={max(0, t - 1.2):.2f}:d=1.2[m];[m][k]sidechaincompress=threshold=0.04:ratio=6:release=350[d];[v][d]amix=inputs=2:duration=first:normalize=0,{tail}",
           "-t", f"{t:.3f}", "-ac", 2, "-c:a", "aac", "-b:a", "192k", d / "audio.m4a")
    else:
        ff("-i", d / "voice.mp3", "-af", tail, "-ac", 2, "-c:a", "aac", "-b:a", "192k", d / "audio.m4a")
    for p in parts: p.unlink(missing_ok=True)
    (d / "parts.txt").unlink(missing_ok=True)
    return timed, round(t, 3)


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
    if len(argv) != 2 or argv[0] not in ("todo", "check", "build"): print(__doc__); return 2
    try:
        if argv[0] == "check": print(f"ok, {seconds(argv[1]):.2f} s")
        elif argv[0] == "todo":
            left = todo(argv[1]); print(json.dumps(left, ensure_ascii=False, indent=1) if left else "all lines are recorded")
        else: print(f"built: {build(argv[1]):.2f} s of sound")
        return 0
    except (BadAudio, ValueError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr); return 1


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
