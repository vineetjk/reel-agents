"""The Pi's hands and eyes for Claude Code: a small MCP server (python -m reelagents.desktop) that Claude Code starts by itself.

Claude Code's own computer use works only on macOS, so this drives a virtual desktop on the Pi with xdotool and scrot.
It also holds `approve`, which turns Claude Code's permission questions into Telegram buttons, and the app's own actions (apptools.py)."""
import base64, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
from . import apptools, core, own, telegram as tg
from .telegram import esc

S, I = {"type": "string"}, {"type": "integer"}
WAIT = 20 * 60  # an unanswered question counts as no


def _env(): return {**os.environ, "DISPLAY": core.config()["assistant"]["display"]}


def _do(*a, timeout=30):
    r = subprocess.run([str(x) for x in a], env=_env(), capture_output=True, text=True, timeout=timeout)
    if r.returncode: raise RuntimeError(f"{a[0]}: {(r.stderr or r.stdout).strip()[-200:] or 'failed'}. Is the desktop running? (systemctl status pi-desktop)")
    return r.stdout


def shot(path=None):
    path = path or Path(tempfile.mkdtemp()) / "screen.png"; _do("scrot", "-o", "-p", path); return Path(path)


def _picture(wait=0.0):
    time.sleep(wait); f = shot(); d = base64.b64encode(f.read_bytes()).decode(); shutil.rmtree(f.parent, ignore_errors=True)
    return [{"type": "image", "data": d, "mimeType": "image/png"}]


def _xy(x, y):
    w, h = map(int, _do("xdotool", "getdisplaygeometry").split())
    if not (0 <= x < w and 0 <= y < h): raise ValueError(f"that point is off the {w}x{h} screen")
    return x, y


def look(): return _picture()


def open_url(url):
    if not re.match(r"https?://", url): raise ValueError("only http and https addresses")
    exe = next((e for e in ("chromium", "chromium-browser", "google-chrome") if shutil.which(e)), None)
    if not exe: raise RuntimeError("no browser is installed (sudo apt install chromium)")
    extra = ["--no-sandbox"] if os.geteuid() == 0 else []
    subprocess.Popen([exe, f"--user-data-dir={Path.home() / '.config/pi-claude-browser'}", "--no-first-run", "--no-default-browser-check", "--password-store=basic", "--start-maximized", *extra, url],
                     env=_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return _picture(6)


def click(x, y, button="left", double=False):
    _do("xdotool", "mousemove", "--sync", *_xy(x, y), "click", *(["--repeat", 2, "--delay", 120] if double else []), {"left": 1, "middle": 2, "right": 3}[button]); return _picture(1.2)


def type_text(text): _do("xdotool", "type", "--delay", 25, "--", text, timeout=300); return _picture(0.8)


def press(key):
    if not re.fullmatch(r"[A-Za-z0-9_]+(\+[A-Za-z0-9_]+)*", key): raise ValueError("write keys like Return, ctrl+l or alt+Tab")
    _do("xdotool", "key", key); return _picture(1)


def scroll(x, y, steps): _do("xdotool", "mousemove", *_xy(x, y), "click", "--repeat", max(1, min(30, abs(steps))), "--delay", 40, 5 if steps > 0 else 4); return _picture(0.6)


def _mine(path):
    """Only files in the workspace may leave through these tools without a question."""
    root = Path(core.config()["assistant"]["workspace"]).expanduser().resolve(); f = (root / path).resolve()
    if not f.is_relative_to(root) or not f.is_file(): raise ValueError(f"only files inside {root}")
    return f


def send_file(path, note=""):
    f = _mine(path)
    if f.stat().st_size > 49e6: raise ValueError("Telegram takes at most 50 MB from a bot; for a video use suggest_video")
    tg.document(f, note); return "Sent to the owner."


def suggest_video(path, text):
    f = _mine(path); dest = own.new_name(f.name); part = dest.with_suffix(".part"); shutil.copy(f, part); own.deliver(part, dest, text)
    return "The owner will get it as a draft with a Schedule button. It is not posted until they press it."


def tool(f, about, **props):
    need = [k for k in props if k not in ("button", "double", "note")]
    return {"f": f, "name": f.__name__, "description": about, "inputSchema": {"type": "object", "properties": props, "required": need, "additionalProperties": False}}


def approve(tool_name, input, tool_use_id=""):
    """Claude Code calls this when it needs permission."""
    no = lambda why: json.dumps({"behavior": "deny", "message": why}); yes = lambda: json.dumps({"behavior": "allow", "updatedInput": input})
    task, whole = os.environ.get("REEL_TASK", ""), json.dumps(input, ensure_ascii=False, indent=1)
    if core.SECRETS.name in whole: return no("The studio's key file is off limits.")
    trusted = lambda: core.kv(f"trust:{task}")
    if trusted(): return yes()
    n = core.q("INSERT INTO approvals(task,tool,created) VALUES(?,?,?)", task, tool_name, time.time())
    buttons = tg.keys([("✅ Allow", f"ok:yes:{n}"), ("❌ No", f"ok:no:{n}")], [("✅ Allow the rest of this task", f"ok:all:{n}")])
    name = tool_name.replace("mcp__pi__", ""); body = input.get("command") if tool_name == "Bash" else whole
    if tool_name == "mcp__pi__click" and mark(input, buttons): pass
    else:
        if len(body) > 2500:
            f = Path(tempfile.mkdtemp()) / "full-request.txt"; f.write_text(body); tg.document(f, "The whole request"); shutil.rmtree(f.parent, ignore_errors=True)
            body = body[:2500] + "\n… (the rest is in the file above)"
        tg.say(f"🔐 Claude wants to use <b>{esc(name)}</b>\n<pre>{esc(body)}</pre>", None, buttons)
    end = time.time() + WAIT
    while time.time() < end:
        a = core.one("SELECT answer FROM approvals WHERE id=?", n)["answer"]
        if a == "yes" or (a is None and trusted()): core.q("UPDATE approvals SET answer='yes' WHERE id=?", n); return yes()
        if a: return no("The owner said no. Do not try another way to do the same thing.")
        time.sleep(0.5)
    core.q("UPDATE approvals SET answer='no' WHERE id=? AND answer IS NULL", n); return no("The owner did not answer in time. Stop here and say what you were about to do.")


def mark(x, buttons):
    """A click is shown as a picture with a red box around the spot; numbers alone would mean nothing to the owner."""
    try:
        f = shot(); g = f.with_name("marked.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", f, "-vf", f"drawbox=x={max(0, int(x['x']) - 18)}:y={max(0, int(x['y']) - 18)}:w=36:h=36:color=red:t=4", g], check=True, timeout=30)
        tg.photo(g, f"🔐 Claude wants to {'double-' if x.get('double') else ''}click here ({x.get('button', 'left')} button)", None, buttons); shutil.rmtree(f.parent, ignore_errors=True); return True
    except Exception as e: core.log("mark", repr(e)); return False


