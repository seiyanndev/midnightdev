"""Turn a synced-lyrics .lrc file into a song JSON for render.py.

  python3 tools/lrc_to_song.py lyrics.lrc --audio songs/my_song.mp3 --start 63 --end 88 \
      --title "Song Title" --artist "Artist" --bpm 92 -o songs/my_song.json

--start/--end pick the clip window (seconds in the original song); line times are
shifted so the video starts at 0, and audioStart is set so the music lines up.
Each line gets a rotating code style; edit the JSON afterwards to tweak.
.lrc files: lrclib.net (free), or export from most lyric/karaoke apps.
"""
import argparse, json, re
from pathlib import Path

STYLES = ["comment", "const", "log", "let", "await", "log", "throw", "return"]
TAG = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lrc")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--audio")
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--end", type=float)
    ap.add_argument("--title", default="Untitled")
    ap.add_argument("--artist", default="")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--theme", default="dark", choices=["dark", "dracula", "matrix"])
    ap.add_argument("--lead", type=float, default=0.15, help="start typing this many seconds before the sung line")
    a = ap.parse_args()

    entries = []
    for raw in Path(a.lrc).read_text(encoding="utf-8").splitlines():
        tags = TAG.findall(raw)
        text = TAG.sub("", raw).strip()
        if not tags or not text:
            continue
        for m, s in tags:
            entries.append((int(m) * 60 + float(s), text))
    entries.sort()

    end = a.end if a.end is not None else (entries[-1][0] + 4 if entries else 30)
    clip = [(t, x) for t, x in entries if a.start <= t < end]
    lines = []
    for i, (t, text) in enumerate(clip):
        ln = {"t": round(max(0.6, t - a.start - a.lead), 2), "as": STYLES[i % len(STYLES)], "text": text}
        if ln["as"] == "await":
            ln["obj"] = "heart"
        if i % 3 == 2:
            ln["suggest"] = True
        lines.append(ln)

    song = {"title": a.title, "artist": a.artist, "theme": a.theme, "duration": round(end - a.start, 2), "lines": lines}
    if a.audio:
        song["audio"] = a.audio
        song["audioStart"] = a.start
    if a.bpm:
        song["bpm"] = a.bpm
        song["beatOffset"] = 0
    Path(a.out).write_text(json.dumps(song, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {a.out}: {len(lines)} lines, {song['duration']}s")


if __name__ == "__main__":
    main()
