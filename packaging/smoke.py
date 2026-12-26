"""Starts a freshly built app with an empty data folder and checks that the setup page answers. Usage: python packaging/smoke.py dist/reel-agents/reel-agents"""
import json, os, subprocess, sys, tempfile, time, urllib.request

app = os.path.abspath(sys.argv[1])
print(subprocess.run([app, "version"], capture_output=True, text=True, check=True).stdout.strip())
with tempfile.TemporaryDirectory() as data:
    env = {**os.environ, "REEL_DATA": data, "REEL_PORT": "18090", "REEL_HOST": "127.0.0.1"}
    p = subprocess.Popen([app, "serve"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(60):
            try:
                s = json.load(urllib.request.urlopen("http://127.0.0.1:18090/api/session", timeout=2))
                page = urllib.request.urlopen("http://127.0.0.1:18090/", timeout=2).read().decode()
                break
            except OSError: time.sleep(1)
        else: raise SystemExit("the setup page never answered")
        assert s["claimed"] is False and "<div id=\"root\">" in page, (s, page[:200])
        assert os.path.exists(os.path.join(data, "setup-code")), "no setup code was made"
        print("setup page OK")
    finally:
        p.terminate()
        try: print(p.communicate(timeout=10)[0])
        except subprocess.TimeoutExpired: p.kill()