XY = {"x": I, "y": I}
TOOLS = {t["name"]: t for t in (
    tool(look, "See the Pi's virtual desktop now."), tool(open_url, "Open a web address in the desktop's browser.", url=S),
    tool(click, "Click a point on the desktop, in pixels of the last picture.", **XY, button={"type": "string", "enum": ["left", "middle", "right"]}, double={"type": "boolean"}),
    tool(type_text, "Type text where the cursor is.", text=S), tool(press, "Press a key or combination, such as Return, ctrl+l, alt+Tab.", key=S),
    tool(scroll, "Scroll at a point; positive steps go down, negative go up.", **XY, steps=I),
    tool(send_file, "Send a file from the workspace to the owner in Telegram.", path=S, note=S),
    tool(suggest_video, "Hand a finished video file from the workspace to the owner as a draft post. text says what it is about, and when and where to post if known.", path=S, text=S),
    {**tool(approve, "Internal: used by Claude Code for permission questions. Never call it yourself.", tool_name=S, input={"type": "object"}, tool_use_id=S)}, *apptools.tools())}
TOOLS["approve"]["inputSchema"] = {"type": "object", "properties": {"tool_name": S, "input": {"type": "object"}, "tool_use_id": S}, "required": ["tool_name", "input"]}


def answer(m):
    """One JSON-RPC message in, one reply out (None for notifications)."""
    if "id" not in m: return None
    ok = lambda r: {"jsonrpc": "2.0", "id": m["id"], "result": r}
    k, p = m.get("method"), m.get("params") or {}
    if k == "initialize": return ok({"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "pi", "version": "1"}})
    if k == "ping": return ok({})
    if k == "tools/list": return ok({"tools": [{x: v for x, v in t.items() if x != "f"} for t in TOOLS.values()]})
    if k != "tools/call": return {"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": f"unknown method {k}"}}
    try:
        r = TOOLS[p["name"]]["f"](**(p.get("arguments") or {}))
        return ok({"content": [{"type": "text", "text": r}] if isinstance(r, str) else r})
    except Exception as e:
        if p.get("name") == "approve": return ok({"content": [{"type": "text", "text": json.dumps({"behavior": "deny", "message": f"The owner could not be asked: {str(e)[:200]}"})}]})
        return ok({"content": [{"type": "text", "text": str(e)[:500]}], "isError": True})


def main():
    out, lock = sys.stdout, threading.Lock(); sys.stdout = sys.stderr  # stdout carries only the protocol
    def one(m):
        r = answer(m)
        if r:
            with lock: out.write(json.dumps(r) + "\n"); out.flush()
    for line in sys.stdin:  # each request in its own thread: a waiting question must not block the rest
        if line.strip(): threading.Thread(target=one, args=(json.loads(line),), daemon=True).start()


if __name__ == "__main__": main()
