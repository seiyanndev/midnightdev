# Code lyrics video generator

Makes vertical 1080x1920 "code lyrics" videos for TikTok / Reels / Shorts: song lyrics rewritten as programming
syntax and typed live in a code editor, synced to the music.

Two styles (`"style"` in the song JSON):
- **macro** (default): the viral look. Extreme close-up on the cursor, huge neon Rust/Python/TS code, 3D tilt,
  depth-of-field blur, active-line band with reflection, red error squiggles, zoom-out to a terminal at the end.
  Template: `template_macro.html`.
- **wide**: a whole VS Code window on a tilted monitor, with lyrics inside strings, autocomplete popups and a terminal panel.
  Template: `template.html`.

## Main workflow
The user drops a folder in `inbox/<name>/` (audio clip + `song.txt` with lyrics) and asks for the video.
Follow the `code-lyrics-video` skill (`.claude/skills/code-lyrics-video/SKILL.md`): prepare → write code → preview → render → post kit.
On Windows, use `python` instead of `python3` in every command.

## Setup (once)
`python install.py` installs the packages and Chromium, checks ffmpeg, and downloads the speech model.

## Manual details (reference)
1. Get: song title, artist, the audio file, the clip window (start/end seconds, keep it 15–40 s), and the lyrics
   for that clip with the time each line starts. The user supplies the lyrics; don't look up copyrighted lyrics.
   - With an `.lrc` file: `python3 tools/lrc_to_song.py lyrics.lrc --audio <file> --start S --end E --title ... --artist ... --bpm N -o songs/<name>.json`,
     then add `"style": "macro"` and rewrite each line's `code` by hand (step 2).
   - Without timestamps: give each line a start time. Ask the user, or space the lines one per bar (`4*60/bpm` s) as a draft.
2. **Rewrite every lyric line as code yourself** and put it in `"code"`. This is what makes the videos good:
   - Keep every word of the lyric, in order, so it can still be read/sung along. Turn words into snake_case identifiers
     and join them with code syntax: `.method(`, `::`, `(…)`, `, `, `>=`, `&&`, `?;`, `|x|`, `-> Type`.
   - Long lyric lines get split into 2 code lines (e.g. `you::said(youd_call_me_back)` / `.you_never(did);`), each with its own time.
   - Mix the shapes: method chains starting with `.`, `Type::Name` paths, `Err(...)`, `if ... {`, `let x = ...`, closures.
   - Names of people/places/months → PascalCase types or `"strings"`. Emotional words → `Err(...)`, `panic!`, `.unwrap()`.
   - Mark 2–3 painful words with `"error": "the_identifier"` (red squiggle). Set `"autoErrors": false` when you do this.
   - Set `"print"` on the final line to show it as program output in the terminal at the end.
   - `indent` (0–4) makes the staircase shape. Indent `.method` continuation lines one more than the line above.
   (If `code` is missing, the template auto-generates one, but hand-written lines look much better.)
3. Preview: `python3 render.py songs/<name>.json --preview 2,8,14` → look at the PNGs in `out/`. Fix timing, code and indents.
4. Render: `python3 render.py songs/<name>.json` → `out/<name>.mp4`. The macro style takes ~13 s of render per second of video at 30 fps.

## Moods and music reaction (macro)
- `"mood": "heartbreak"` fills in defaults: ember theme, slow camera with a soft pulse, no particles (`"particles": "dust"` adds floating dust),
  close-up ending (`"ending": "closeup"`: no zoom-out, the camera settles on the last lyric and fades, `"fadeOut"` seconds).
- `"mood": "devotion"`: steady, certain love ("I'll always be there"). Magnolia theme (blush/cream on plum), calm camera,
  firm beat pulse, close-up ending where the last line brightens and holds (`"endGlow"`) before the fade.
- `"mood": "yearning"`: wanting someone you don't have yet (crush, pining, "pick me"). Violet theme (hot pink/violet), the
  strongest beat pulse, a small punch on drum hits, camera slowly leans in (`"leanIn"`), close-up ending with glow.
  Put `"flash": true` on the hook lines: they glow up as they start typing.
- `"mood": "unraveled"`: toxic, anxious, falling apart. Toxin theme (acid green), uneasy swaying camera, red/cyan
  glitches on drum hits and right after each error line (`"glitch"`), and the last line glitches out and cuts to black
  (`"glitchOut"` seconds). Leave the final line unfinished (e.g. `never_be(`) for the cut.
- `"mood": "hopeful"`: low to hopeful ("I'll get through this"). Dusk theme (pale blue + starlight gold on navy), soft
  camera. Set `"riseAt"` to the second the song turns hopeful: from there a warm glow fades in, the edges lift and the
  code brightens (`"riseDur"` seconds, default 3.5). Flash the turning line.
- `"mood": "giddy"`: light, happy, butterflies ("you make me smile"). Honey theme (peach, coral, cream on warm brown),
  a warm glow from the very start (`"warmth"`, 0..1), and the code hops up on each beat (`"bounce"`). Close-up ending
  with glow. Flash the chorus's first line.
