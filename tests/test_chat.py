"""Plain Telegram messages are a conversation with Claude, which can use the app; slash commands, number picks and open questions still work as before."""
import json
from reelagents import apptools, assistant, bot, brain, core, desktop, own, pipeline as pl, stylelab, telegram as tg
from tests.test_flow import env  # noqa: F401
from tests.test_make import THREE, ready


def chat(monkeypatch):
    talked = []; monkeypatch.setattr(assistant, "start", lambda t: talked.append(t))
    monkeypatch.setattr(brain, "ask", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no routing call to Claude")))
    monkeypatch.setattr(bot, "background", lambda f, *a, cid=None: f(*a)); return talked


def say(t, thread=None): bot.on_message({"text": t, "chat": {}, **({"message_thread_id": thread} if thread else {})})


def test_plain_messages_go_to_claude(env, monkeypatch):
    _, sent = env; talked = chat(monkeypatch)
    say("hi, what can you do?"); say("why is the sky blue"); assert talked == ["hi, what can you do?", "why is the sky blue"]
    core.set_kv("chat", 5); core.set_kv("topic:5:kartoon_kannadiga", 9); say("anything ready?", thread=9)
    assert talked[-1] == "(Sent in the Telegram topic of the page kartoon_kannadiga.) anything ready?"
    say("/queue"); say("/status"); assert len(talked) == 3 and "pipeline is empty" in sent[-2][1]["text"]
    say("/claude check the disk"); assert talked[-1] == "check the disk"
    say("/new"); assert core.kv("session") is None and "fresh conversation" in sent[-1][1]["text"]


def test_number_picks_and_questions_still_come_first(env, monkeypatch):
    _, sent = env; talked = chat(monkeypatch); ready(monkeypatch)
    say("/make why Mysore Pak is called that"); say("2 in pixel art"); assert not talked and core.one("SELECT style FROM videos")["style"] == "pixel"
    core.set_kv("waiting", ["istyle", 1]); say("watercolour"); assert not talked
    stylelab.start("Devotional"); monkeypatch.setattr(stylelab, "add_text", lambda t: None); say("warm golden light"); assert not talked


def test_claude_has_the_app_tools(env, monkeypatch):
    names = {t["name"] for t in apptools.tools()}
    listed = desktop.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert names <= {t["name"] for t in listed} and set(apptools.ASKS) | {"app_status"} == names
    cmd = assistant.command("t", "sess1"); allowed = cmd[cmd.index("--allowedTools") + 1].split(",")
    assert all(f"mcp__pi__{n}" in allowed for n in names) and "Bash" not in allowed and cmd[-2:] == ["--resume", "sess1"]
    guide = cmd[cmd.index("--append-system-prompt") + 1]; assert "app_status" in guide and "GitHub" in guide
    for t in listed: assert not set(t["inputSchema"]["required"]) - set(t["inputSchema"]["properties"])


def call(name, **args):
    r = desktop.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
    return r.get("isError", False), r["content"][0]["text"]


def test_app_actions_run_once_through_the_bot(env, monkeypatch):
    _, sent = env; chat(monkeypatch); made = []
    monkeypatch.setattr(brain, "ideas_from", lambda c, t: made.append(t) or json.loads(json.dumps(THREE)))
    err, text = call("app_status"); assert not err and "<b>" not in text and "Kartoon" in text and "VIDEO MAKING: ready" in text
    err, text = call("make_ideas", line="Channapatna toys"); assert not err and not made  # nothing runs in the tool's own process
    assert call("make_ideas", line="x", page="nope")[0] and call("change_video", video=99, request="8pm")[0]
    bot.run_asks(); bot.run_asks(); assert made == ["Channapatna toys"] and any("1. <b>Idea 1" in k.get("text", "") for _, k in sent)
    call("pause_page", page="kartoon_kannadiga", paused=True); bot.run_asks(); assert core.channels()["kartoon_kannadiga"]["paused"]


def test_post_now_waits_for_the_button(env, monkeypatch):
    _, sent = env; chat(monkeypatch); posted = []
    monkeypatch.setattr(pl, "start_posting", lambda v, c: posted.append(v["id"]))
    v = core.q("INSERT INTO videos(channel,title,state,created) VALUES('kartoon_kannadiga','Peta','ready',0)")
    assert call("offer_post_now", video=v) == (False, f"The owner gets a Post now button for #{v}. It is posted only if they press it.")
    bot.run_asks(); assert not posted and [b["callback_data"] for b in sent[-1][1]["reply_markup"]["inline_keyboard"][0]] == [f"vid:now:{v}", f"vid:later:{v}"]
    assert bot.on_button(f"vid:later:{v}") == "Left as it was" and not posted
    assert bot.on_button(f"vid:now:{v}") == "Posting now" and posted == [v]
    core.set_video(v, state="posted"); assert bot.on_button(f"vid:now:{v}") == "Already handled" and posted == [v]
    assert call("offer_post_now", video=v)[0]  # not ready any more


def test_video_making_not_set_up_is_explained(env, monkeypatch):
    _, sent = env; core.save_secrets(cloud=None)
    assert "VIDEO MAKING: not set up" in call("app_status")[1] and "GitHub" in call("app_status")[1]
    try: pl.need_studio(); assert False
    except RuntimeError as e: assert "setup page › Video studio" in str(e) and "your own videos" in str(e)
