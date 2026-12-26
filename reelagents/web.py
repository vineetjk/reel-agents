"""A tiny page on your home network for videos over Telegram's 20 MB bot limit. Every address holds a one-time code that expires."""
import json, secrets as rnd, shutil, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote
from . import core, own

LIMIT = 2_000_000_000
PAGE = """<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>Send a video</title>
<style>body{font:17px system-ui;max-width:32rem;margin:2rem auto;padding:0 1rem;color-scheme:light dark}input,textarea,button{font:inherit;width:100%;box-sizing:border-box;margin:.4rem 0 1rem;padding:.7rem}progress{width:100%}</style>
<h1>Send a video</h1><label>Video<input type=file id=f accept="video/*"></label>
<label>What is it about, when and where?<textarea id=t rows=4 placeholder="Mysuru Dasara facts, tomorrow 7pm, Instagram and YouTube"></textarea></label>
<button id=b>Send</button><progress id=p max=1 value=0 hidden></progress><p id=m role=status></p>
<script>b.onclick=()=>{if(!f.files[0])return m.textContent='Choose a video first.';let x=new XMLHttpRequest;b.disabled=true;p.hidden=false;
x.upload.onprogress=e=>p.value=e.loaded/e.total;x.onload=()=>{m.textContent=x.responseText;if(x.status!=200)b.disabled=false};x.onerror=()=>{m.textContent='The connection broke. Please try again.';b.disabled=false};
x.open('PUT',location.pathname);x.setRequestHeader('X-Name',encodeURIComponent(f.files[0].name));x.setRequestHeader('X-Text',encodeURIComponent(t.value));x.send(f.files[0])}</script>"""


def address():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("10.255.255.255", 1)); return s.getsockname()[0]
    except OSError: return "127.0.0.1"
    finally: s.close()


def link(kind, vid=0, minutes=30):
    for r in core.q("SELECT k, v FROM kv WHERE k LIKE 'link:%'"):
        if json.loads(r["v"])["until"] < time.time(): core.q("DELETE FROM kv WHERE k=?", r["k"])
    t = rnd.token_urlsafe(24); core.set_kv("link:" + t, {"kind": kind, "vid": vid, "until": time.time() + minutes * 60})
    return f"http://{address()}:{core.config()['upload_port']}/{t}"


class Handler(BaseHTTPRequestHandler):
    timeout = 120

    def log_message(self, *a): pass

    def reply(self, code, text, kind="text/plain"):
        b = text.encode(); self.send_response(code)
        for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(b))), ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff"), ("Connection", "close")): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b); self.close_connection = True

    def found(self, kind):
        d = core.kv("link:" + self.path.lstrip("/"))
        if d and d["until"] > time.time() and d["kind"] == kind: return d

    def do_GET(self):
        if self.found("up"): return self.reply(200, PAGE, "text/html")
        d = self.found("down"); f = d and core.DATA / "videos" / str(d["vid"]) / "video.mp4"
        if not f or not f.exists(): return self.reply(404, "This link has expired. Ask the bot for a new one.")
        self.send_response(200)
        for k, v in (("Content-Type", "video/mp4"), ("Content-Length", str(f.stat().st_size)), ("Content-Disposition", f'attachment; filename="video-{d["vid"]}.mp4"')): self.send_header(k, v)
        self.end_headers()
        with open(f, "rb") as b: shutil.copyfileobj(b, self.wfile, 1 << 20)

    def do_PUT(self):
        if not self.found("up"): return self.reply(404, "This link has expired. Send /upload to the bot for a new one.")
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= LIMIT: return self.reply(413, "That file is empty or over 2 GB.")
        if shutil.disk_usage(core.DATA).free < 3 * n + 500_000_000: return self.reply(507, "The Pi does not have enough free space for that.")
        try: dest = own.new_name(unquote(self.headers.get("X-Name", "")))
        except ValueError as e: return self.reply(415, str(e))
        part = dest.with_suffix(".part"); left = n
        try:
            with open(part, "wb") as o:
                while left:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk: raise ConnectionError("the upload stopped early")
                    o.write(chunk); left -= len(chunk)
            own.deliver(part, dest, unquote(self.headers.get("X-Text", ""))[:3000])
        except Exception:
            part.unlink(missing_ok=True); raise
        self.reply(200, "Done. Carry on in Telegram.")


def serve():
    s = ThreadingHTTPServer(("0.0.0.0", core.config()["upload_port"]), Handler); s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True, name="web").start(); return s
