<p align="center"><img src="docs/assets/logo.svg" width="96" height="96" alt="Reel agents logo"></p>

<h1 align="center">Reel agents</h1>

<p align="center">Your Raspberry Pi, Mac or Linux box, run from Telegram.</p>

It does three things:

1. **Schedules your own videos** for Instagram, YouTube and Facebook.
2. **Lets you talk to Claude in Telegram** in plain words, no slash commands needed. It remembers the conversation, runs the app for you and has a shell and a desktop it can see, click and type on.
3. **Makes videos (optional):** you send one line, it replies with ideas and a style for each, and Claude makes the one you pick in the cloud.

        You (Telegram) ─► Pi ─┬─ your video ─► card ─► ✅ ─► posted on time
                              ├─ any message ─► Claude ─► answer, or a card / 🔐 question before acting
                              └─ one line ─► ideas + styles ─► you pick ─► Claude makes it ─► you approve ─► scheduled

Nothing is posted or made until you press a button.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
  <img src="docs/screenshots/overview-light.png" alt="The setup page's Overview: a checklist of setup steps and whether the agents are running">
</picture>

## Install
Works on a Mac (Apple silicon or Intel), a Raspberry Pi 4 or 5 with 64-bit Raspberry Pi OS, and Ubuntu or Debian (x64 or arm64). You also need a paid Claude plan.

**1. Install** (in a terminal on that machine, as your normal user):

    curl -fsSL https://github.com/vineetjk/reel-agents/releases/latest/download/install.sh | bash

While this repo is private, GitHub needs to know it's you. Either make a fine-grained token with read access to this repo's contents and run `GITHUB_TOKEN=github_pat_… bash install.sh`, or download `install.sh` and the file for your machine from the Releases page and run `bash install.sh --file reel-agents-linux-arm64.tar.gz`.

The installer adds ffmpeg and git (and, on Linux, a small virtual screen for Claude), installs Claude Code if it's missing, puts the app in `~/.reel-agents`, starts it now and on every boot (systemd on Linux, launchd on macOS), and prints the setup page's address.

**2. Open the setup page** at the address it printed, from this machine or any phone or computer on the same Wi-Fi. The first address holds a one-time setup code; you choose a password there. Lost it? `reel-agents setup-url` prints it again.

**3. Follow the checklist.** Each step has its own screen with instructions:
- **This machine:** checks ffmpeg, git and the rest, and gives the command for anything missing.
- **Claude Code:** paste a token from `claude setup-token` (best on a Pi), or sign in on the machine with `claude auth login`. *Test Claude* checks it.
- **Telegram:** make a bot with @BotFather, paste its token, then send the bot the pairing code shown. The agents start by themselves once it's paired.
- **Pages:** name, theme, language, posting days and times, and which platforms post automatically. *Advanced* edits the whole profile, cast included.
- **Connections:** Instagram and Facebook through a Meta app, YouTube through a Google app (both explained on the screen).
- **Video studio** (optional, only for having videos made): the jobs repo with a deploy key made for you, and Claude in the cloud, which records the voice with your ElevenLabs connector (or this machine does, with an ElevenLabs key).

From then on you run everything from Telegram. The setup page is only for changes.

| Pair your Telegram bot | Set up each page |
|---|---|
| <img src="docs/screenshots/telegram.png" alt="Telegram screen with the bot token and a pairing code"> | <img src="docs/screenshots/pages.png" alt="Pages screen with a page's name, language, audience and default look"> |
| **Connect Instagram, Facebook and YouTube** | **Video studio (dark theme)** |
| <img src="docs/screenshots/connections.png" alt="Connections screen showing each platform and the Google app form"> | <img src="docs/screenshots/video-studio-dark.png" alt="Video studio screen in the dark theme"> |

<p align="center"><img src="docs/screenshots/overview-phone.png" width="260" alt="The Overview on a phone"><br><sub>It works on a phone too.</sub></p>

Useful commands: `reel-agents service status`, `reel-agents doctor`, `reel-agents test-cloud`. Logs: `journalctl -u reel-agents -f` (Linux) or `~/Library/Logs/reel-agents.log` (macOS). **Updates:** the app checks for a new release every 6 hours. You get a Telegram message with **Update now** and a banner on the setup page; the update downloads the release for your machine, checks it against the release's checksums and restarts, keeping your settings and videos. While the repo is private, save a fine-grained GitHub token (this repo only, Contents: read-only) under **Settings › Updates**. You can still update by running the installer again. To remove: `reel-agents service uninstall`, then delete `~/.reel-agents`.

**From source instead** (for working on the code): `git clone`, then `bash deploy/install.sh`. It needs Node 20.19+ to build the setup page.

