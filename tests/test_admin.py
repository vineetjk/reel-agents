"""The setup page's server: sign-in, the cross-site guard, saving settings, and that secrets never go back to the browser."""
import http.cookiejar, json, os, stat, threading, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
import pytest
import yaml
from reelagents import admin, cloud, core


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DATA", tmp_path / "data"); monkeypatch.setattr(core, "SECRETS", tmp_path / "data/secrets.json")
    monkeypatch.setattr(admin, "claude_state", lambda: {"installed": True, "version": "2", "signed_in": False, "token_saved": bool(core.secrets().get("claude_token")), "method": None})
    monkeypatch.setattr(admin, "_state", {"agents": False, "since": None, "pair": None, "meta": {}, "google": {}, "fails": {}})
    core.channel_dir()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), admin.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    jar = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(method, path, body=None, headers=None, raw=False):
        h = {"X-Reel": "1", "Content-Type": "application/json"} if method != "GET" else {}
        h.update(headers or {})
        req = urllib.request.Request(base + path, data=json.dumps(body or {}).encode() if method != "GET" else None, method=method, headers=h)
        try:
            with op.open(req) as r: data = r.read(); return r.status, (data if raw else json.loads(data))
        except urllib.error.HTTPError as e:
            data = e.read(); return e.code, (data if raw else json.loads(data or b"{}"))

    yield call
    srv.shutdown()


def claim(call):
    code = admin.setup_code()
    assert call("POST", "/api/auth/claim", {"code": code, "password": "long enough"}) == (200, {"ok": True})


def test_first_visit_needs_the_code_then_a_password(site):
    assert site("GET", "/api/session")[1]["claimed"] is False
    assert site("GET", "/api/overview")[0] == 401
    assert site("POST", "/api/auth/claim", {"code": "nope", "password": "long enough"})[0] == 400
    assert site("POST", "/api/auth/claim", {"code": admin.setup_code(), "password": "short"})[0] == 400
    claim(site)
    assert not admin.CODE().exists() and stat.S_IMODE(os.stat(admin.AUTH()).st_mode) == 0o600
    assert site("GET", "/api/session")[1] == {"claimed": True, "signed_in": True, "version": admin.__version__}
    assert site("GET", "/api/overview")[0] == 200
    assert site("POST", "/api/auth/claim", {"code": "x", "password": "another one"})[0] == 400  # only once
    site("POST", "/api/auth/logout"); assert site("GET", "/api/overview")[0] == 401
    assert site("POST", "/api/auth/login", {"password": "wrong pass"})[0] == 400
    assert site("POST", "/api/auth/login", {"password": "long enough"})[0] == 200


def test_cross_site_requests_are_refused(site):
    claim(site)
    assert site("POST", "/api/agents/restart", headers={"X-Reel": ""})[0] == 403
    assert site("PUT", "/api/settings", {"keep_days": 3}, headers={"Content-Type": "text/plain"})[0] == 403
    assert site("PUT", "/api/settings", {"keep_days": 3}, headers={"Origin": "http://evil.example"})[0] == 403
    assert site("PUT", "/api/settings", {"keep_days": 3})[0] == 200


def test_secrets_are_saved_privately_and_never_sent_back(site):
    claim(site)
    tok = "sk-ant-oat01-" + "x" * 40
    assert site("PUT", "/api/claude/token", {"token": tok})[0] == 200
    assert site("PUT", "/api/claude/token", {"token": "not a token!"})[0] == 400
    assert site("PUT", "/api/studio", {"elevenlabs": "el-secret-123", "cloud_url": "https://api.anthropic.com/v1/claude_code/routines/trig_9/fire", "cloud_token": "cloud-secret-9"})[0] == 200
    assert site("PUT", "/api/studio", {"cloud_url": "https://evil.example/fire"})[0] == 400
    assert core.secrets()["claude_token"] == tok and core.studio()
    assert stat.S_IMODE(os.stat(core.SECRETS).st_mode) == 0o600
    seen = json.dumps([site("GET", p)[1] for p in ("/api/overview", "/api/studio", "/api/settings", "/api/pages", "/api/google/client")])
    for secret in (tok, "el-secret-123", "cloud-secret-9"): assert secret not in seen
    assert site("DELETE", "/api/studio/elevenlabs")[1]["elevenlabs"] is False and "elevenlabs" not in core.secrets()


def test_settings_are_checked_and_written_to_config(site):
    claim(site)
    assert site("PUT", "/api/settings", {"timezone": "Mars/Base"})[0] == 400
    assert site("PUT", "/api/settings", {"quiet_hours": ["25:00", "07:00"]})[0] == 400
    s, r = site("PUT", "/api/settings", {"timezone": "Europe/Berlin", "keep_days": 10, "setup_port": 8111, "claude.model": "opus"})
    assert s == 200 and r["restart"] is True
    c = core.config(); assert (c["timezone"], c["keep_days"], c["setup_port"], c["claude"]["model"], c["claude"]["timeout_s"]) == ("Europe/Berlin", 10, 8111, "opus", 900)


