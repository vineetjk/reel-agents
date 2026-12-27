"""The app's own actions for Claude in the Telegram chat, served by the same tool server as the desktop (desktop.py).

That server runs in its own process while Claude answers, so anything that starts work is written to the `asks` table and done by the
bot (bot.run_asks), with the same code as the slash commands. Nothing here posts, schedules, deletes or saves: those steps end in a
Telegram card, and only the owner's button press does them."""
import html, inspect, json, re, time
from . import core, styles

S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
ASKS = ("make_ideas", "find_ideas", "show_styles", "change_video", "pause_page", "page_settings", "learn_style", "offer_post_now", "show_versions")


def plain(t): return html.unescape(re.sub(r"<[^>]+>", "", t))


def _page(page, need=True):
    chans = core.channels()
    if page in chans: return page
    if not page and len(chans) == 1: return next(iter(chans))
    if not page and not need: return ""
    raise ValueError(f"say which page: {', '.join(chans) or 'there are no pages yet'}" if not page else f"there is no page called {page}. Pages: {', '.join(chans)}")


def _video(n, states=None):
    v = core.one("SELECT * FROM videos WHERE id=?", int(n))
    if not v: raise ValueError(f"there is no video #{n}")
    if states and v["state"] not in states: raise ValueError(f"#{n} is {v['state']} now, so that can't be done to it")
    return v


def _ask(what, **args):
    core.q("INSERT INTO asks(what,args,created) VALUES(?,?,?)", what, json.dumps(args, ensure_ascii=False), time.time())


def app_status():
    from . import bot  # the bot's own summaries, so Telegram and Claude see the same thing
    studio = ("ready" if core.studio() else
              "not set up yet. Making videos needs the setup page's Video studio part: an ElevenLabs key for the voices, and Claude in the cloud, which draws each video; "
              "the files travel through the owner's private GitHub repo. Scheduling the owner's own videos works without it.")
    return f"PAGES\n{plain(bot.status())}\n\nQUEUE (video number, title, state)\n{plain(bot.queue())}\n\nVIDEO MAKING: {studio}\n\nSTYLES\n{styles.menu()}"


def make_ideas(line, page=""):
    _ask("make_ideas", page=_page(page), line=line.strip()[:1000])
    return "Started. The owner gets a few ideas with a style each in a few minutes and picks one with a button or by number. Nothing is made until they pick."


def find_ideas(page=""):
    _ask("find_ideas", page=_page(page, need=False)); return "Started. New ideas come to the owner in a few minutes, each with a button."


def show_styles(which=""):
    _ask("show_styles", which=which.strip()[:80]); return "The style pictures are on their way to the owner."


def change_video(video, request):
    _video(video, ("draft", "review", "ready")); _ask("change_video", video=int(video), request=request.strip()[:1000])
    return f"The owner gets a card for #{video} with the change. It only takes effect when they press its button."


def pause_page(page, paused):
    _ask("pause_page", page=_page(page), paused=bool(paused)); return f"{'Paused' if paused else 'Running again'}. The owner sees it in the chat."


def page_settings(request, page=""):
    _ask("page_settings", page=_page(page, need=False), request=request.strip()[:2000])
    return "The owner gets the new page settings with a Save button. Nothing changes until they press it."


def learn_style(name=""):
    _ask("learn_style", name=name.strip()[:40]); return "The owner is asked for 1 to 5 examples of the look. Tell them to send those next, then /done."


def offer_post_now(video):
    _video(video, ("ready",)); _ask("offer_post_now", video=int(video)); return f"The owner gets a Post now button for #{video}. It is posted only if they press it."


def show_versions(video):
    """Lists the looks a video was made in and sends the owner a card with a Use button on each."""
    from . import versions
    v = _video(video); kept = versions.listing(v)
    if len(kept) < 2: return f"#{video} has {'only one version' if kept else 'no kept versions yet'}, so there is nothing to pick."
    have = "\n".join(f"{versions.label(x)} · made {x['when']}" + (" · goes out now" if x["current"] else "") for x in kept)
    if v["state"] not in versions.PICKABLE: return f"{have}\n#{video} is {v['state']} now, so its version can't be switched."
    _ask("show_versions", video=int(video))
    return f"{have}\nThe owner gets these with a Use button on each. The posted video changes only if they press one; nothing is rendered again."


def tool(f, about, **props):
    need = [k for k, x in inspect.signature(f).parameters.items() if x.default is inspect.Parameter.empty]
    return {"f": f, "name": f.__name__, "description": about, "inputSchema": {"type": "object", "properties": props, "required": need, "additionalProperties": False}}


def tools():
    return [tool(app_status, "Read the owner's pages, the video queue (numbers and states), whether video making is set up, and the list of styles. Use it before answering about them."),
            tool(make_ideas, "Turn the owner's line into a few video ideas for a page; they pick one in Telegram.", line=S, page=S),
            tool(find_ideas, "Search for fresh video ideas for a page, or for every page when page is empty.", page=S),
            tool(show_styles, "Send the owner pictures of every style, or of one style by number or name.", which=S),
            tool(change_video, "Change the posting time, page, platforms or caption of a numbered video; the owner confirms on a card.", video=I, request=S),
            tool(pause_page, "Pause a page (no new videos or posts) or let it run again.", page=S, paused=B),
            tool(page_settings, "Make a new page or change a page's settings (theme, cast, posting days and times...) from the owner's words; they press Save.", request=S, page=S),
            tool(learn_style, "Start learning a new video style from examples the owner will send.", name=S),
            tool(offer_post_now, "Offer the owner a button to post a ready video now.", video=I),
            tool(show_versions, "List the versions of a numbered video (each look it was made in; a remake in a new style keeps the older ones) and send the owner a card with a Use button on each, for going back to an earlier look. Switching never re-renders.", video=I)]
