"""Synthesize a short royalty-free lo-fi beat for the demo (no samples, pure math).

usage: python3 tools/make_demo_beat.py songs/demo_beat.wav --bpm 88 --seconds 25
"""
import argparse, wave
import numpy as np

SR = 44100

def note(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)

def env(n, a=0.01, r=0.4):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a) * np.exp(-t / r)
    return e

def keys(freqs, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.zeros(n)
    for f in freqs:
        # soft electric-piano-ish tone: sine + a bit of 2nd harmonic + slow tremolo
        sig += np.sin(2*np.pi*f*t) + 0.25*np.sin(2*np.pi*2*f*t) * np.exp(-t*3)
    sig *= env(n, 0.02, 1.4) * (1 + 0.08*np.sin(2*np.pi*4.5*t))
    return sig / len(freqs)

def kick():
    n = int(0.35 * SR); t = np.arange(n) / SR
    f = 50 + 90*np.exp(-t*30)
    return np.sin(2*np.pi*np.cumsum(f)/SR) * np.exp(-t*9)

def snare(rng):
    n = int(0.25 * SR); t = np.arange(n) / SR
    return (rng.standard_normal(n)*0.6 + 0.4*np.sin(2*np.pi*190*t)) * np.exp(-t*18)

def hat(rng):
    n = int(0.06 * SR); x = rng.standard_normal(n)
    x = np.diff(np.concatenate([[0], x]))  # crude high-pass
    return x * np.exp(-np.arange(n)/SR*70)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--bpm", type=float, default=88); ap.add_argument("--seconds", type=float, default=25)
    a = ap.parse_args()
    rng = np.random.default_rng(7)
    beat = 60 / a.bpm; bar = 4 * beat
    total = int(a.seconds * SR) + SR
    mix = np.zeros(total)
    def add(sig, at, gain):
        i = int(at * SR); j = min(total, i + len(sig)); mix[i:j] += sig[: j - i] * gain
    prog = [[57, 60, 64, 67], [53, 57, 60, 64], [48, 52, 55, 59], [55, 59, 62, 65]]  # Am7 Fmaj7 Cmaj7 G7
    nbars = int(a.seconds / bar) + 1
    for b in range(nbars):
        t0 = b * bar
        add(keys([note(m) for m in prog[b % 4]], bar), t0, 0.22)
        add(keys([note(prog[b % 4][0] - 24)], bar), t0, 0.25)            # bass
        for k in range(4):
            bt = t0 + k * beat
            if k in (0, 2) or (k == 3 and b % 2): add(kick(), bt + (0.5*beat if k == 3 else 0), 0.8)
            if k in (1, 3): add(snare(rng), bt, 0.22)
            for e in range(2):
                sw = 0.06 * beat if e else 0                               # a little swing
                add(hat(rng), bt + e * beat / 2 + sw, 0.10 if e else 0.14)
    mix = mix[: int(a.seconds * SR)]
    fade = int(1.2 * SR); mix[-fade:] *= np.linspace(1, 0, fade)
    mix = np.tanh(mix * 1.4) * 0.8
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print("wrote", a.out)

if __name__ == "__main__":
    main()