def test_pages_can_be_edited_added_and_removed(site):
    claim(site)
    s, pages = site("GET", "/api/pages"); assert s == 200 and pages[0]["id"] == "kartoon_kannadiga"
    p = pages[0]
    s, r = site("PUT", "/api/pages/kartoon_kannadiga", {"name": "Kartoon", "schedule": {"days": ["mon", "fri"], "times": ["19:00", "08:30"]}, "hashtags": "kannada #karnataka", "platforms": {"youtube": "off"}})
    assert s == 200 and r["schedule"]["times"] == ["08:30", "19:00"] and r["hashtags"] == ["#kannada", "#karnataka"]
    assert core.channels()["kartoon_kannadiga"]["name"] == "Kartoon"
    assert site("PUT", "/api/pages/kartoon_kannadiga", {"schedule": {"days": ["mon"], "times": ["7pm"]}})[0] == 400
    assert site("PUT", "/api/pages/kartoon_kannadiga/yaml", {"yaml": yaml.safe_dump({**p, "id": "other"})})[0] == 400
    assert site("PUT", "/api/pages/kartoon_kannadiga/yaml", {"yaml": "id: [oops"})[0] == 400
    s, n = site("POST", "/api/pages", {"id": "space_facts", "name": "Space facts"}); assert s == 200 and n["platforms"]["facebook"] == "off"
    assert site("POST", "/api/pages", {"id": "Bad Id", "name": "x"})[0] == 400
    core.save_account("space_facts", "youtube", {"refresh_token": "r", "name": "Space"})
    assert site("DELETE", "/api/pages/space_facts")[0] == 200 and "space_facts" not in core.channels() and not core.accounts("space_facts")


def test_telegram_token_is_checked_before_any_request(site):
    claim(site)
    assert site("PUT", "/api/telegram/token", {"token": "hello"})[0] == 400
    assert site("POST", "/api/telegram/pair")[0] == 400  # no token yet


def test_static_files_stay_inside_the_page(site, tmp_path, monkeypatch):
    ui = tmp_path / "ui"; ui.mkdir(); (ui / "index.html").write_text("<h1>setup</h1>"); monkeypatch.setattr(admin, "UI", ui)
    core.save_secrets(telegram="1:secret")
    for path in ("/", "/pages", "/../data/secrets.json", "/%2e%2e/data/secrets.json"):
        s, body = site("GET", path, raw=True)
        assert s == 200 and body == b"<h1>setup</h1>"


def test_deploy_key_and_jobs_repo(site, monkeypatch):
    claim(site)
    if not core.find_tool("ssh-keygen"): pytest.skip("no ssh-keygen")
    s, r = site("POST", "/api/studio/deploy-key"); assert s == 200 and r["deploy_key"].startswith("ssh-ed25519 ")
    assert stat.S_IMODE(os.stat(cloud.KEY()).st_mode) == 0o600
    assert site("PUT", "/api/studio", {"repo": "not a repo"})[0] == 400
    assert site("PUT", "/api/studio", {"repo": "git@github.com:me/reel-agents.git", "branch": "main", "git_name": "Me", "git_email": "me@users.noreply.github.com"})[0] == 200
    (core.DATA / "config.example.yaml").write_text((core.ROOT / "config.example.yaml").read_text())
    monkeypatch.setattr(core, "ROOT", core.DATA)  # like the installed app: no git checkout to fall back to
    assert cloud.settings() == {"branch": "main", "repo": "git@github.com:me/reel-agents.git", "git_name": "Me", "git_email": "me@users.noreply.github.com"}
    assert "deploy_key" in cloud.git_env()["GIT_SSH_COMMAND"]


def test_being_made_screen_and_who_records_the_voice(site):
    claim(site)
    i = core.q("INSERT INTO ideas(channel,title,body,status) VALUES('kartoon_kannadiga','t','{}','yes')")
    core.q("INSERT INTO videos(idea,channel,title,state,script,error,created) VALUES(?,?,?,?,?,?,1)", i, "kartoon_kannadiga", "Peta", "failed", "{}", "voice|broken file")
    code, d = site("GET", "/api/making"); assert code == 200 and d["voice_by"] == "cloud" and d["videos"][0]["error"] == "broken file"
    code, d = site("POST", "/api/making/1/retry"); assert code == 200 and d["videos"][0]["state"] == "voice"
    assert site("POST", "/api/making/1/retry")[0] == 400  # already moving
    assert site("PUT", "/api/studio", {"voice_by": "pi"})[1]["voice_by"] == "pi"
    assert yaml.safe_load((core.DATA / "config.yaml").read_text())["voice"]["by"] == "pi"


def test_characters_are_edited_on_the_page_form(site):
    claim(site)
    c = core.channels()["kartoon_kannadiga"]; look = c["cast"]["ajja"]
    code, p = site("PUT", "/api/pages/kartoon_kannadiga", {**c, "cast": {"narrator": {"about": "calm storyteller", "voice": "v9"}, "ajja": {"about": "grandpa", "voice": ""}}, "topics": ["Forts", " ", "Food"]})
    assert code == 200, p
    saved = core.channels()["kartoon_kannadiga"]
    assert list(saved["cast"]) == ["narrator", "ajja"] and "putti" not in saved["cast"] and saved["cast"]["narrator"]["voice"] == "v9"
    assert saved["cast"]["ajja"]["outfit"] == look["outfit"] and saved["cast"]["ajja"]["about"] == "grandpa"  # a kept character keeps its look
    assert saved["topics"] == ["Forts", "Food"]
    assert site("PUT", "/api/pages/kartoon_kannadiga", {**c, "cast": {}})[0] == 400
    assert site("PUT", "/api/pages/kartoon_kannadiga", {**c, "cast": {"Bad Name!": {}}})[0] == 400
