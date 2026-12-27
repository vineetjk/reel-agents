"""Paths, settings and the database."""
import collections, json, os, platform, re, shutil, sqlite3, sys, threading, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import yaml

FROZEN = getattr(sys, "frozen", False)  # True inside the installed app built by PyInstaller
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))  # bundled files: config.example.yaml, channels/, deploy/, webui


def _bundled(p, bundle):
    """True for a folder of an installed reel-agents app: this one, or an older one whose setting a restart carried over."""
    p = Path(p)
    try:
        if bundle and (p == Path(bundle) or Path(bundle) in p.parents): return True
    except (OSError, ValueError): pass
    return p.name == "_internal" and (p / "base_library.zip").exists()


def system_env(env, bundle=None):
    """The installed Linux app's starter points LD_LIBRARY_PATH at the app's own bundled libraries, among them an old libstdc++.
    Programs started from the app (ffmpeg, ffprobe, git, ssh, Claude Code) then load those instead of the system's and fail to start
    ("version GLIBCXX_3.4.32 not found"), so ffprobe exits with 1 and prints nothing. They get the machine's own setting back here.
    The value the starter saved as LD_LIBRARY_PATH_ORIG can itself hold an app folder: after "Update now" or a restart from the
    setup page, the new copy is started from the old one, whose setting still pointed at its bundle. Those folders are left out too.
    The running app is not affected: the loader read the variable when it started."""
    bundle = bundle if bundle is not None else getattr(sys, "_MEIPASS", "")
    orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
    keep = [p for p in (orig or "").split(os.pathsep) if p and not _bundled(p, bundle)]
    if keep: env["LD_LIBRARY_PATH"] = os.pathsep.join(keep)
    else: env.pop("LD_LIBRARY_PATH", None)
    return env


if FROZEN and sys.platform.startswith("linux"): system_env(os.environ)


def probe(f, timeout=120):
    """ffprobe's streams and format for a file. Raises ValueError with ffprobe's own words instead of pretending the file is empty."""
    import subprocess
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)], capture_output=True, text=True, timeout=timeout)
    if r.returncode or not r.stdout.strip():
        lines = list(dict.fromkeys(re.sub(r"^\[[^\]]* @ 0x[0-9a-f]+\]\s*", "", x.strip()) for x in r.stderr.splitlines() if x.strip()))
        why = "; ".join(dict.fromkeys([lines[0], lines[-1]])) if lines else f"it ended with code {r.returncode} and said nothing"
        if "not found (required by" in why or "error while loading shared libraries" in why: why = "ffprobe on this machine could not start: " + why
        raise ValueError(f"ffprobe couldn't read {Path(f).name}: {why[:240]}")
    return json.loads(r.stdout)


def _data_home():
    """A git checkout keeps its data next to the code; the installed app uses the usual per-user folder."""
    if not FROZEN: return ROOT / "data"
    if sys.platform == "darwin": return Path.home() / "Library/Application Support/reel-agents"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "reel-agents"


DATA = Path(os.environ.get("REEL_DATA") or _data_home())
SECRETS = DATA / "secrets.json"
_logs = collections.deque(maxlen=400)
CHANNEL_KEYS = {"id", "name", "theme", "topics", "avoid", "audience", "language", "language_code", "tone", "style", "accent", "cast",
                "music", "seconds", "schedule", "queue_target", "queue_low", "voice_chars_per_month", "hashtags", "footer", "ai_label",
                "youtube_synthetic", "made_for_kids", "platforms", "paused"}
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def config():
    base = yaml.safe_load((ROOT / "config.example.yaml").read_text())
    mine = DATA / "config.yaml"
    for k, v in ((yaml.safe_load(mine.read_text()) or {}) if mine.exists() else {}).items():
        base[k] = {**base[k], **v} if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return base


def now():
    return datetime.now(ZoneInfo(config()["timezone"]))


def secrets():
    return json.loads(SECRETS.read_text()) if SECRETS.exists() else {}


