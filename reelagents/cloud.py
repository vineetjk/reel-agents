"""Hands render jobs to Claude in the cloud: files travel through your private GitHub repo, the start signal through the scheduled task's API trigger."""
import json, os, re, shutil, subprocess
from pathlib import Path
import requests
from . import core, mix, styles


class Wait(Exception):
    """The cloud cannot take a job right now."""


KEY = lambda: core.DATA / "deploy_key"  # made by the setup page; its .pub half goes into the repo's Deploy keys


def git_env():
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    if KEY().exists():
        known = core.DATA / "known_hosts"
        env["GIT_SSH_COMMAND"] = f'ssh -i "{KEY()}" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="{known}"'
    return env


def git(*a, cwd=None, binary=False):
    r = subprocess.run(["git", *map(str, a)], cwd=cwd or repo(), capture_output=True, timeout=600, env=git_env())
    if r.returncode: raise RuntimeError(f"git {a[0]}: " + r.stderr.decode(errors="replace")[-300:])
    return r.stdout if binary else r.stdout.decode()


def settings():
    """Where jobs go: the setup page's choice, or (in a git checkout) the repo the code came from."""
    s = dict(core.config().get("studio") or {})
    if not s.get("repo") and (core.ROOT / ".git").exists():
        try:
            s["repo"] = git("remote", "get-url", "origin", cwd=core.ROOT).strip()
            s["branch"] = s.get("branch") or git("rev-parse", "--abbrev-ref", "HEAD", cwd=core.ROOT).strip()
            for k in ("name", "email"): s[f"git_{k}"] = s.get(f"git_{k}") or git("config", f"user.{k}", cwd=core.ROOT).strip()
        except RuntimeError: pass
    if not s.get("repo"): raise RuntimeError("the jobs repository is not set yet (setup page > Video studio)")
    return {"branch": "main", **{k: v for k, v in s.items() if v}}


def repo():
    d, s = core.DATA / "gitwork", settings()
    if (d / ".git").exists() and git("remote", "get-url", "origin", cwd=d).strip() != s["repo"]: shutil.rmtree(d)  # the repo was changed in the setup page
    if not (d / ".git").exists():
        r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", s["branch"], s["repo"], str(d)], capture_output=True, timeout=600, env=git_env())
        if r.returncode: shutil.rmtree(d, ignore_errors=True); raise RuntimeError("git clone: " + r.stderr.decode(errors="replace")[-300:])
    for k in ("name", "email"):
        if s.get(f"git_{k}"): git("config", f"user.{k}", s[f"git_{k}"], cwd=d)
    return d


def job_id(v):
    return f"{v['channel']}-{v['id']}-r{v['rev']}"


def submit(v, c, script, scenes, duration, d, voice_job=None):
    """voice_job is None when this machine recorded the voice; otherwise the lines Claude in the cloud records with the ElevenLabs connector."""
    jid, cfg, r = job_id(v), core.config(), repo()
    base = settings()["branch"]  # the branch whose CLAUDE.md and studio/ the cloud follows
    git("fetch", "-q", "--depth", "1", "origin", base); git("checkout", "-q", "-f", "-B", f"job/{jid}", "FETCH_HEAD"); git("clean", "-fdq")
    w = r / "work" / jid; shutil.rmtree(w, ignore_errors=True); w.mkdir(parents=True)
    job = {"id": jid, "title": script["title"], "size": {"width": cfg["video"]["width"], "height": cfg["video"]["height"]}, "fps": cfg["video"]["fps"], "duration": duration,
           "style": (style := v.get("style") or styles.find(c.get("style", "")) or c.get("style") or "cartoon3d"), "style_guide": styles.guide(style), "notes": v["notes"] or "", "channel": {k: c.get(k) for k in ("name", "theme", "tone", "accent", "language", "avoid")} |
           {"cast": {k: {a: b for a, b in p.items() if a != "voice"} for k, p in c["cast"].items()}},
           "author": {"name": git("config", "user.name").strip(), "email": git("config", "user.email").strip()}, "scenes": scenes}
    pics = styles.refs(style)[:4]  # the owner's own style: the pictures it was learned from go along, for Claude to look at
    if pics:
        (w / "style").mkdir(); job["style_refs"] = []
        for k, p in enumerate(pics, 1): shutil.copy(p, w / "style" / f"ref-{k}.jpg"); job["style_refs"].append(f"style/ref-{k}.jpg")
    job["sound"] = sound_job(c, script)
    shutil.copy(core.ROOT / "reelagents" / "mix.py", w / "mix.py")  # the cloud mixes with the same code as this machine, whatever version its checkout has
    (w / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=1))
    if voice_job is None:
        for f in ("voice.mp3", "audio.m4a"): shutil.copy(d / f, w / f)
    else:
        job["voice"] = voice_job; job["duration"] = None
        job["voice"]["how"] = voice_steps()
        (w / "voice").mkdir()
        for x in voice_job["lines"]:  # lines recorded on an earlier try go along, so they are not paid for again
            if mix.recorded(d, x["line"], x["want"]):
                for ext in (".mp3", ".json", ".words.json"):
                    f = mix.line_file(d, x["line"]).with_suffix(ext)
                    if f.exists(): shutil.copy(f, w / "voice" / f.name)
        bed = voice_job.pop("music_file", None)
        if bed: shutil.copy(bed, w / "music.mp3")
        (w / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=1))
    for f in ("film.json", "film.js"):
        if (d / f).exists(): shutil.copy(d / f, w / f)
    git("add", "-f", f"work/{jid}"); git("commit", "-q", "-m", f"Job {jid}"); git("push", "-q", "-f", "origin", f"job/{jid}")
    return fire(jid)


