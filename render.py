"""Render a coding-lyric video (1080x1920) from a song JSON.

  python3 render.py songs/demo.json                     -> out/demo.mp4
  python3 render.py songs/demo.json --preview 3,7.2,13  -> out/demo_preview_*.png (quick look, no video)
  python3 render.py songs/demo.json --fps 60 -o out/demo60.mp4

Every frame is drawn by template.html's renderAt(t) and captured headlessly,
so timing is exact no matter how slow the machine is.
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent


def resolve(p, song_path):
    if not p:
        return None
    for cand in (Path(p), ROOT / p, Path(song_path).parent / p):
        if cand.exists():
            return cand.resolve()
    sys.exit(f"audio file not found: {p}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("song")
    ap.add_argument("-o", "--out")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--preview", help="comma-separated seconds; writes PNG stills instead of a video")
    ap.add_argument("--from", dest="t_from", type=float, default=0.0)
    ap.add_argument("--to", dest="t_to", type=float)
    ap.add_argument("--crf", type=int, default=18)
    a = ap.parse_args()

    song = json.loads(Path(a.song).read_text(encoding="utf-8"))
    name = Path(a.song).stem
    (ROOT / "out").mkdir(exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-gpu", "--font-render-hinting=none"],
                                    executable_path=os.environ.get("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        tpl = "template.html" if song.get("style") == "wide" else "template_macro.html"
        page.goto((ROOT / tpl).as_uri())
        page.evaluate("document.fonts.ready")
        info = page.evaluate("s => init(s)", song)
        duration = a.t_to or info["duration"]

        if a.preview:
            for ts in a.preview.split(","):
                t = float(ts)
                page.evaluate(f"renderAt({t})")
                out = ROOT / "out" / f"{name}_preview_{t:05.2f}.png"
                page.screenshot(path=str(out))
                print("wrote", out)
            browser.close()
            return

        out = Path(a.out) if a.out else ROOT / "out" / f"{name}.mp4"
        audio = resolve(song.get("audio"), a.song)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "mjpeg", "-i", "-"]
        if audio:
            start = float(song.get("audioStart", 0)) + a.t_from
            cmd += ["-ss", f"{start:.3f}", "-t", f"{duration - a.t_from:.3f}", "-i", str(audio)]
        cmd += ["-map", "0:v"] + (["-map", "1:a", "-c:a", "aac", "-b:a", "192k",
                                   "-af", f"apad,afade=t=out:st={max(0, duration - a.t_from - 0.8):.2f}:d=0.8"] if audio else [])
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(a.crf), "-pix_fmt", "yuv420p",
                "-r", str(a.fps), "-movflags", "+faststart", "-shortest", str(out)]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)

        n = int(round((duration - a.t_from) * a.fps))
        t_start = time.time()
        for i in range(n):
            t = a.t_from + i / a.fps
            page.evaluate(f"renderAt({t})")
            ff.stdin.write(page.screenshot(type="jpeg", quality=94))
            if i % (a.fps * 2) == 0:
                el = time.time() - t_start
                print(f"\rframe {i}/{n}  ({el:.0f}s elapsed)", end="", flush=True)
        ff.stdin.close()
        ff.wait()
        browser.close()
        print(f"\nwrote {out}  ({n} frames, {time.time() - t_start:.0f}s)")


if __name__ == "__main__":
    main()
