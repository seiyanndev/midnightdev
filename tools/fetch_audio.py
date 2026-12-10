"""Paste a YouTube / YouTube Music link, get a ready song folder in inbox/.

  python3 tools/fetch_audio.py "https://music.youtube.com/watch?v=..." [--name bubbly] [--mood giddy]

What it does:
  1. reads the link's title / artist / length (YouTube Music links give the real track and artist names)
  2. downloads the audio as inbox/<name>/audio.mp3 (needs ffmpeg)
  3. writes inbox/<name>/song.txt with title, artist and mood filled in, and empty start/end and lyrics for you to fill
     (an existing song.txt is kept: only missing title/artist lines are added)

Prints the folder and the song length, so the next step is just: fill in start/end + lyrics, then tools/prepare.py.
Needs network access to youtube.com and its video hosts (googlevideo.com). Only use songs you have the rights to post.
"""
import argparse, re, sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent


def clean_url(url):
    """music.youtube.com / youtu.be / shorts links -> plain watch?v=ID link (drops si=, list= and other tracking)."""
    u = urlparse(url.strip())
    vid = parse_qs(u.query).get("v", [None])[0]
    if not vid and u.netloc.endswith("youtu.be"):
        vid = u.path.strip("/").split("/")[0]
    if not vid and "/shorts/" in u.path:
        vid = u.path.split("/shorts/")[1].split("/")[0]
    if not vid or not re.fullmatch(r"[\w-]{11}", vid):
        sys.exit(f"Not a YouTube video link: {url}")
    return f"https://www.youtube.com/watch?v={vid}"


def slug(s):
    s = re.sub(r"\(.*?\)|\[.*?\]", "", s)                    # drop "(Official Video)", "[Lyrics]"
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40] or "song"


def fmt(sec):
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


def song_txt(folder, title, artist, mood):
    f = folder / "song.txt"
    if f.exists():
        txt = f.read_text(encoding="utf-8")
        head = txt.split("---", 1)[0]
        add = "".join(f"{k}: {v}\n" for k, v in (("title", title), ("artist", artist), ("mood", mood))
                      if v and not re.search(rf"^{k}\s*:", head, re.M))
        if add:
            f.write_text(add + txt, encoding="utf-8")
        return
    f.write_text(
        f"title: {title}\nartist: {artist}\nstart: \nend: \nlang: rust\n"
        + (f"mood: {mood}\n" if mood else "")
        + "style: macro\nlanguage: en\n---\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--name", help="folder name in inbox/ (default: from the track title)")
    ap.add_argument("--mood", help="mood to write into song.txt (heartbreak, devotion, yearning, unraveled, hopeful, giddy)")
    a = ap.parse_args()
    try:
        import yt_dlp
    except ImportError:
        sys.exit("yt-dlp is missing: pip install yt-dlp")

    url = clean_url(a.url)
    base = {"quiet": True, "no_warnings": True, "js_runtimes": {"deno": {}, "node": {}}}   # YouTube needs a JS runtime
    try:
        with yt_dlp.YoutubeDL(base) as y:
            info = y.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        sys.exit(f"Could not read the link ({e}).\nIf this machine can't reach youtube.com (blocked network, or YouTube asking to "
                 "sign in from a server), download the MP3 yourself and drop it in inbox/<name>/.")
    title = info.get("track") or re.sub(r"\s*[\(\[].*?[\)\]]", "", info.get("title") or "").strip()
    artist = info.get("artist") or (info.get("artists") or [None])[0] or re.sub(r"\s*-\s*Topic$", "", info.get("uploader") or "")
    if " - " in title and not info.get("track"):                     # "Artist - Song" video titles
        artist, title = [p.strip() for p in title.split(" - ", 1)]
    name = a.name or slug(title)
    folder = ROOT / "inbox" / name
    folder.mkdir(parents=True, exist_ok=True)

    out = folder / "audio.mp3"
    if out.exists():
        print(f"already downloaded: {out.relative_to(ROOT)}")
    else:
        opts = {"format": "bestaudio/best", "outtmpl": str(folder / "audio.%(ext)s"), **base,
                "noplaylist": True,
                "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]}
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                y.download([url])
        except yt_dlp.utils.DownloadError as e:
            sys.exit(f"Found the song but could not download it ({e}).\nThe audio comes from *.googlevideo.com hosts: "
                     "allow them, or download the MP3 yourself and drop it in inbox/" + name + "/.")
    song_txt(folder, title, artist, a.mood)
    print(f"{title} - {artist}  ({fmt(info.get('duration'))})")
    print(f"folder: inbox/{name}/  (audio.mp3 + song.txt)")
    print("next: put start/end and the lyrics in song.txt, then: python3 tools/prepare.py inbox/" + name)


if __name__ == "__main__":
    main()
