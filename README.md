# Reel agents

Your Raspberry Pi runs the studio, Claude makes the videos in the cloud, and you control everything from Telegram.

    You (Telegram) ─ approve ─► Pi ─ job ─► private GitHub repo ─► Claude in the cloud renders ─► Pi ─► you check ─► queue ─► Instagram, Facebook, YouTube

- **On the Pi:** idea, theme-guard, script and fact-check agents (`claude -p` on your Claude plan), ElevenLabs voice and music, queue, posting, results.
- **In Claude's cloud:** all video work. The Pi never renders.
- Nothing is made before you approve the idea. Nothing is queued before you approve the finished video.

## Set up once (about an hour, mostly accounts)
You need: Raspberry Pi 4 with 64-bit Raspberry Pi OS, a paid Claude plan with Claude Code, an ElevenLabs plan that allows commercial use, a GitHub account.

**1. Private GitHub repo.** Create an empty *private* repo (say `reel-agents`). On the Pi, unzip this project, then:

    cd reel-agents
    git config --global user.name "Your Name" && git config --global user.email "you@example.com"
    git init -b main && git add . && git commit -m "Reel agents"
    git remote add origin git@github.com:YOU/reel-agents.git && git push -u origin main

The Pi needs push access without a password: create a key with `ssh-keygen -t ed25519`, then add the `.pub` file in the repo's Settings > Deploy keys with write access ticked.

**2. Install:** `bash deploy/install.sh`

**3. Sign in to Claude on the Pi:** run `claude`, choose your Claude plan, finish the sign-in, then `/exit`.

**4. Claude in the cloud.** At claude.ai/code/routines create a scheduled task:
- Prompt: paste `deploy/ROUTINE_PROMPT.txt`. Repository: your `reel-agents` repo only.
- Environment: make a new one, paste `deploy/cloud-setup.sh` as the setup script, and leave network access at its default level.
- Connectors: remove all of them; it needs none.
- Trigger: API. Copy the Fire URL and token (shown once). Add no schedule.

**5. Telegram:** message @BotFather, send `/newbot`, keep the token.

**6. Connect:**

    source .venv/bin/activate
    python -m reelagents setup        # asks for the keys and pairs your Telegram
    python -m reelagents doctor       # says what still needs fixing
    python -m reelagents test-cloud   # sends one tiny real job to Claude and waits for the video

**7. Start, now and after every reboot:** `sudo systemctl enable --now reel-agents`. Logs: `journalctl -u reel-agents -f`

**8. Voices:** send the bot `/voices`, then for example `/voice kartoon_kannadiga ajja VOICE_ID`.

From here on, everything happens in Telegram.

## Connect the pages (for automatic posting)
Until a page is connected, the bot sends you each video and its caption at posting time so you can post it by hand.

**Instagram + Facebook:** make Instagram a professional account and link it to your Facebook Page. At developers.facebook.com create a Business app, add Facebook Login for Business, and switch the app to Live. In Graph API Explorer create a user token with `pages_show_list, pages_read_engagement, pages_manage_posts, instagram_basic, instagram_content_publish, instagram_manage_insights` (plus `ads_read, ads_management` if your Page role comes from Business Manager). Then: `python -m reelagents connect kartoon_kannadiga meta`

**YouTube:** in Google Cloud, enable YouTube Data API v3, create an OAuth client of type *Desktop app*, and set the consent screen to *In production* (in Testing, the sign-in expires after a week). Then: `python -m reelagents connect kartoon_kannadiga youtube`. Google keeps API uploads private until it has audited your project, so the page starts as `youtube: manual`. Request the audit, and after it passes tell the bot "post to YouTube automatically".

## Everyday use
Write normally: *make one about Channapatna toys*, *post at 8pm instead*, *use paper cutout style*, *start a new page about space facts in English*. Changes to a page are shown to you before they are saved.
Commands: `/ideas /queue /status /post 12 /pause /resume /voices /voice /here`. `/here` in a Telegram group with Topics turned on (make the bot an admin) gives every page its own topic.

## Good to know
- Page settings are in `data/channels/`, general settings in `data/config.yaml`, keys in `data/secrets.json` (readable by you only, never sent to GitHub or the cloud). Back up `data/`.
- Use your own music by putting mp3 files in `data/music/<page id>/`.
- If Claude's plan limit is reached, work pauses and is retried every 30 minutes; posting of ready videos continues.
- If the power fails during a post, the bot asks you whether it went out instead of posting twice.
- `made_for_kids` is a legal declaration to YouTube. Check it for each page.
- Tests: `pip install pytest && npm ci --prefix studio && python -m pytest tests` (they need Chrome; run them on a PC).

Licences: three.js (MIT) and Baloo Tamma 2 (SIL OFL) are included in `studio/kit`.
