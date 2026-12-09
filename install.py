"""One-time setup. Run:  python install.py   (or python3 install.py)

Installs the Python packages and the headless browser, checks ffmpeg, and downloads the
speech model used for automatic lyric timing.
"""
import shutil, subprocess, sys

def run(*cmd):
    print("→", " ".join(cmd)); subprocess.run(cmd, check=True)

pip = [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"]
try:
    run(*pip)
except subprocess.CalledProcessError:
    run(*pip, "--break-system-packages")
run(sys.executable, "-m", "playwright", "install", "chromium")

if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
    print("\n!! ffmpeg not found. Install it, then run this again:")
    print("   Windows: winget install Gyan.FFmpeg    macOS: brew install ffmpeg    Linux: sudo apt install ffmpeg")
    sys.exit(1)

print("→ downloading the speech model for lyric timing (whisper 'small', ~480 MB, once)")
from faster_whisper import WhisperModel
WhisperModel("small", device="auto", compute_type="int8")
print("\n✓ Ready. Put a folder in inbox/ (copy inbox/_example), open Claude Code here, and say: make the video")
