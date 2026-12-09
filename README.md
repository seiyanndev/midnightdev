# Code Lyrics Video Maker

Drop in a song clip + its lyrics → get a vertical "code lyrics" video (TikTok / Reels / Shorts).

## One-time setup
1. Install Python 3.10+, ffmpeg and Claude Code.
2. In this folder, run: `python install.py`

## Every video
1. Copy `inbox/_example` to `inbox/<song_name>` (e.g. `inbox/midnight_commit`).
2. Put the audio in that folder: either a clip that's already cut (15–40 s), or the full song with `start:`/`end:` set in `song.txt`.
3. Edit `song.txt`: title, artist, and paste the lyrics for that clip (one sung line per line).
4. Open Claude Code in this folder and type: **make the video** (or `/code-lyrics-video`).
5. Get `out/<song_name>.mp4` and `out/<song_name>.txt` (title, caption and hashtags).

Several folders in `inbox/` at once? Claude Code makes all of the ones that don't have a video yet.

Tweak any video by asking Claude Code, e.g. "make midnight_commit Python with the ember theme", "line 5 starts too
early", "split the chorus into shorter lines", "render at 60 fps".

Use music you have the rights to (your own, royalty-free or AI-generated). Commercial songs get claimed or muted.
