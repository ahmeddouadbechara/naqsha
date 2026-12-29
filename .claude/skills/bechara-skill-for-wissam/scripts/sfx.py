#!/usr/bin/env python3
"""مؤثرات صوتية مولّدة من أحداث المحرك: whoosh للنقلات، tick للحروف، stretch للكشيدة، click/impact/pop يدوي."""
import json, sys, wave
import numpy as np
SR = 44100
ev = json.load(open(sys.argv[1])); n = int(ev["frames"] / 30 * SR); out = np.zeros(n + SR); rng = np.random.default_rng(7)
def put(f, x, g):
    i = max(0, int(f / 30 * SR)); x = x[: len(out) - i]; out[i : i + len(x)] += x * g
def band(x, lo, hi):
    X = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(X * np.exp(-((np.log2((q + 1) / np.sqrt(lo * hi)) / (np.log2(hi / lo) / 2)) ** 2)), len(x))
def T(d): return np.arange(int(SR * d)) / SR
def whoosh(d=.5):
    t = T(d); a = band(rng.standard_normal(len(t)), 250, 1400); b = band(rng.standard_normal(len(t)), 1200, 6000); p = t / d
    e = np.sin(np.pi * p ** .7) ** 2; x = (a * (1 - p) + b * p * .6) * e; return x / np.abs(x).max()
def tick():
    t = T(.03); f = rng.uniform(1900, 2700); return (np.sin(2 * np.pi * f * t) * .5 + rng.standard_normal(len(t)) * .3) * np.exp(-t * 220)
def stretch():
    t = T(.32); f = 170 + 210 * (1 - np.exp(-t * 14)) - 40 * t; return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * np.minimum(1, t * 120)
def impact():
    t = T(.7); return np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-t * 28)) / SR) * np.exp(-t * 6)
def click():
    t = T(.05); return (np.sin(2 * np.pi * 1300 * t) + rng.standard_normal(len(t)) * .4) * np.exp(-t * 130)
def pop():
    t = T(.12); return np.sin(2 * np.pi * np.cumsum(300 + 500 * np.exp(-t * 40)) / SR) * np.exp(-t * 32)
for e in ev["events"]:
    k = e["k"]; f = e["f"]
    if k == "whoosh": put(f - 3, whoosh(), .34); put(f + 5, impact(), .4)
    elif k == "tick":
        m = min(10, max(3, e.get("n", 5)))
        for j in range(m): put(f + j * e.get("d", 10) / m, tick(), .11)
    elif k == "stretch": put(f, stretch(), .13)
    elif k in ("click", "impact", "pop"): put(f, {"click": click, "impact": impact, "pop": pop}[k](), {"click": .4, "impact": .6, "pop": .3}[k])
out = np.tanh(out[:n] * 1.3) * .8
w = wave.open(sys.argv[2], "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype("<i2").tobytes()); w.close()