**Builds:** `.github/workflows/build.yml` tests every push and pull request and builds the app for `macos-arm64`, `macos-x64`, `linux-arm64` and `linux-x64` with PyInstaller (Linux builds use glibc 2.31, so Raspberry Pi OS 11+, Ubuntu 20.04+ and Debian 11+). Each run keeps the builds as artifacts. Pushing a tag such as `v0.3.0` (matching `reelagents/__init__.py`) publishes them as a release. The Mac builds aren't code-signed: the installer clears the download flag, but a file opened from a browser download needs right-click › Open the first time.

## Schedule your own videos
Send the video to the bot with a line such as *Mysuru Dasara facts, tomorrow 7pm, Instagram and YouTube*. You get a card with the time, page, platforms and caption: **Schedule it**, **Change**, **AI label**, or **Drop**.

- **No time given:** it takes the page's next free slot. *Now* posts straight after you press the button.
- **Your own caption:** write it in the message and say it is the caption. Otherwise Claude writes a short one from what you said (it cannot see the video).
- **Change it later:** *move #12 to Friday 6pm*, or `/edit 12 Friday 6pm`. It goes back to a card, so press Schedule again.
- **Over 20 MB:** Telegram doesn't let bots fetch bigger files. Send `/upload` and open the link on the same Wi-Fi as the Pi (up to 2 GB), or copy the file into `data/inbox/` yourself. The Pi removes files from the inbox once they are taken in, so keep your original.
- **Formats:** the Pi converts what the platforms would refuse. Limits: 3 seconds to 15 minutes, 300 MB after conversion.
- **Pi off at posting time:** up to 3 hours late it still posts; later than that it asks you.

## Talking to Claude
Just write to the bot, in English or Kannada: *what's ready to post this week?*, *make one about Channapatna toys*, *move #12 to Friday 6pm*, *how much disk space is left?*, or any question at all. Every plain message goes to Claude Code on this machine as one ongoing conversation, so it remembers what you said before; `/new` starts a fresh one. Slash commands still work as shortcuts, and `/claude …` does the same as a plain message.

Claude can read your pages, queue and styles and use the app for you: make ideas from a line, find ideas, show styles, change a video's time or caption, pause a page, change page settings, learn a new style, or offer to post a ready video. Each of these ends in the same Telegram card as the slash command, so nothing is posted, scheduled, saved or deleted until you press its button. Send any photo or file with a caption to hand it over. `/stop` ends an answer or task, `/screen` shows the desktop.

- **It asks first.** It may search the web, look at its desktop and change files in `~/claude-workspace` freely. Commands that change things, clicks, typing and opening pages come to you as **Allow / Allow the rest of this task / No**. No answer in 20 minutes means no.
- **"Allow the rest of this task" is real power:** it runs as your Pi user, which on Raspberry Pi OS can usually use `sudo`. Use it for tasks you trust, and not when Claude is reading unknown websites.
- **It cannot post by itself.** Videos it makes arrive as cards like your own.
- **Signing in to websites:** Claude never types passwords. Do it yourself on its desktop: on a PC run `ssh -L 5905:localhost:5905 USER@PI`, then open a VNC viewer on `localhost:5905`. Whatever you sign in to there, Claude can use.
- **Why a separate desktop:** Claude Code's built-in computer use works only on macOS, so this project has its own (`reelagents/desktop.py`). It needs no monitor and leaves the Pi's normal screen alone.
- It uses your Claude plan's limits. Settings are under `assistant:` in `data/config.yaml`.

## Making videos too (optional)
Ideas, scripts and posting run on your machine (Claude Code with your plan); the voice and the video are made in Claude's cloud. You need an ElevenLabs plan that allows commercial use. Set it up on the setup page under **Video studio**: the private jobs repo (with the deploy key the page makes for you, added with write access), and the scheduled task at claude.ai/code/routines (prompt from `deploy/ROUTINE_PROMPT.txt`, setup script `deploy/cloud-setup.sh`, the **ElevenLabs connector** added, API trigger). Then run `reel-agents test-cloud` once. If you'd rather record the voice on this machine, choose **This machine** under ElevenLabs voice and save your ElevenLabs key there.

**Following a video.** Each video gets one Telegram message that changes as it moves: script, voice, drawing, your OK, ready, posted, with the link to Claude's run in the cloud and the error if a step fails. `/video 12` brings it back to the bottom of the chat. The setup page shows the same under **Being made**, with **Try again**, which picks up at the step that stopped and keeps the script and every voice line already made.

**Characters and voices:** set each page's characters on the setup page under **Pages › Characters**, then send the bot `/voices` and, for example, `/voice kartoon_kannadiga narrator VOICE_ID`.

From here on, everything happens in Telegram.

