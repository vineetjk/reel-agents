# Reel agents

Your Raspberry Pi, run from Telegram. It does three things:

1. **Schedules your own videos** for Instagram, YouTube and Facebook.
2. **Gives you Claude Code on the Pi**, with a shell and a desktop it can see, click and type on.
3. **Makes videos (optional):** you send one line, it replies with ideas and a style for each, and Claude makes the one you pick in the cloud.

        You (Telegram) ─► Pi ─┬─ your video ─► card ─► ✅ ─► posted on time
                              ├─ /claude … ─► Claude Code ─► 🔐 asks before acting ─► answer
                              └─ one line ─► ideas + styles ─► you pick ─► Claude makes it ─► you approve ─► scheduled

Nothing is posted or made until you press a button.

## Set up (parts 1 and 2)
You need a Raspberry Pi 4 or 5 with 64-bit Raspberry Pi OS and a paid Claude plan with Claude Code.

**1. Get the code and install.** This repo is private, so the Pi needs access: run `ssh-keygen -t ed25519`, then add the `.pub` file under the repo's Settings > Deploy keys (tick write access if you want part 3).

    git clone git@github.com:vineetjk/reel-agents.git && cd reel-agents
    bash deploy/install.sh

**2. Sign in to Claude on the Pi:** run `claude`, choose your Claude plan, finish the sign-in, then `/exit`.

**3. Telegram:** message @BotFather, send `/newbot`, keep the token. Then:

    source .venv/bin/activate
    python -m reelagents setup     # press Enter to skip the two studio questions
    python -m reelagents doctor    # says what still needs fixing

**4. Start, now and after every reboot:** `sudo systemctl enable --now reel-agents`. Logs: `journalctl -u reel-agents -f`

**5. Connect Instagram and YouTube:** see "Connect the pages" below.

To update later: `git pull && bash deploy/install.sh`

## Schedule your own videos
Send the video to the bot with a line such as *Mysuru Dasara facts, tomorrow 7pm, Instagram and YouTube*. You get a card with the time, page, platforms and caption: **Schedule it**, **Change**, **AI label**, or **Drop**.

- **No time given:** it takes the page's next free slot. *Now* posts straight after you press the button.
- **Your own caption:** write it in the message and say it is the caption. Otherwise Claude writes a short one from what you said (it cannot see the video).
- **Change it later:** *move #12 to Friday 6pm*, or `/edit 12 Friday 6pm`. It goes back to a card, so press Schedule again.
- **Over 20 MB:** Telegram doesn't let bots fetch bigger files. Send `/upload` and open the link on the same Wi-Fi as the Pi (up to 2 GB), or copy the file into `data/inbox/` yourself. The Pi removes files from the inbox once they are taken in, so keep your original.
- **Formats:** the Pi converts what the platforms would refuse. Limits: 3 seconds to 15 minutes, 300 MB after conversion.
- **Pi off at posting time:** up to 3 hours late it still posts; later than that it asks you.

## Claude Code on the Pi
`/claude check how much disk space is left`, `/claude trim the first 3 seconds off clip.mp4 and suggest it for tomorrow 7pm`, or just say what you want done on the Pi. Send any photo or file with a caption to hand it over. `/stop` ends the task, `/new` starts a fresh conversation, `/screen` shows the desktop.

- **It asks first.** It may search the web, look at its desktop and change files in `~/claude-workspace` freely. Commands that change things, clicks, typing and opening pages come to you as **Allow / Allow the rest of this task / No**. No answer in 20 minutes means no.
- **"Allow the rest of this task" is real power:** it runs as your Pi user, which on Raspberry Pi OS can usually use `sudo`. Use it for tasks you trust, and not when Claude is reading unknown websites.
- **It cannot post by itself.** Videos it makes arrive as cards like your own.
- **Signing in to websites:** Claude never types passwords. Do it yourself on its desktop: on a PC run `ssh -L 5905:localhost:5905 USER@PI`, then open a VNC viewer on `localhost:5905`. Whatever you sign in to there, Claude can use.
- **Why a separate desktop:** Claude Code's built-in computer use works only on macOS, so this project has its own (`reelagents/desktop.py`). It needs no monitor and leaves the Pi's normal screen alone.
- It uses your Claude plan's limits. Settings are under `assistant:` in `data/config.yaml`.