- `"mood": "groove"`: confident, flirty, retro night-out love songs. Retro theme (hot magenta, cyan, sunset orange on
  deep purple), the camera sways side to side on the beat (`"swing"`, needs `bpm`), close-up ending with glow.
  `"lightsOut": [seconds]` cuts the screen dark for a moment, then the neon comes back with a glow surge (e.g. on "kill the lights").
- `"mood": "dreamy"`: hazy, lovesick daydream (indie/dream pop, secret crush). Haze theme (lavender, mint, pink on
  dusky navy), pastel haze drifting over the code (`"haze"`, 0..1), the camera floats (`"float"`), close-up ending.
- `"mood": "sinister"`: dark, gothic, menacing (devil, poison, violence). Noir theme (blood red, bone white, ash on
  black), slow heavy camera, a candle-like flicker (`"flicker"`), and at the close-up ending the last line's reflection
  turns clear like a mirror (`"mirror"`).
- `"mood": "sleepless"`: hushed 3 AM lo-fi / bedroom pop (late-night calls, half asleep, quietly sad). Lofi theme
  (moonlight blue + lamp amber + dusty rose on slate), faint film grain (`"grain"`), slow drowsy camera.
  Anything set in the JSON overrides the preset. Add new moods to `MOODS` in `template_macro.html`.
- `"energy"` (written by `tools/energy.py`, run automatically by prepare.py) makes the pulse, glow, camera sway, vignette and
  dust follow the song's loudness and drum hits. `"reactive": 0` turns that off. Older song files: run `python3 tools/energy.py songs/<name>.json`.
- Instrumental parts: fill them with terminal lines (`"term": true`, `indent` 0), e.g. `$ cargo run --bin <song>`,
  `   Compiling …`, `warning: …`, `error: …`, `     Running …`, one per bar, timed to the beat, with short `d` so they
  stream out. They show as console output (green/yellow/red labels, no line numbers). Keep them under ~26 characters.
- Story moments (any mood): `"notify": [{"t": 30.4, "title": "Incoming call", "body": "03:00 AM", "dur": 2.6}]` (add `"kind": "event"` for a calendar alert or `"kind": "message"` for a text message) slides a phone
  notification in from the top (with a buzz); `"blink": [seconds]` closes the screen like heavy eyelids and opens it again
  (e.g. on "half asleep"). Vocalising ("oh oh oh") can be typed as a counted loop: `for _ in 0..8 { oh!() }`.
- Every video shows a small, faint `@midnight_devvv` in the lower right (`WATERMARK` in `template_macro.html`).
  `"watermark": "other text"` changes it for one song, `"watermark": ""` hides it.
- `"subtitles": true` shows the plain lyric under the code, words lighting up as they're typed (off by default).
  Split parts of one lyric line carry `"cont": true` so they show as one phrase.

## Song JSON (macro)
```json
{
  "style": "macro", "title": "Midnight Commit", "artist": "demo track",
  "lang": "rust",                 // rust | python | js  (sets header line, file extension, keywords)
  "theme": "neon",                // neon | ember | ice | magnolia | violet | toxin | dusk | honey | retro | haze | noir | lofi
  "audio": "songs/demo_beat.wav", "audioStart": 0,   // audioStart = second in the audio where the clip starts
  "bpm": 88, "beatOffset": 0,     // zoom pulse on the beat (optional)
  "duration": 25,                 // optional; default = last line + 3.5 s outro
  "outro": 3.2,                   // seconds for the zoom-out to the terminal
  "autoErrors": false,
  "camera": { "zoom": 1, "roll": -5, "yaw": -16, "pitch": 14, "pulse": 1 },
  "header": ["use demo_track::MidnightCommit;", "fn midnight_commit() -> Heart {"],   // optional, typed during intro
  "lines": [
    { "t": 1.10, "code": "its_2am.and(the_screen)", "indent": 1 },
    { "t": 2.46, "code": ".is(all_ive_got);", "indent": 1 },
    { "t": 16.1, "code": ".just::falls_apart()?;", "indent": 2, "error": "falls_apart" },
    { "t": 20.2, "code": "letting_you_go);", "indent": 3, "print": "so I commit to letting you go" }
  ]
}
```
- `t` = when typing starts (seconds into the clip). Start ~0.1 s before the words are sung. `d` = typing duration (optional).
- The header (`use artist::Title; fn title() -> Heart {`) types itself in before the first line. Leave ~1 s for it.

Wide-style fields (`as`, `text`, `suggest`, …) are covered in the first demo: `songs/demo.json`.

## Copyright
Only use songs the user has rights to (their own, royalty-free, AI-generated, or licensed). Commercial songs
get Content ID claims on YouTube and get muted on TikTok. Never fetch or type out copyrighted lyrics yourself.

## Files
- `tools/fetch_audio.py <youtube link>` downloads a song's audio into `inbox/<name>/audio.mp3` and starts its song.txt.
- `render.py` runs headless Chromium frame by frame and pipes the frames to ffmpeg, then adds the audio. `--preview`, `--fps`, `--from/--to`.
- `tools/lrc_to_song.py` converts `.lrc` to a song JSON. `tools/make_demo_beat.py` makes a royalty-free test beat.
- `songs/demo_macro.json` is the reference example of the macro style.
