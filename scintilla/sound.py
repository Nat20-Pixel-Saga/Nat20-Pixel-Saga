"""Sounds made from what happens on screen: every hit, car or burning tree makes its own note."""
import wave
import numpy as np
SR = 48000
PENTA = [0, 2, 4, 7, 9]                                  # D major pentatonic
def hz(semi, base=146.83): return base * 2 ** (semi / 12)          # semitones above D3
def scale(i): return PENTA[i % 5] + 12 * (i // 5)


class Mix:
    def __init__(s, dur): s.n = int(dur * SR); s.b = np.zeros((s.n + SR * 4, 2), np.float32)

    def add(s, t, x, g=1.0, pan=0.0):
        i = int(t * SR)
        if i < 0 or i >= s.n: return
        x = x[:len(s.b) - i]
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        s.b[i:i + len(x), 0] += x * g * l; s.b[i:i + len(x), 1] += x * g * r

    def pad(s, notes, g=.05, a=1.5, r=1.5):
        t = np.arange(s.n) / SR; env = np.minimum(1, t / a) * np.minimum(1, (t[-1] - t) / r).clip(0)
        for k, n in enumerate(notes):
            f = hz(n); ph = k * 1.7
            for side, det in ((0, .9985), (1, 1.0015)):
                x = np.sin(2 * np.pi * f * det * t + ph) + .35 * np.sin(4 * np.pi * f * det * t + 2 * ph)
                s.b[:s.n, side] += (x * env * g * (.8 + .2 * np.sin(2 * np.pi * (.07 + .03 * k) * t + ph))).astype(np.float32)

    def motif(s, t, g=.34):
        """the channel's four notes, F# E D A (from the Scintilla intro)"""
        for k, n in enumerate((16, 14, 12, 19)): s.add(t + k * .17, bell(hz(n), 1.9 if k == 3 else 1.1), g, (-.25, .1, -.1, .25)[k])

    def save(s, path, fade=.25):
        x = s.b[:s.n].copy()
        # a small room: a few echoes
        for d, g in ((.061, .22), (.097, .17), (.149, .12), (.211, .08)):
            k = int(d * SR); x[k:] += s.b[:s.n - k][:, ::-1] * g
        k = int(fade * SR); x[-k:] *= np.linspace(1, 0, k)[:, None] ** 1.5
        x = np.tanh(x / max(.35, np.abs(x).max()) * 1.15) * .84
        with wave.open(str(path), 'wb') as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())


def _t(d): return np.arange(int(d * SR)) / SR
def pluck(f, d=.35, k=14): t = _t(d); return ((np.sin(2 * np.pi * f * t) + .3 * np.sin(4 * np.pi * f * t) * np.exp(-20 * t)) * np.exp(-k * t) * np.minimum(1, t / .002)).astype(np.float32)
def bell(f, d=1.4): t = _t(d); return ((np.sin(2 * np.pi * f * t) + .45 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-6 * t) + .2 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-12 * t)) * np.exp(-3.6 * t / (d / 1.4)) * np.minimum(1, t / .003)).astype(np.float32)
def wood(f, d=.3): t = _t(d); return ((np.sin(2 * np.pi * f * t) + .5 * np.sin(2 * np.pi * 3.93 * f * t) * np.exp(-45 * t)) * np.exp(-11 * t) * np.minimum(1, t / .0015)).astype(np.float32)
def crack(rng, d=.03, tone=3000):
    t = _t(d); return ((rng.standard_normal(len(t)) * .6 + np.sin(2 * np.pi * tone * t)) * np.exp(-t * 160)).astype(np.float32)
