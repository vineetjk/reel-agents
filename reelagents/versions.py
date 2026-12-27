"""Every look a video was made in. A remake in another style, or with a changed picture, used to overwrite video.mp4; now each finished render
is kept in videos/<id>/versions/<n>/ (video.mp4, still.jpg, the film files and meta.json), and the owner picks which one goes out.

video.mp4 in the video's own folder is always the picked version, so posting, the review card and the Schedule screen's player need no change.
The picked version shares its file with video.mp4 (a hard link where the disk allows it), so keeping it costs no extra space.
Picking copies files on this machine only: nothing is rendered again and no credits are spent.

Storage: every version is kept while the video waits for you or is scheduled. Once it has been posted for KEEP_DAYS days, the versions
that weren't picked are deleted; the whole folder still goes after keep_days in the settings, as before."""
import json, os, shutil, time
from datetime import datetime
from pathlib import Path
from . import core
from .core import one, set_video, vdir

FILES = ("video.mp4", "still.jpg", "film.json", "film.js")
PICKABLE = ("review", "draft", "ready")  # waiting for your OK or scheduled; not while it's being made again or posting
KEEP_DAYS = 7  # after posting, the versions that weren't picked go after this many days


def folder(vid): return vdir(vid) / "versions"


def _place(src, dest):
    """dest becomes the same file as src: a hard link, or a copy where links aren't possible. Swapped in whole, so a reader never sees half a file."""
    tmp = dest.with_name(dest.name + ".tmp"); tmp.unlink(missing_ok=True)
    try: os.link(src, tmp)
    except OSError: shutil.copyfile(src, tmp)
    os.replace(tmp, dest)


def _still(video, out):
    from .voice import ff
    try:
        secs = float(core.probe(video)["format"].get("duration") or 2)
        ff("-ss", min(1, secs / 2), "-i", video, "-frames:v", 1, "-vf", "scale=720:-2", out)
    except Exception as e: core.log("versions", "still", video, repr(e))


def _script_key(v):
    """What the voice says, so a version made before the words were changed can be told apart."""
    try: return json.dumps([x.get("narration") for x in json.loads(v["script"] or "{}").get("scenes", [])], ensure_ascii=False)
    except ValueError: return ""


def all_of(vid):
    """The kept versions, oldest first: n, style, made (time), and the folder."""
    out = []
    d = folder(vid)
    if not d.is_dir(): return out
    for m in d.glob("*/meta.json"):
        try: x = json.loads(m.read_text())
        except ValueError: continue
        if (m.parent / "video.mp4").exists(): out.append({**x, "dir": m.parent})
    return sorted(out, key=lambda x: x["n"])


def save(v, note="", words=True):
    """Keeps the video just made as a new version and makes it the picked one. Returns its number."""
    vid, d = v["id"], vdir(v["id"])
    if not (d / "video.mp4").exists(): return None
    have = all_of(vid); n = (have[-1]["n"] + 1) if have else 1
    w = folder(vid) / str(n); shutil.rmtree(w, ignore_errors=True); w.mkdir(parents=True)
    _place(d / "video.mp4", w / "video.mp4")
    for f in ("film.json", "film.js"):
        if (d / f).exists(): shutil.copyfile(d / f, w / f)
    _still(w / "video.mp4", w / "still.jpg")
    (w / "meta.json").write_text(json.dumps({"n": n, "style": v.get("style") or "", "made": time.time(), "words": _script_key(v) if words else "", "note": note[:200]}, ensure_ascii=False))
    for f in ("still.jpg", "preview.mp4"): (d / f).unlink(missing_ok=True)  # the card's picture and Telegram's small copy belonged to the old version
    if (w / "still.jpg").exists(): _place(w / "still.jpg", d / "still.jpg")
    set_video(vid, version=n)
    return n


def adopt(v, words=True):
    """A video made before versions were kept, or the one about to be remade: its current file becomes a version if it isn't one already.
    words=False when the script may already have changed since this video was made, so it isn't marked as having the current words."""
    d = vdir(v["id"])
    if not (d / "video.mp4").exists(): return
    cur = d / "video.mp4"
    for x in all_of(v["id"]):
        try:
            if os.path.samefile(x["dir"] / "video.mp4", cur) or (x["n"] == v.get("version") and (x["dir"] / "video.mp4").stat().st_size == cur.stat().st_size): return
        except OSError: pass
    made = cur.stat().st_mtime
    n = save(v, words=words)
    if n:  # keep when it was really made, not now
        m = folder(v["id"]) / str(n) / "meta.json"; x = json.loads(m.read_text()); x["made"] = made; m.write_text(json.dumps(x, ensure_ascii=False))


def pick(vid, n):
    """Makes version n the one that is posted. Raises ValueError with words for the owner."""
    v = one("SELECT * FROM videos WHERE id=?", vid)
    if not v: raise ValueError(f"There is no video #{vid}.")
    if v["state"] not in PICKABLE: raise ValueError(f"#{vid} is {'being made again' if v['state'] in ('script', 'voice', 'submit', 'cloud', 'deliver') else v['state']} right now, so its version can't change.")
    x = next((x for x in all_of(vid) if x["n"] == int(n)), None)
    if not x: raise ValueError(f"#{vid} has no version {n}.")
    if v.get("version") == x["n"]: return v, x, False
    d = vdir(vid)
    _place(x["dir"] / "video.mp4", d / "video.mp4")
    for f in ("film.json", "film.js"):  # a later "change picture" starts from the film of the version you picked
        if (x["dir"] / f).exists(): shutil.copyfile(x["dir"] / f, d / f)
        else: (d / f).unlink(missing_ok=True)
    for f in ("still.jpg", "preview.mp4"): (d / f).unlink(missing_ok=True)
    if (x["dir"] / "still.jpg").exists(): _place(x["dir"] / "still.jpg", d / "still.jpg")
    if not core.q("UPDATE videos SET version=?, style=? WHERE id=? AND state=?", x["n"], x["style"] or v["style"], vid, v["state"]):
        raise ValueError(f"#{vid} has just moved on. Try again.")
    return one("SELECT * FROM videos WHERE id=?", vid), x, True


def listing(v):
    """For Telegram, the setup page and Claude: each version with its look, when it was made, and whether it's the one going out."""
    from . import styles
    words = _script_key(v); out = []
    for x in all_of(v["id"]):
        out.append({"n": x["n"], "style": styles.name(x["style"]) if x["style"] else "", "made": x["made"],
                    "when": f"{datetime.fromtimestamp(x['made'], core.now().tzinfo):%d %b, %H:%M}", "current": x["n"] == v.get("version"),
                    "old_words": bool(x.get("words")) and bool(words) and x["words"] != words, "note": x.get("note", "")})
    return out


def label(x):
    return f"{x['n']}. {x['style'] or 'Same look'}" + (" (earlier words)" if x["old_words"] else "")


def file(vid, n, name):
    """One file of a version, for the setup page's player."""
    if name not in ("video.mp4", "still.jpg"): return None
    f = folder(vid) / str(int(n)) / name
    return f if f.is_file() else None


def tidy():
    """Once a video has been posted for KEEP_DAYS days, only the picked version stays."""
    for v in core.q("SELECT id, version FROM videos WHERE state='posted' AND posted_at<?", time.time() - KEEP_DAYS * 86400):
        for x in all_of(v["id"]):
            if x["n"] != v["version"]: shutil.rmtree(x["dir"], ignore_errors=True)
