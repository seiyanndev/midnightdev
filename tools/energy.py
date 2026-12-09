"""Measure how loud the clip is over time and store it in the song JSON, so the video can react to the music.

  python3 tools/energy.py songs/<name>.json

Adds "energy": {"rate": 30, "v": [...], "hit": [...]} to the JSON:
  v   = loudness, 0..1 (quiet parts -> 0, the loudest parts -> 1)
  hit = onset strength, 0..1 (drum hits / sharp attacks)
The macro template uses it for the beat pulse, glow, camera sway, vignette and dust brightness.
prepare.py runs this automatically; run it by hand for older song files.
"""
import json, re, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RATE = 30


def norm(x, lo_pct=8, hi_pct=97):
    lo, hi = np.percentile(x, lo_pct), np.percentile(x, hi_pct)
    return np.clip((x - lo) / max(hi - lo, 1e-9), 0, 1)


def measure(audio, start, duration):
    import librosa
    y, sr = librosa.load(str(audio), sr=22050, mono=True, offset=float(start), duration=float(duration))
    hop = sr // RATE
    rms = librosa.feature.rms(y=y, frame_length=hop * 4, hop_length=hop)[0]
    db = librosa.amplitude_to_db(rms + 1e-6)
    v = norm(db)
    hit = norm(librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop), 20, 99)
    n = int(round(duration * RATE))
    pad = lambda a: np.pad(a[:n], (0, max(0, n - len(a))), mode="edge")
    return [round(float(x), 3) for x in pad(v)], [round(float(x), 3) for x in pad(hit)]


def add_energy(song_path):
    song_path = Path(song_path)
    song = json.loads(song_path.read_text(encoding="utf-8"))
    audio = next((c for c in (Path(song["audio"]), ROOT / song["audio"]) if c.exists()), None)
    if not audio:
        print(f"  (energy skipped: audio not found: {song['audio']})")
        return
    lines = song.get("lines", [])
    dur = song.get("duration") or (max(l["t"] + l.get("d", 2) for l in lines) + 4 if lines else 30)
    v, hit = measure(audio, song.get("audioStart", 0), dur)
    song["energy"] = {"rate": RATE, "v": v, "hit": hit}
    txt = json.dumps(song, indent=2, ensure_ascii=False)
    # keep long number arrays on one line so the file stays readable
    txt = re.sub(r"\[\s*(-?[\d.]+(?:,\s*-?[\d.]+)*)\s*\]", lambda m: "[" + ", ".join(m.group(1).split()).replace(",,", ",") + "]", txt)
    song_path.write_text(txt, encoding="utf-8")
    print(f"  energy: {len(v)} frames, mean loudness {np.mean(v):.2f}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    add_energy(sys.argv[1])
