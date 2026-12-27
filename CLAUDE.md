# Reel studio

You make one short vertical video per job. The Raspberry Pi sends jobs on a `job/<id>` branch and collects the result from `claude/<id>`.
A video job works only inside `work/<id>/`. Never touch `reelagents/`, `studio/` or other jobs.

## A job, step by step
1. `git fetch origin job/<id> && git checkout -B claude/<id> origin/job/<id>`
2. `[ -d studio/node_modules ] || npm ci --prefix studio`; if `ffmpeg` is missing, `apt-get update && apt-get install -y ffmpeg`.
3. Read `work/<id>/job.json`: page look and cast, the chosen `style` and its `style_guide`, `notes`, and each scene's `narration`, `visual`, `speaker`, `start`, `end`.
   The narration is approved: never change its words or order. If `job.json` has `"voice": {"by": "cloud"}`, record it first ("Recording the voice" below), which also sets every `start`, `end` and `duration`; otherwise it is already voiced and timed. If `work/<id>/film.json` or `film.js` is there, this is a revision: change only what `notes` asks for.
   Then, if `job.json` → `sound` asks for story music or sound effects, make them ("Making the music and sound effects" below). The sound comes before the picture, because the picture follows it: words, beats and effects set the timing of every move.
4. Direct the film (below). Check it in rounds before the full render:
   - `node studio/render.mjs work/<id> --sheet` → `out/sheet.jpg` (2 frames per scene), and
   - `node studio/render.mjs work/<id> --at 0.6,3.2,7.9,…` → `out/stills.jpg`: 8–12 key moments (the hook, each word card, each gag, the end card).
   **Look at them.** Does every scene show what its words say, is anyone cropped, floating, inside a prop or hidden behind someone, is the text readable and clear of faces, do the shots vary, do the faces read well? Fix and look again: plan on 3 or 4 rounds, as a careful animator would.
5. `node studio/render.mjs work/<id>` in the background, polling it (it can take several minutes). It is resumable; after a fix use `--scene 2,3` or `--fresh`.
6. `node studio/render.mjs work/<id> --strip` and look at `out/strip.jpg` (40 frames of the finished video): no black or broken frames, the story reads from left to right. Then write `out/result.json`: `{"ok":true,"summary":"one line"}`. If you cannot finish: `{"ok":false,"error":"why"}` and still push.
7. Commit `film.json`/`film.js`, `out/video.mp4`, `out/sheet.jpg`, `out/result.json` (and, for a job you voiced, `job.json`, `voice/`, `voice.mp3`, `audio.m4a`, `timing.json`; for sound you made, `music.mp3`, `sfx/`, `sfx.json`, `audio.m4a`) with `git add -f`, as the author in `job.json` → `author` (`git -c user.name=… -c user.email=… commit`), with no co-author or tool lines. Then `git push -f origin claude/<id>`. Open no pull request. Keep the video under 48 MB.

