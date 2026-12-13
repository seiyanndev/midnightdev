---
name: code-lyrics-video
description: Make a vertical "code lyrics" video (lyrics rewritten as code, typed in a close-up code editor, synced to the song) from a song folder in inbox/. Use when the user says "make the video", "process inbox", "new song in inbox", or gives a folder with audio + lyrics.
---

# Make a code-lyrics video from inbox/<name>

If the user pastes a YouTube / YouTube Music link instead of an audio file, run
`python3 tools/fetch_audio.py "<link>" [--name <name>] [--mood <mood>]` first: it downloads `inbox/<name>/audio.mp3` and
writes song.txt with title/artist. If it fails (YouTube blocks many server networks, and label music videos often refuse
them), ask the user to upload the MP3 instead.

Work from the project root. Do every step without stopping to ask, unless a step below says to ask.
Never cut, splice or skip parts of the song's audio inside the clip (e.g. a long instrumental between lyric lines):
keep the section uncut, even if the clip gets long. Fill instrumental gaps with `"term": true` terminal lines (see CLAUDE.md). If it would go past ~60 s, mention the length to the user, don't trim it.
If the user didn't name a folder, process every folder in `inbox/` (skip `_example`) that has no `out/<name>.mp4` yet.

## 1. Prepare timing
```
python3 tools/prepare.py inbox/<name>
```
This cuts the clip, detects the tempo, and listens to the vocals to time each lyric line. It writes `songs/<name>.json`
and prints a report. Read the report:
- `timing from: whisper-…` with most lines ≥ 50%: good.
- Several `<- check` lines: rerun with a bigger model, `--model medium`, and set `--language` if the vocals aren't English.
- `even spacing (CHECK TIMING)`: transcription didn't work. Tell the user that the timing is a guess and continue anyway.
- Missing folder files (no audio / no song.txt): tell the user what to add, using `inbox/_example/song.txt` as the template.

## 1b. Pick the mood
If song.txt has no `mood:`, read the lyrics and the tempo and set `"mood"` in the JSON yourself. Available: `heartbreak`
(sad, longing, breakup, slow ballads), `devotion` (steady love, loyalty, "nothing can break us"), `yearning` (crush, pining, wanting someone who is with someone else; mark 2-3 hook lines `"flash": true`), `unraveled` (toxic, anxious, self-destructive, "poison", "falling apart"), `hopeful` (sad start that turns hopeful; set `"riseAt"` to the turn), `giddy` (light, happy, sweet love, butterflies), `groove` (confident, flirty, retro/funky love songs; `"lightsOut"` for a lights-off moment), `dreamy` (hazy, lovesick indie/dream pop, secret crush), `sinister` (dark, gothic, menacing), `sleepless` (hushed 3 AM lo-fi, late-night calls; try `"notify"` on lines that mention a phone; don't use `"blink"` unless the user asks for it (they found it distracting); `"kind": "event"` makes the notification a calendar alert, `"kind": "message"` a text message). For a mood that has no preset yet, leave `"mood"` out and pick `theme` by hand.
The mood preset only fills defaults; any field set in the JSON wins.

## 2. Write the code for every line (the most important step)
Edit `songs/<name>.json`. For each line, replace `"code": null` with a hand-written code version of `"text"`.
Keep `t`, `d` and `text`, and delete `conf`.

Rules:
- Keep **every word, in order**, readable as the lyric. Words become snake_case identifiers joined by real syntax:
  `.method(`, `::`, `( … )`, `, `, `>=`, `&&`, `?;`, `|x|`, `-> Type`, `Err(…)`, `Some(…)`, `.unwrap()`.
- Language follows `"lang"` (rust by default; python → `def`, no `;`; js → `const`, `=>`).
- **Split long lines.** In this close-up style a code line should be about 12–30 characters. Split a lyric line into 2 (or 3)
  code lines at a natural break. Divide the original `t`..`t+d` by word count: first part `t`, `d1`; second part
  `t + d1`, `d - d1`. Copy `text` to each part (only the words of that part), and add `"cont": true` to every part after the first.
- Make a staircase: `indent` 0–4, and indent a `.method(` continuation one more than the line it continues.
- Vary the shapes so it doesn't repeat: method chains, `Type::Name` paths, `let x = …`, `if … {`, closures, `Err(…)`.
- People / places / months / titles → `PascalCase` or `"String"`. Hurt words → `Err(…)`, `panic!(…)`, `.unwrap()`.
- Put `"error": "<identifier>"` on 2–3 of the most emotional lines (red squiggle under that identifier).
- On the last line, add `"print": "<the last lyric line as plain text>"`. It shows in the terminal at the end.
- Header: if the first line starts at ≥ 1.0 s, leave `header` out (it auto-types `use artist::Title; fn title() -> Heart {`).
  If `header` is `[]` (no room), keep it.

Example: `"Midnight Commit"` reference in `songs/demo_macro.json`:
`i.read_it(twice).then(|i|` / `i.read_it(once::Again));` for "I read it twice, then I read it once again".

## 3. Preview and fix
```
python3 render.py songs/<name>.json --preview <3 times: early, middle, late>
```
Open the PNGs in `out/` and check them: code readable, nothing cut off weirdly, cursor on the active line.
Fix the JSON if needed. Then delete the preview PNGs.

## 4. Render
```
python3 render.py songs/<name>.json
```
Output: `out/<name>.mp4` (1080x1920, 30 fps). The render takes about 13 s per second of video. Use a long timeout, or run it in the background.

## 5. Post kit
Write `out/<name>.txt` with: a short hook title (under 60 characters), a one-line caption, and exactly 5 hashtags (`#codelyrics #coding #<songtitle> #<artist> #<genre or mood>`; never more than 5)
(#codelyrics #coding #programmer #lyrics plus the song and genre tags).

## 6. Report
Tell the user: where the video is, the timing source, any lines whose timing you were unsure about (give their times),
and remind them once, briefly, to use music they have the rights to.