## Part 3, optional: make videos too
Text agents, voice and posting run on the Pi; all video work happens in Claude's cloud. You also need an ElevenLabs plan that allows commercial use.

**1. Pushing:** the Pi sends jobs through this private repo, so its deploy key needs write access. Set your name for the commits: `git config --global user.name "Your Name"` and `git config --global user.email you@example.com`.

**2. Claude in the cloud.** At claude.ai/code/routines create a scheduled task:
- Prompt: paste `deploy/ROUTINE_PROMPT.txt`. Repository: your `reel-agents` repo only.
- Environment: make a new one, paste `deploy/cloud-setup.sh` as the setup script, and leave network access at its default level.
- Connectors: remove all of them; it needs none.
- Trigger: API. Copy the Fire URL and token (shown once). Add no schedule.

**3. Connect** (in the project folder, with `.venv` active):

    python -m reelagents setup        # now fill in ElevenLabs and the Fire URL
    python -m reelagents doctor
    python -m reelagents test-cloud   # sends one tiny real job to Claude and waits for the video
    sudo systemctl restart reel-agents

**4. Voices:** send the bot `/voices`, then for example `/voice kartoon_kannadiga ajja VOICE_ID`.

From here on, everything happens in Telegram.

**Having a video made**

1. Send one line: `/make why Mysore Pak is called Mysore Pak` (or just write it).
2. You get 3 ideas, each with the style that would suit it best.
3. Tap **Make it in …**, or **Another style** for the full list. You can also answer *2*, *2 in pixel art*, or a look of your own such as *2 in watercolour storybook*. `/styles` explains all 33.
4. Claude writes the script, ElevenLabs records it, and Claude in the cloud makes the video in that style. Nothing more is needed from you until the video arrives in Telegram.
5. **Approve for** the next free slot, or **Approve, another time**. You can also ask for changes to the picture or words, or a **New style** (same voice, new film).
6. It is posted at that time, and you get the link.

## Connect the pages (for automatic posting)
Until a page is connected, the bot sends you each video and its caption at posting time so you can post it by hand.

**Instagram + Facebook:** make Instagram a professional account and link it to your Facebook Page. At developers.facebook.com create a Business app, add Facebook Login for Business, and switch the app to Live. In Graph API Explorer create a user token with `pages_show_list, pages_read_engagement, pages_manage_posts, instagram_basic, instagram_content_publish, instagram_manage_insights` (plus `ads_read, ads_management` if your Page role comes from Business Manager). Then: `python -m reelagents connect kartoon_kannadiga meta`

**YouTube:** in Google Cloud, enable YouTube Data API v3, create an OAuth client of type *Desktop app*, and set the consent screen to *In production* (in Testing, the sign-in expires after a week). Then: `python -m reelagents connect kartoon_kannadiga youtube`. Google locks API uploads as private until it has audited your project, so the page starts as `youtube: manual`: at posting time the bot sends you the video and caption to post by hand. Request the audit, and after it passes tell the bot "post to YouTube automatically".

## Everyday use
Write normally: *make one about Channapatna toys*, *post at 8pm instead*, *use paper cutout style*, *start a new page about space facts in English*. Changes to a page are shown to you before they are saved.
Commands: `/make /styles /upload /edit /claude /stop /new /screen /ideas /queue /status /post 12 /pause /resume /voices /voice /here`. `/here` in a Telegram group with Topics turned on (make the bot an admin) gives every page its own topic.

## Good to know
- Page settings are in `data/channels/`, general settings in `data/config.yaml`, keys in `data/secrets.json` (readable by you only, never sent to GitHub or the cloud). Back up `data/`.
- Use your own music by putting mp3 files in `data/music/<page id>/`.
- If Claude's plan limit is reached, work pauses and is retried every 30 minutes; posting of ready videos continues.
- If the power fails during a post, the bot asks you whether it went out instead of posting twice.
- `made_for_kids` is a legal declaration to YouTube. Check it for each page.
- Tests: `pip install pytest && npm ci --prefix studio && python -m pytest tests` (they need Chrome; run them on a PC). The desktop and Claude Code tests are skipped where those programs are missing.

Licences: three.js (MIT) and Baloo Tamma 2 (SIL OFL) are included in `studio/kit`.