def save_secrets(**kw):
    """None removes a key. The file is readable by this user only."""
    s = secrets(); s.update(kw)
    for k in [k for k, v in s.items() if v is None]: del s[k]
    SECRETS.parent.mkdir(parents=True, exist_ok=True); os.chmod(SECRETS.parent, 0o700)
    tmp = SECRETS.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(s, f, indent=1)
    os.replace(tmp, SECRETS)


def studio():
    """True when the optional video-making part is set up: Claude in the cloud, and the ElevenLabs key if this machine records the voice."""
    s = secrets(); pi = str(config()["voice"].get("by", "cloud")).lower() == "pi"
    return "cloud" in s and (not pi or "elevenlabs" in s)


def accounts(cid):
    return secrets().get("accounts", {}).get(cid, {})


def save_account(cid, platform, value):
    a = secrets().get("accounts", {}); a.setdefault(cid, {})[platform] = value
    save_secrets(accounts=a)


# ---- channels (one yaml file per page) ----
def channel_dir():
    d = DATA / "channels"
    if not d.exists():
        d.mkdir(parents=True)
        for f in (ROOT / "channels").glob("*.yaml"):
            (d / f.name).write_text(f.read_text())
    return d


def channels():
    out = {}
    for f in sorted(channel_dir().glob("*.yaml")):
        c = yaml.safe_load(f.read_text()); out[c["id"]] = c
    return out


def check_channel(c):
    """Returns a list of problems; empty means the page profile is usable."""
    bad = []
    if not re.fullmatch(r"[a-z0-9_]{3,30}", str(c.get("id", ""))): bad.append("id must be 3-30 of a-z, 0-9 or _")
    for k in ("name", "theme", "language", "cast", "schedule"):
        if not c.get(k): bad.append(f"{k} is missing")
    extra = set(c) - CHANNEL_KEYS
    if extra: bad.append("unknown fields: " + ", ".join(sorted(extra)))
    if not isinstance(c.get("cast"), dict) or not all(isinstance(v, dict) for v in c["cast"].values()): bad.append("cast must map ids to looks")
    s = c.get("schedule") or {}
    if not s.get("days") or set(s["days"]) - set(DAYS): bad.append("schedule.days must be from " + ", ".join(DAYS))
    if not s.get("times") or not all(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(t)) for t in s["times"]): bad.append('schedule.times must look like "19:00"')
    if not 10 <= int(c.get("seconds", 35)) <= 85: bad.append("seconds must be 10-85")
    if set((c.get("platforms") or {}).values()) - {"api", "manual", "off"}: bad.append("platforms must be api, manual or off")
    return bad


def save_channel(c):
    bad = check_channel(c)
    if bad: raise ValueError("; ".join(bad))
    f = channel_dir() / f"{c['id']}.yaml"; tmp = f.with_suffix(".tmp")
    tmp.write_text(yaml.safe_dump(c, allow_unicode=True, sort_keys=False)); os.replace(tmp, f)


# ---- database ----
SCHEMA = """
CREATE TABLE IF NOT EXISTS ideas(id INTEGER PRIMARY KEY, channel TEXT, title TEXT, body TEXT, status TEXT DEFAULT 'new', msg INTEGER, created REAL);
CREATE TABLE IF NOT EXISTS videos(id INTEGER PRIMARY KEY, idea INTEGER, channel TEXT, title TEXT, state TEXT, rev INTEGER DEFAULT 1, notes TEXT DEFAULT '',
  script TEXT, tries INTEGER DEFAULT 0, next_try REAL DEFAULT 0, error TEXT, session TEXT, submitted REAL, ready_at REAL, posted_at REAL, created REAL);
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, video INTEGER, platform TEXT, status TEXT, remote TEXT, url TEXT, error TEXT, tries INTEGER DEFAULT 0,
  next_try REAL DEFAULT 0, created REAL, stats TEXT, UNIQUE(video, platform));
CREATE TABLE IF NOT EXISTS usage(channel TEXT, month TEXT, kind TEXT, n INTEGER, PRIMARY KEY(channel, month, kind));
CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY, task TEXT, tool TEXT, answer TEXT, created REAL);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS asks(id INTEGER PRIMARY KEY, what TEXT, args TEXT, created REAL, done INTEGER DEFAULT 0);
"""
ADDED = {"videos": {"due": "REAL", "only": "TEXT", "style": "TEXT", "voiced": "TEXT", "version": "INTEGER"}}  # columns newer than the first release: posting time, own list of platforms, look, voice lines counted, picked version (versions.py)
_lock, _db = threading.RLock(), {}