**Having a video made**

1. Send one line: `/make why Mysore Pak is called Mysore Pak` (or just write it).
2. You get 3 ideas, each with a style: the one you set for that kind of video (see **Styles** below), or else the one that suits the story best.
3. Tap **Make it in …**, or **Another style** for the full list. You can also answer *2*, *2 in pixel art*, *2 in 12* (a style's number) or a look of your own such as *2 in watercolour storybook*.
4. Claude writes the script, Claude in the cloud records it with ElevenLabs and makes the video in that style. Nothing more is needed from you until the video arrives in Telegram.
5. **Approve for** the next free slot, or **Approve, another time**. You can also ask for changes to the picture or words, or a **New style** (same voice, new film).
   Every version stays: **All versions** on the card (or `/versions 12`, or the **Versions** strip on the Schedule screen) shows each look, and **Use** makes an earlier one the video that is posted, with no new render. A week after a video is posted, only the version that went out is kept.
6. It is posted at that time, and you get the link.

**Styles**

- `/styles` sends numbered pictures of every look. `/styles 12` shows one bigger with how it is drawn. A style's tile shows a sample sketch until a video is made in it, then a frame from that video.
- **Looks from finished reels:** Painted Legend, Turning World, Paper Story, Mysuru Poster, Sticker Cutout, Torn Paper 3D, Glossy 3D Toon, Oil Lamp Theatre and Fantasy 3D come with pictures from real reels, which travel with each video job.
- **Your own styles:** send `/newstyle Devotional`, then 1 to 5 videos, pictures or links that show the look, then `/done`. Claude studies them, writes how to draw that look and shows you; tap **Save**. You can also send a video with the caption *new style Devotional*. Videos and pictures work best: Instagram often blocks reading reels from a link. The references travel with each video job, so Claude in the cloud can look at them.
- **A style for each kind of video:** `/types` lists the kinds (devotional, history, festivals…) and their styles; `/types devotional 34` sets one (34 is Painted Legend). Or use the **Styles** screen on the setup page, where you can also add kinds and remove your own styles.

## Connect the pages (for automatic posting)
Until a page is connected, the bot sends you each video and its caption at posting time so you can post it by hand. Connect them on the setup page under **Connections**. Google locks API uploads as private until it has audited your project, so YouTube starts as "send to me": request the audit, and after it passes switch YouTube to automatic on the Pages screen. The terminal commands `reel-agents connect <page> meta|youtube` still work too.

## Everyday use
Write normally: *make one about Channapatna toys*, *post at 8pm instead*, *use paper cutout style*, *start a new page about space facts in English*. Changes to a page are shown to you before they are saved.
Commands (all optional; plain messages work too): `/make /styles /newstyle /types /upload /edit /claude /stop /new /screen /ideas /queue /status /post 12 /pause /resume /voices /voice /here`. `/here` in a Telegram group with Topics turned on (make the bot an admin) gives every page its own topic.

## Good to know
- Everything is in the data folder: `~/.local/share/reel-agents` on Linux, `~/Library/Application Support/reel-agents` on macOS, `data/` in a source checkout. Page settings are in `channels/`, general settings in `config.yaml`, keys in `secrets.json` (readable by you only, never sent to GitHub or the cloud or back to the browser). Back it up.
- The setup page listens on your home network (port 8090). It needs your password, but it is plain HTTP, so don't forward that port to the internet.
- By default Claude in the cloud writes new music for each video's story and adds a few sound effects with your ElevenLabs connector (setup page › Video studio › Music and sound effects, where you can turn them off). Each one uses ElevenLabs credits. To use your own music instead, choose "The page's music" and put mp3 files in `music/<page id>/` inside the data folder.
- The 3D cartoon look is directed by hand for each video, like the reels made in Claude chats: `studio/examples/channapatna/` is a short finished example, and `CLAUDE.md` › "Directing a 3D cartoon" is the method.
- If Claude's plan limit is reached, work pauses and is retried every 30 minutes; posting of ready videos continues.
- If the power fails during a post, the bot asks you whether it went out instead of posting twice.
- `made_for_kids` is a legal declaration to YouTube. Check it for each page.
- Tests: `pip install pytest && npm ci --prefix studio && python -m pytest tests` (they need Chrome; set `CHROME_PATH` if it isn't at /usr/bin/google-chrome). The setup page: `npm ci --prefix web && npm run dev --prefix web` while `python -m reelagents serve` runs. The desktop and Claude Code tests are skipped where those programs are missing.

## License
Copyright 2026 Vineet Karni. Licensed under the [Apache License 2.0](LICENSE).

`studio/kit` includes three.js (MIT) and Baloo Tamma 2 (SIL OFL), which keep their own licences.
