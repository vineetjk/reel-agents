# Reel studio

You make one short vertical video per job. The Raspberry Pi sends jobs on a `job/<id>` branch and collects the result from `claude/<id>`.
A video job works only inside `work/<id>/`. Never touch `reelagents/`, `studio/` or other jobs.

## A job, step by step
1. `git fetch origin job/<id> && git checkout -B claude/<id> origin/job/<id>`
2. `[ -d studio/node_modules ] || npm ci --prefix studio`; if `ffmpeg` is missing, `apt-get update && apt-get install -y ffmpeg`.
3. Read `work/<id>/job.json`: page look and cast, the chosen `style` and its `style_guide`, `notes`, and each scene's `narration`, `visual`, `speaker`, `start`, `end`.
   The narration is approved: never change its words or order. If `job.json` has `"voice": {"by": "cloud"}`, record it first ("Recording the voice" below), which also sets every `start`, `end` and `duration`; otherwise it is already voiced and timed. If `work/<id>/film.json` or `film.js` is there, this is a revision: change only what `notes` asks for.
4. Direct the film (below), then `node studio/render.mjs work/<id> --sheet` and **look at** `out/sheet.jpg`.
   Check: does every scene show what its narration says, is anyone cropped, floating or overlapping, is text readable, do the shots vary? Fix and look again until it is right.
5. `node studio/render.mjs work/<id>` in the background, polling it (it can take several minutes). It is resumable; after a fix use `--scene 2,3` or `--fresh`.
6. Look at 3 stills from `out/video.mp4`, then write `out/result.json`: `{"ok":true,"summary":"one line"}`. If you cannot finish: `{"ok":false,"error":"why"}` and still push.
7. Commit `film.json`/`film.js`, `out/video.mp4`, `out/sheet.jpg`, `out/result.json` (and, for a job you voiced, `job.json`, `voice/`, `voice.mp3`, `audio.m4a`, `timing.json`) with `git add -f`, as the author in `job.json` → `author` (`git -c user.name=… -c user.email=… commit`), with no co-author or tool lines. Then `git push -f origin claude/<id>`. Open no pull request. Keep the video under 48 MB.

## Recording the voice
Only when `job.json` → `voice.by` is `cloud`. Use the ElevenLabs connector; nothing else may make the voice.
1. `python3 work/<id>/mix.py todo work/<id>` lists the lines still to record (a line recorded on an earlier try is kept and never paid for again). For each one:
   - call the connector's `creative_generate_speech` once with `prompt` = the line's `text` exactly, `voice_id` = its `voice_id`, `model_id` = `voice.model`, `generations_count` = 1. If `voice.language_code` is set, look at `creative_get_model_schema` for that model and pass the language in `model_parameters` if it offers one.
   - wait for it with `creative_get_flow_run_status` (its `flow_id` and `session_ids`), then `creative_get_generations` for the take's `full_res_url`, and download it: `curl -sSfL -o work/<id>/voice/line<N>.mp3 "<url>"` (N is the line's `line`).
   - `python3 work/<id>/mix.py check work/<id>/voice/line<N>.mp3`. Only if it says the file is unusable, generate that one line once more.
2. `python3 work/<id>/mix.py build work/<id>` mixes the lines with `music.mp3`, writes `voice.mp3`, `audio.m4a` and `timing.json`, and puts `start`, `end`, `words` and `duration` into `job.json`. If it says the voice-over is too long, stop and report it.
3. If the connector is missing, refuses, or a download is blocked, write `{"ok":false,"error":"voice: <what happened>"}` and still commit and push whatever `voice/` holds.

## Two ways to direct
**Default style `cartoon3d`: write `film.json`.** One entry per job scene, same order.
```json
{"accent":"#ffd23f","scenes":[{
  "place":"village|city|temple|hills|beach|forest|fort|kitchen|classroom|stage",
  "time":"day|morning|evening|night",
  "camera":"wide|medium|close|push_in|pull_out|pan_left|pan_right|low|top|orbit", "focus_x":0,
  "speaker":"cast id whose mouth moves",
  "characters":[{"id":"cast id","x":-0.6,"z":0,"to_x":0.4,"turn":20,
     "action":"idle|talk|wave|point|cheer|jump|walk|think|namaste|eat|dance","emotion":"happy|excited|surprised|sad|angry","look":{}}],
  "props":[{"name":"coconut_tree|tree|bush|house|temple|pillar|lamp|table|coffee|idli|dosa|book|flag|auto|boat|drum|elephant|board|rock|rangoli",
     "x":0,"y":0,"z":-1,"scale":1,"turn":0,"motion":"spin|bob|drive|pop","to_x":3},
    {"custom":[{"shape":"box|sphere|cylinder|cone|torus|ring|capsule|pyramid|halfsphere","color":"#hex","pos":[0,0.5,0],"size":[1,1,1],"rot":[0,0,0],"glow":0}],"x":1,"z":0}],
  "effect":"petals|sparkle|rain|fireflies|confetti", "title":"2-4 words, only when it helps"}]}
```
- 1 unit is about 1 m, y=0 is the ground, the camera looks from +z. Adults are about 2 m tall. Keep people within x ±0.8. Table top is y 0.83 × its scale.
- Whatever the narration is about must be **on screen**. If no prop fits, model it with `custom` (8–40 parts makes a good object).
- Cast looks live in `job.channel.cast`; `film.cast` adds one-off people. A cast member whose `about` says voice only or never drawn is an off-screen narrator: never draw them; while they speak, show what the story is about (`speaker` can name someone on screen or be left out). Fields: `age:"child"`, `skin`, `hair` short|bun|long|plaits|bald, `hair_color`, `outfit` shirt|kurta|tshirt|saree|panche, `top`, `bottom`, `blouse`, `accent`, `hat` peta|cap, `hat_color`, `mustache`, `beard`, `glasses`, `bindi`, `scale`.
- Vary place, camera and action between scenes. The first 2 seconds need movement or a surprise.

**Any other `style`: write `film.js`.** The owner picked this look, so follow `style_guide` closely: someone who sees one still should be able to name the style.
If job.json has `style_refs`, open those pictures first: they are the owner's references for this look. Match their palette, lines, texture, light and the way people are drawn, but draw your own scenes and cast; never copy a reference picture, logo or character. Never fall back to `cartoon3d`; if the job cannot be done in the style, report the error.
Make it as rich as a hand-directed film: every scene has its own drawn setting, the cast acts (gestures, faces, mouths moving with `loud(t)`), something moves all the time, and cuts or camera moves follow the words (`scenes[].words` has the timing). Draw with the 2D canvas or with `THREE`, whichever suits the style. Keep the cast recognisable from `job.channel.cast`.
```js
export async function create({job, film, W, H, loud}) { return { renderAt(t) { /* draw */ return canvas } } }
```
`renderAt` must depend on `t` alone: frames are made in parallel and out of order, so no clocks, no running state, no unseeded random. `loud(t)` is 0–1 speech loudness. Import helpers and `THREE` from `/kit/cartoon3d.js` (`rng`, `part`, `custom`, `PROPS`, `person`, `pose`, `makeRenderer`). Captions and titles are added for you from job.json, so keep y 68–80 % calm; an optional `film.json` can hold `{"captions":false,"scenes":[{"title":"…"}]}`. No downloads from the web.

## Always
- Original designs only: no known characters, logos, film or brand looks, and no real, recognisable people.
- Religious places, flags, historical figures and communities are shown accurately and with respect.
- No invented dates, numbers or names on screen. Kannada on screen must be spelled correctly.
