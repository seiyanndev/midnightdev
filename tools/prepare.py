"""Turn a song folder (audio + lyrics) into a timed draft song JSON.

  python3 tools/prepare.py inbox/<name> [--model small] [--language en]

The folder needs:
  - one audio file (.mp3 .wav .m4a .flac .ogg .aac .opus .webm .mp4)
  - song.txt (or lyrics.txt): optional "key: value" header, a line with ---, then one lyric line per line.
    Header keys: title, artist, start, end (clip window, e.g. 0:45 / 1:10.5), lang, theme, style, bpm, mood
  - optional: an .lrc file. If present, its timings are used and speech recognition is skipped.

What it does:
  1. cuts the clip (if start/end are given)
  2. finds the tempo / first beat (librosa)
  3. transcribes the vocals with word timestamps (faster-whisper, lyrics given as a hint)
     and aligns YOUR lyric lines to them, so each line gets a start time and a sung duration
  4. writes songs/<name>.json with "text", "t", "d" on every line and "code": null, ready for code rewriting
  5. prints a timing report and flags lines it was unsure about
"""
import argparse, difflib, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".opus", ".webm", ".mp4"}


def parse_time(v):
    v = str(v).strip()
    if not v:
        return None
    parts = [float(p) for p in v.split(":")]
    s = 0.0
    for p in parts:
        s = s * 60 + p
    return s


def read_song_txt(folder):
    f = next((folder / n for n in ("song.txt", "lyrics.txt") if (folder / n).exists()), None)
    if not f:
        txts = sorted(folder.glob("*.txt"))
        f = txts[0] if txts else None
    if not f:
        sys.exit(f"no song.txt / lyrics.txt in {folder}")
    raw = f.read_text(encoding="utf-8-sig").splitlines()
    meta, lyrics = {}, []
    if any(l.strip() == "---" for l in raw):
        i = next(i for i, l in enumerate(raw) if l.strip() == "---")
        for l in raw[:i]:
            l = l.split("#", 1)[0] if not l.lstrip().startswith("#") else ""
            if ":" in l:
                k, v = l.split(":", 1)
                meta[k.strip().lower()] = v.strip()
        body = raw[i + 1:]
    else:
        body = raw
    for l in body:
        l = l.strip()
        if not l or (l.startswith("[") and l.endswith("]")):   # skip blank + [Chorus] markers
            continue
        lyrics.append(l)
    return meta, lyrics