def sound_job(c, script):
    """What Claude in the cloud makes with the ElevenLabs connector besides the voice: music written for this story, and a few sound effects."""
    cfg = core.config().get("sound") or {}
    music = str(cfg.get("music", "story")).lower()
    sfx = [{"scene": i, "idea": str(x.get("sfx") or "").strip()[:120]} for i, x in enumerate(script["scenes"]) if str(x.get("sfx") or "").strip()][:4] if cfg.get("effects", True) else []
    out = {"music": music if music in ("story", "bed", "off") else "story", "effects": bool(cfg.get("effects", True)) and bool(sfx), "sfx": sfx,
           "music_model": cfg.get("music_model", "eleven_music_v2_5"), "sfx_model": cfg.get("sfx_model", "eleven_text_to_sound_v3"),
           "music_style": c.get("music") or "", "music_mood": str(script.get("music_mood") or "")[:300]}
    out["how"] = section("Making the music and sound effects", "Make the music and effects with the ElevenLabs connector, save them as music.mp3 and sfx/, list the effects in sfx.json, then run: python3 work/<id>/mix.py sound work/<id>")
    return out


def section(name, fallback):
    """A part of this app's CLAUDE.md, sent in the job too, in case the jobs repo's own CLAUDE.md is older than this app."""
    f = core.ROOT / "CLAUDE.md"
    text = f.read_text() if f.exists() else ""
    m = re.search(rf"## {re.escape(name)}\n(.*?)(?=\n## )", text, re.S)
    return m[1].strip() if m else fallback


def voice_steps():
    return section("Recording the voice", "Record each line with the ElevenLabs connector, then run: python3 work/<id>/mix.py build work/<id>")


def fire(jid):
    s = core.secrets()["cloud"]
    if not re.fullmatch(r"https://api\.anthropic\.com/v1/claude_code/routines/[\w-]+/fire", s["url"]): raise RuntimeError("the Fire URL looks wrong")
    r = requests.post(s["url"], json={"text": f"render {jid}"}, timeout=60, headers={"Authorization": "Bearer " + s["token"],
                      "anthropic-version": "2023-06-01", "anthropic-beta": "experimental-cc-routine-2026-04-01"})
    if r.status_code == 429 or r.status_code >= 500: raise Wait(f"Claude cloud is busy or the plan limit is reached ({r.status_code})")
    if not r.ok: raise RuntimeError(f"Claude cloud refused the job ({r.status_code}): {r.text[:200]}")
    return r.json().get("claude_code_session_url", "")


def collect(v, d):
    """None while Claude is still working, else the result dict. Files land in d."""
    jid = job_id(v); br = f"claude/{jid}"
    if not git("ls-remote", "origin", f"refs/heads/{br}").strip(): return None
    git("fetch", "-q", "--depth", "1", "origin", f"+refs/heads/{br}:refs/remotes/origin/{br}")
    names = set(git("ls-tree", "-r", "--name-only", f"origin/{br}", f"work/{jid}").split("\n"))
    if f"work/{jid}/out/result.json" not in names: return None
    get = lambda f: git("show", f"origin/{br}:work/{jid}/{f}", binary=True)
    res = json.loads(get("out/result.json"))
    # the voice Claude recorded comes back even when the video failed, so a new try never pays for it again
    for name in sorted(names):
        rel = name[len(f"work/{jid}/"):] if name.startswith(f"work/{jid}/") else ""
        if re.fullmatch(r"voice/line\d+(\.words)?\.(mp3|json)", rel):
            f = d / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(get(rel))
        elif rel in ("timing.json", "voice.mp3", "audio.m4a"): (d / rel).write_bytes(get(rel))
    if res.get("ok") and f"work/{jid}/out/video.mp4" in names:
        tmp = d / "video.tmp"; tmp.write_bytes(get("out/video.mp4")); tmp.replace(d / "video.mp4")
        for f in ("film.json", "film.js"):
            if f"work/{jid}/{f}" in names: (d / f).write_bytes(get(f))
    return res


def cleanup(v):
    for b in (f"claude/{job_id(v)}", f"job/{job_id(v)}"):
        try: git("push", "-q", "origin", "--delete", b)
        except RuntimeError as e: core.log("cleanup", e)


def check_video(f, duration, size):
    """The Pi's own check of what came back; returns a list of problems."""
    if not f.exists(): return ["no video came back"]
    try: p = core.probe(f)
    except ValueError as e: return [str(e)]
    v = next((s for s in p.get("streams", []) if s["codec_type"] == "video"), None)
    bad = []
    if not v: return ["the file has no picture"]
    if (v["width"], v["height"]) != (size["width"], size["height"]): bad.append(f"size is {v['width']}x{v['height']}")
    if v["codec_name"] != "h264": bad.append("it is not H.264")
    if not any(s["codec_type"] == "audio" for s in p["streams"]): bad.append("it has no sound")
    if abs(float(p["format"]["duration"]) - duration) > 0.7: bad.append(f"it is {float(p['format']['duration']):.1f} s instead of {duration:.1f} s")
    if f.stat().st_size > 49e6: bad.append("it is over 49 MB, too big for Telegram")
    return bad