def _upgrade(c):
    for table, cols in ADDED.items():
        have = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
        for k, kind in cols.items():
            if k not in have: c.execute(f"ALTER TABLE {table} ADD COLUMN {k} {kind}")


def q(sql, *a):
    """Run one statement; rows come back as dicts, an insert returns its id."""
    with _lock:
        p = str(DATA / "reels.db")
        if p not in _db:
            DATA.mkdir(parents=True, exist_ok=True)
            c = sqlite3.connect(p, check_same_thread=False, timeout=30); c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL"); c.executescript(SCHEMA); _upgrade(c); _db[p] = c
        cur = _db[p].execute(sql, a)
        rows = [dict(r) for r in cur.fetchall()] if cur.description else None
        _db[p].commit()
        return rows if rows is not None else (cur.lastrowid if sql.lstrip()[:6].upper() == "INSERT" else cur.rowcount)


def one(sql, *a):
    r = q(sql, *a); return r[0] if r else None


def kv(k, default=None):
    r = one("SELECT v FROM kv WHERE k=?", k); return json.loads(r["v"]) if r else default


def set_kv(k, v):
    q("INSERT INTO kv VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", k, json.dumps(v))


def use(channel, kind, n):
    q("INSERT INTO usage VALUES(?,?,?,?) ON CONFLICT(channel,month,kind) DO UPDATE SET n=n+excluded.n", channel, now().strftime("%Y-%m"), kind, n)


def used(channel, kind):
    r = one("SELECT n FROM usage WHERE channel=? AND month=? AND kind=?", channel, now().strftime("%Y-%m"), kind); return r["n"] if r else 0


def set_video(vid, **kw):
    q(f"UPDATE videos SET {','.join(k + '=?' for k in kw)} WHERE id=?", *kw.values(), vid)


def vdir(vid):
    d = DATA / "videos" / str(vid); d.mkdir(parents=True, exist_ok=True); return d


def log(*a):
    line = " ".join(map(str, a)); _logs.append((time.time(), line))
    print(time.strftime("%H:%M:%S"), line, flush=True)


def recent_logs(): return list(_logs)


# ---- running other programs ----
def self_cmd(*args):
    """How to start this program again with other arguments, both from a checkout and from the installed app."""
    return [sys.executable, *map(str, args)] if FROZEN else [sys.executable, "-m", "reelagents", *map(str, args)]


def find_tool(name):
    """Finds a program on PATH or where its own installer puts it (Claude Code goes to ~/.local/bin)."""
    extra = [Path.home() / ".local/bin", Path.home() / ".claude/local", Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
    return shutil.which(name) or next((str(d / name) for d in extra if (d / name).exists()), None)


def claude_bin(): return find_tool("claude") or "claude"


def claude_env():
    """The environment for `claude` runs: a long-lived token from `claude setup-token`, if one was saved in the setup page."""
    env = dict(os.environ); tok = secrets().get("claude_token")
    if tok: env["CLAUDE_CODE_OAUTH_TOKEN"] = tok
    env["PATH"] = os.pathsep.join([env.get("PATH", ""), str(Path.home() / ".local/bin")])
    return env


def system():
    return {"os": {"darwin": "macos"}.get(sys.platform, sys.platform), "arch": platform.machine().lower(), "frozen": FROZEN}