def norm(w):
    w = w.lower().replace("’", "'")
    w = re.sub(r"[^a-z0-9']", "", w).replace("'", "")
    return w


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def clip_length(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def detect_beat(wav):
    try:
        import librosa
        y, sr = librosa.load(str(wav), sr=22050, mono=True)
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        tempo = float(tempo[0] if hasattr(tempo, "__len__") else tempo)
        times = librosa.frames_to_time(beats, sr=sr)
        return round(tempo, 1), round(float(times[0]) if len(times) else 0.0, 3)
    except Exception as e:  # noqa
        print(f"  (beat detection skipped: {e})")
        return None, 0.0


def transcribe(wav, lyrics, model_size, language):
    from faster_whisper import WhisperModel
    print(f"  loading whisper '{model_size}' (first run downloads it)…")
    model = WhisperModel(model_size, device="auto", compute_type="int8")
    prompt = " ".join(lyrics)[:800]
    segs, info = model.transcribe(str(wav), language=language, word_timestamps=True, initial_prompt=prompt,
                                  vad_filter=False, condition_on_previous_text=True, beam_size=5)
    words = []
    for s in segs:
        for w in (s.words or []):
            n = norm(w.word)
            if n:
                words.append((n, float(w.start), float(w.end)))
    return words


def align(lyrics, words, clip_len):
    """Map each lyric line to (start, end, matched_ratio) using word-level sequence matching."""
    toks, owner = [], []
    for li, line in enumerate(lyrics):
        for w in line.split():
            n = norm(w)
            if n:
                toks.append(n); owner.append(li)
    asr = [w[0] for w in words]
    sm = difflib.SequenceMatcher(None, toks, asr, autojunk=False)
    tmap = {}
    for a, b, size in sm.get_matching_blocks():
        for k in range(size):
            tmap[a + k] = words[b + k]
    # fuzzy pass for near-misses (e.g. "gonna"/"going") between matched anchors
    for i, tk in enumerate(toks):
        if i in tmap:
            continue
        prev = max([j for j in tmap if j < i], default=None)
        nxt = min([j for j in tmap if j > i], default=None)
        lo = words.index(tmap[prev]) + 1 if prev is not None else 0
        hi = words.index(tmap[nxt]) if nxt is not None else len(words)
        best = max(((difflib.SequenceMatcher(None, tk, words[j][0]).ratio(), j) for j in range(lo, hi)), default=(0, None))
        if best[1] is not None and best[0] >= 0.75 and words[best[1]] not in tmap.values():
            tmap[i] = words[best[1]]

    res = []
    for li, line in enumerate(lyrics):
        idx = [i for i, o in enumerate(owner) if o == li]
        hit = [i for i in idx if i in tmap]
        if not idx or not hit:
            res.append(None); continue
        first, last = hit[0], hit[-1]
        start = tmap[first][1] - (first - idx[0]) * 0.28      # back off for unmatched leading words
        end = tmap[last][2] + (idx[-1] - last) * 0.28
        res.append([max(0.0, start), end, len(hit) / len(idx)])
    # fill lines with no matches by interpolation
    known = [i for i, r in enumerate(res) if r]
    if not known:
        return None
    for i, r in enumerate(res):
        if r:
            continue
        p = max([k for k in known if k < i], default=None)
        n = min([k for k in known if k > i], default=None)
        if p is not None and n is not None:
            frac = (i - p) / (n - p)
            s = res[p][1] + (res[n][0] - res[p][1]) * frac
        elif p is not None:
            s = res[p][1] + 0.4 * (i - p)
        else:
            s = max(0.3, res[n][0] - 2.0 * (n - i))
        res[i] = [s, s + 1.6, 0.0]
    # keep order + minimum spacing
    for i in range(1, len(res)):
        if res[i][0] < res[i - 1][0] + 0.45:
            res[i][0] = res[i - 1][0] + 0.45
        res[i][1] = max(res[i][1], res[i][0] + 0.4)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--model", default="small", help="whisper size: tiny | base | small | medium | large-v3 (better but slower)")
    ap.add_argument("--language", default=None, help="e.g. en, id, tl. Default: auto-detect")
    ap.add_argument("--lead", type=float, default=0.12, help="start typing this many seconds before the line is sung")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()

    folder = Path(a.folder).resolve()
    name = re.sub(r"[^a-z0-9_]+", "_", folder.name.lower()).strip("_") or "song"
    meta, lyrics = read_song_txt(folder)
    if not lyrics:
        sys.exit("no lyric lines found")
    audio = next((p for p in sorted(folder.iterdir()) if p.suffix.lower() in AUDIO_EXT), None)
    if not audio:
        sys.exit(f"no audio file in {folder}")
    start, end = parse_time(meta.get("start", "")), parse_time(meta.get("end", ""))
    print(f"• {name}: {audio.name}, {len(lyrics)} lyric lines")

    work = Path(tempfile.mkdtemp())
    clip = work / "clip.wav"
    pre = ["-ss", f"{start:.3f}"] if start is not None else []
    post = []
    if end is not None:
        post = ["-t", f"{end - start:.3f}"] if start is not None else ["-to", f"{end:.3f}"]
    ffmpeg(*pre, "-i", str(audio), *post, "-ac", "1", "-ar", "16000", str(clip))
    clen = clip_length(clip)
    print(f"  clip length {clen:.1f}s")

    bpm, beat0 = (float(meta["bpm"]), 0.0) if meta.get("bpm") else detect_beat(clip)
    if bpm:
        print(f"  tempo ≈ {bpm} bpm, first beat at {beat0}s")

    timing, source = None, ""
    lrc = next(iter(sorted(folder.glob("*.lrc"))), None)
    if lrc:
        tag = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
        ents = []
        for raw in lrc.read_text(encoding="utf-8-sig").splitlines():
            for m, s in tag.findall(raw):
                txt = tag.sub("", raw).strip()
                if txt:
                    ents.append((int(m) * 60 + float(s) - (start or 0), txt))
        ents = sorted(e for e in ents if -0.2 <= e[0] < clen)
        if ents:
            lyrics = [e[1] for e in ents]
            timing = [[max(0, t), (ents[i + 1][0] if i + 1 < len(ents) else t + 2.5) - 0.15, 1.0] for i, (t, _) in enumerate(ents)]
            source = f"lrc ({lrc.name})"
    if timing is None:
        try:
            words = transcribe(clip, lyrics, a.model, a.language or meta.get("language"))
            print(f"  heard {len(words)} words")
            timing = align(lyrics, words, clen)
            source = f"whisper-{a.model}"
        except ImportError:
            print("  faster-whisper not installed -> spacing lines evenly (run: pip install faster-whisper)")
        except Exception as e:
            print(f"  transcription failed ({e}) -> spacing lines evenly")
    if timing is None:
        span0, span1 = 1.0, max(2.0, clen - 3.5)
        step = (span1 - span0) / len(lyrics)
        timing = [[span0 + i * step, span0 + (i + 0.85) * step, 0.0] for i in range(len(lyrics))]
        source = "even spacing (CHECK TIMING)"

    lines = []
    for i, (txt, (s, e, conf)) in enumerate(zip(lyrics, timing)):
        t = round(max(0.25, s - a.lead), 2)
        nxt = timing[i + 1][0] - a.lead if i + 1 < len(timing) else e + 1
        d = round(max(0.35, min(e - t, nxt - t - 0.08)), 2)
        lines.append({"t": t, "d": d, "text": txt, "code": None, "indent": 1, "conf": round(conf, 2)})

    first = lines[0]["t"] if lines else 2
    last_end = lines[-1]["t"] + lines[-1]["d"]
    song = {
        "style": meta.get("style", "macro"),
        "title": meta.get("title", folder.name.replace("_", " ").title()),
        "artist": meta.get("artist", ""),
        "lang": meta.get("lang", "rust"),
        "theme": meta.get("theme", "neon"),
        "audio": str(audio.relative_to(ROOT)) if audio.is_relative_to(ROOT) else str(audio),
        "audioStart": start or 0,
        "duration": round(max(min(clen, last_end + 6.0), last_end + 3.2), 2),
        "autoErrors": False,
        "timingSource": source,
        "lines": lines,
    }
    if bpm:
        song["bpm"], song["beatOffset"] = bpm, beat0
    if meta.get("mood"):
        song["mood"] = meta["mood"]
        if not meta.get("theme"):
            song.pop("theme")      # let the mood preset pick the theme
    if first < 1.0:
        song["header"] = []         # no room for the typed intro header
    out = Path(a.out) if a.out else ROOT / "songs" / f"{name}.json"
    out.write_text(json.dumps(song, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from energy import add_energy
        add_energy(out)             # loudness curve -> music-reactive pulse, glow, sway, dust
    except Exception as e:  # noqa
        print(f"  (energy skipped: {e})")

    print(f"\n  timing from: {source}")
    for i, l in enumerate(lines):
        flag = "  <- check" if l["conf"] < 0.5 else ""
        print(f"  {i+1:>2}  {l['t']:6.2f}s  +{l['d']:.2f}s  {l['conf']:.0%}  {l['text']}{flag}")
    print(f"\nwrote {out}  (duration {song['duration']}s). Next: fill in 'code' for every line.")


if __name__ == "__main__":
    main()