## Recording the voice
Only when `job.json` → `voice.by` is `cloud`. Use the ElevenLabs connector; nothing else may make the voice.
1. `python3 work/<id>/mix.py todo work/<id>` lists the lines still to record (a line recorded on an earlier try is kept and never paid for again). For each one:
   - call the connector's `creative_generate_speech` once with `prompt` = the line's `text` exactly (keep its voice directions in square brackets, like `[curious]` or `[chuckles]`, and its punctuation: they are how the line is performed), `voice_id` = its `voice_id`, `model_id` = `voice.model`, `generations_count` = 1. If `voice.language_code` is set, look at `creative_get_model_schema` for that model and pass the language in `model_parameters` if it offers one.
   - wait for it with `creative_get_flow_run_status` (its `flow_id` and `session_ids`). Its `generation_links` give a `download_url` and a `fallback_download_url`: download with `curl -sSfL -o work/<id>/voice/line<N>.mp3 "<url>"` (N is the line's `line`), and if one host is blocked, use the other. Its `media[].words` are the take's word timings: save that list as it is to `work/<id>/voice/line<N>.words.json`, so the captions follow the real voice.
   - `python3 work/<id>/mix.py check work/<id>/voice/line<N>.mp3`. Don't trim the take: the studio adds the breath before the first word and between lines. Only if it says the file is unusable, generate that one line once more.
2. `python3 work/<id>/mix.py build work/<id>` mixes the lines with `music.mp3`, writes `voice.mp3`, `audio.m4a` and `timing.json`, and puts `start`, `end`, `words` and `duration` into `job.json`. If it says the voice-over is too long, stop and report it.
3. If the connector is missing, refuses, or a download is blocked, write `{"ok":false,"error":"voice: <what happened>"}` and still commit and push whatever `voice/` holds.

## Making the music and sound effects
Only when `job.json` → `sound` asks for it, after the voice is in place (`job.json` has a `duration`). Use the ElevenLabs connector. Every generation spends the owner's ElevenLabs credits: make each thing once (`generations_count` 1), and try a failed one at most once more.
1. **Music**, when `sound.music` is `story`: music written for this one video. Look at `creative_get_model_schema` for `sound.music_model` (node_type `music`) first, then call `creative_generate_in_flow` with that model, node_type `music`, instrumental, and a length of the video's `duration` rounded up plus 1 second. Write the prompt like a composer's brief: `sound.music_style` (the page's taste) and `sound.music_mood` (this story), a tempo in BPM, the instruments, how it changes with the story (quiet and light under the talking, a lift at the payoff), "no vocals, original melody" and "a clean ending on a final hit". Wait for it (`creative_get_flow_run_status`), download it over `music.mp3` (`download_url`, or `fallback_download_url` if that host is blocked) (the page's bed that came with the job is the fallback), and `python3 work/<id>/mix.py check work/<id>/music.mp3`.
   `bed`: keep the `music.mp3` that came with the job. `off`: delete `music.mp3`.
2. **Sound effects**, for each entry of `sound.sfx` (`scene` is the scene's index, `idea` what it should be): `creative_generate_in_flow` with `sound.sfx_model`, node_type `sfx`, 1.5–4 seconds, prompt = the idea plus "short and clean, no music, no speech". Download to `work/<id>/sfx/<n>.mp3`. Choose when it plays from that scene's `words` timing and the moment it belongs to, and list it in `sfx.json`: `[{"file":"sfx/1.mp3","at":10.45,"gain":0.6}]`. Keep effects under the voice: gain 0.4–0.8, never on top of a key word. The film should show what makes the sound.
3. `python3 work/<id>/mix.py sound work/<id>` makes `audio.m4a` again from the voice, the music (it ducks while someone speaks) and the effects.
4. If the connector is missing or refuses, carry on with what you have (the bed, no effects) and say so in `result.json` → `summary`. Sound never stops a video.

## Two ways to direct
**Default style `cartoon3d`: write `film.js` with the smooth 3D cartoon kit** (below, "Directing a 3D cartoon"). This is how the page's best reels were made by hand.
`film.json` (the quick form below) still plays when there is no `film.js`; use it only to revise an older job that already has one.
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

## Directing a 3D cartoon
Write `work/<id>/film.js` by hand for this one story, the way an animator would: 300–700 lines is normal. Read `studio/examples/channapatna/film.js` first: a short finished example of the whole method (don't reuse its story or sets). Import everything from `/kit/toon3d.js`:
```js
import {THREE, makeRenderer, stage, camera, character, pose, act, walk, beat, pulse, pop, smooth, mix, clamp, rng,
  M, add, G, SPH, cap, cyl, lathe, tube, rbox, extrude, floorArt, sign, hills, palm, house, clouds, bunting, flowers, shower, pedestal, face,
  bigText, pill, endCard, v} from '/kit/toon3d.js';
export async function create({job, film, W, H, loud, beats}) {
  const R = makeRenderer(W, H), st = stage(R, {time: 'day'}), S = st.scene, cam = camera(W, H);
  // build every scene's set, props and cast once here; in renderAt only move, show and hide them
  return { renderAt(t) { /* … */ cam.lookAt(0, 2.45, 0); R.render(S, cam); return R.domElement },
           overlay(g, t) { /* word cards, hook line, end card */ } };
}
```
**Sound first.** `job.scenes[]` has `start`, `end`, `speaker` and `words` (`w`, `t0`, `t1`); `beat(t)` counts the music's beats (from `beats.json`, written by render.mjs) and `pulse(t)` is 1 on each beat. Make moves land on them: dancing and bobbing on the beat, a prop popping in on its word, a cut or a zoom kick on a strong beat or a key word, the sky or colours changing at a new part of the music. An effect in `sfx.json` needs the thing that makes it on screen at that moment.
**Cast.** `character(job.channel.cast[id])` builds a person with bending arms and legs, eyes with highlights that blink, brows, a mouth with teeth and tongue, and their clothes, peta, plaits, glasses or moustache. Add `c.g` to the scene. Each frame call `pose(c, t, {p, x, z, ry, mouth: loud(t, id), look, emotion, hop, off})` to dance or talk to the beat (`p`: swing, up, clap, hip, pump, showR, showL, stop, wave, point, namaste, think, talk, shrug), or `act(c, t, {hands: [v(…), v(…)], feet, mouth, look, lean, roll, emotion})` for exact acting (holding a gift, covering a mouth, pointing at a prop). `walk()` moves them across. `loud(t, id)` moves only the speaker's mouth; give everyone a different `off` so they don't move as one. Keep them recognisable from `job.channel.cast` in every scene; a cast member whose `about` says voice only or never drawn is an off-screen narrator and is never drawn. You may add one-off people (a Santa, an auto driver) built the same way, with your own additions on `c.head`, `c.T` or the hands.
**Sets and props.** `stage()` gives sky, ground, sun with soft shadows, rim light and room reflections; `st.setTime('evening', k, 'day')` blends to another light. Give every scene its own place, built from the kit's scenery (`floorArt` rangoli, `palm`, `house`, `hills`, `clouds`, `bunting`, `flowers`, `sign` boards with Kannada, `pedestal`) and your own models. Whatever the words are about must be on screen and modelled with care from `lathe`, `tube`, `rbox`, `extrude` and spheres: 15–60 parts, true to the real thing (a Mysore peta's folds, a steel tumbler, a Channapatna toy's lacquer stripes), often with a cartoon `face()` when it is fun. Squash and stretch them a little on the beat; `pop()` them in.
**Camera.** `camera()` is 35° for 9:16. Most shots sit about 11–13 m back at eye height 2.4–2.7 looking at y ≈ 2.45; push in for a reaction, drift sideways slowly, never cut mid-word. The first 2 seconds need movement or a surprise.
**On top.** In `overlay(g, t)` draw the 2D layer with `bigText` (outlined text with depth; Kannada works), `pill` and `endCard`: a hook line at the top in the first seconds, big word cards that pop in on the word and change to the accent colour when it repeats, a short English line under a Kannada word when it helps people from outside Karnataka, and in the last 2–3 seconds an end card with the question or tag line for viewers and the page's handle (`@` + `job.channel.name` in lower case). If you draw your own words like this, write `film.json` = `{"captions":false}` so the plain captions are left out; otherwise keep y 68–80 % calm for them. Text stays clear of faces.
**Rules.** `renderAt` must depend on `t` alone: no clocks, no running state, no `Math.random` (use `rng('seed')`). Build all meshes in `create`, only change positions, scales, colours and visibility in `renderAt`. No downloads from the web.

**Any other `style`: write `film.js`.** The owner picked this look, so follow `style_guide` closely: someone who sees one still should be able to name the style.
If job.json has `style_refs`, open those pictures first: they are the owner's references for this look. Match their palette, lines, texture, light and the way people are drawn, but draw your own scenes and cast; never copy a reference picture, logo or character. Never fall back to `cartoon3d`; if the job cannot be done in the style, report the error.
Make it as rich as a hand-directed film: every scene has its own drawn setting, the cast acts (gestures, faces, mouths moving with `loud(t, id)`), something moves all the time, and cuts or camera moves follow the words (`scenes[].words` has the timing) and the music's beat (`beats.bpm`, `beats.beats`). Draw with the 2D canvas or with `THREE`, whichever suits the style. Keep the cast recognisable from `job.channel.cast`.
```js
export async function create({job, film, W, H, loud, beats}) { return { renderAt(t) { /* draw */ return canvas }, overlay(g, t) { /* optional 2D layer */ } } }
```
`renderAt` must depend on `t` alone: frames are made in parallel and out of order, so no clocks, no running state, no unseeded random. `loud(t)` is 0–1 speech loudness. Import helpers and `THREE` from `/kit/toon3d.js` (see above) or `/kit/cartoon3d.js` (`rng`, `part`, `custom`, `PROPS`, `person`, `pose`, `makeRenderer`). Captions and titles are added for you from job.json, so keep y 68–80 % calm; an optional `film.json` can hold `{"captions":false,"scenes":[{"title":"…"}]}`. No downloads from the web.

## Always
- Original designs only: no known characters, logos, film or brand looks, and no real, recognisable people.
- Religious places, flags, historical figures and communities are shown accurately and with respect.
- No invented dates, numbers or names on screen. Kannada on screen must be spelled correctly.
