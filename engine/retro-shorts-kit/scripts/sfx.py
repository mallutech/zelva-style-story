#!/usr/bin/env python3
"""Procedural sound effects + room tone - no samples, no licences, pure numpy.

  python scripts/sfx.py --list                  # names
  python scripts/sfx.py --render assets/sfx     # write every effect as a wav to audition
  python scripts/sfx.py --render out --only gunshot whoosh --seed 3

Used by mix_audio.py: a shot's `sfx: [{name: whoosh, at: 0.0, gain_db: -6}]`.
Every effect takes `seed` (variation) and optional `dur` (seconds) and `pitch` (multiplier).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve, lfilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SR, save_wav  # noqa: E402


# ---------- building blocks ----------
def _t(d):
    return np.arange(int(d * SR)) / SR


def noise(n, rng, color="white"):
    w = rng.standard_normal(n).astype(np.float32)
    if color == "white":
        return w
    f = np.fft.rfft(w)
    fr = np.fft.rfftfreq(n, 1 / SR)
    fr[0] = fr[1] if len(fr) > 1 else 1
    f *= {"pink": 1 / np.sqrt(fr), "brown": 1 / fr}[color]
    x = np.fft.irfft(f, n).astype(np.float32)
    return x / (np.max(np.abs(x)) + 1e-9)


def lp(x, fc, block=256):
    """Two-pass one-pole low-pass; fc may be an array (filter sweeps), processed in blocks."""
    fc = np.broadcast_to(np.asarray(fc, np.float32), x.shape)
    y = np.empty_like(x)
    zi = np.zeros(1)
    for i in range(0, len(x), block):
        a = float(np.exp(-2 * np.pi * float(fc[i]) / SR))
        y[i:i + block], zi = lfilter([1 - a], [1, -a], x[i:i + block], zi=zi)
    return y.astype(np.float32)


def bandpass_fft(x, lo, hi):
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    f[(fr < lo) | (fr > hi)] *= 0.02
    return np.fft.irfft(f, len(x)).astype(np.float32)


def env_ad(n, attack, decay, curve=4.0):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    d = np.exp(-curve * np.clip(t - attack, 0, None) / max(decay, 1e-4))
    return (a * d).astype(np.float32)


def norm(x, peak=0.9):
    return (x / (np.max(np.abs(x)) + 1e-9) * peak).astype(np.float32)


def place(dst, src, at):
    i = int(at * SR)
    if i >= len(dst):
        return
    j = min(len(dst), i + len(src))
    dst[i:j] += src[: j - i]


def reverb(x, size=0.25, mix=0.25, rng=None):
    rng = rng or np.random.default_rng(0)
    n = int(size * SR)
    ir = rng.standard_normal(n).astype(np.float32) * np.exp(-6 * np.arange(n) / n)
    wet = fftconvolve(x, ir)[: len(x) + n]
    wet = np.pad(wet, (0, len(x) + n - len(wet)))
    wet = wet / (np.max(np.abs(wet)) + 1e-9) * np.max(np.abs(x))
    out = np.zeros(len(x) + n, np.float32)
    out[: len(x)] += x * (1 - mix)
    out += wet * mix
    return out


# ---------- effects ----------
def gunshot(seed=0, dur=1.2, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    crack = noise(n, r) * env_ad(n, 0.0005, 0.03, 5)
    boom = np.sin(2 * np.pi * 70 * pitch * _t(dur)[:n] * np.exp(-_t(dur)[:n] * 3)) * env_ad(n, 0.001, 0.25, 4)
    tail = bandpass_fft(noise(n, r, "pink"), 200, 3000) * env_ad(n, 0.01, 0.9, 5) * 0.4
    return norm(reverb(crack * 1.0 + boom * 0.9 + tail, 0.6, 0.3, r)[:n])


def whoosh(seed=0, dur=0.7, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    e = np.sin(np.pi * t) ** 2
    fc = 300 + 3500 * pitch * np.sin(np.pi * t) ** 1.5
    x = lp(noise(n, r), fc) - lp(noise(n, r), fc * 0.3) * 0.5
    return norm(x * e, 0.8)


def whip_pan(seed=0, dur=0.35, pitch=1.0):
    return whoosh(seed, dur, pitch * 1.6)


def fire(seed=0, dur=4.0, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    roar = lp(noise(n, r, "brown"), 400 * pitch) * 0.6
    x = roar.copy()
    for _ in range(int(dur * 40)):
        k = int(r.uniform(0.002, 0.012) * SR)
        c = noise(k, r) * env_ad(k, 0.0003, k / SR, 6) * r.uniform(0.2, 1.0)
        place(x, c, r.uniform(0, dur))
    fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.3 * SR))
    return norm(x * fade, 0.7)


def crowd_murmur(seed=0, dur=4.0, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    x = np.zeros(n, np.float32)
    for _ in range(14):  # voices = formant-filtered noise with syllable-rate AM
        f0 = r.uniform(400, 1400) * pitch
        v = bandpass_fft(noise(n, r), f0 * 0.7, f0 * 1.4)
        am = (0.5 + 0.5 * np.sin(2 * np.pi * r.uniform(2.5, 5.5) * t + r.uniform(0, 6))) ** 2
        x += v * am * r.uniform(0.3, 1.0)
    x += bandpass_fft(noise(n, r, "pink"), 150, 900) * 0.3
    fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.5 * SR))
    return norm(x * fade, 0.6)


def door_slam(seed=0, dur=1.0, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    thump = np.sin(2 * np.pi * 85 * pitch * t) * env_ad(n, 0.001, 0.18, 4)
    knock = bandpass_fft(noise(n, r), 120, 1800) * env_ad(n, 0.0005, 0.06, 5)
    rattle = bandpass_fft(noise(n, r), 2000, 6000) * env_ad(n, 0.02, 0.15, 5) * 0.15
    return norm(reverb(thump + knock * 0.8 + rattle, 0.4, 0.25, r)[:n])


def door_creak(seed=0, dur=1.6, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    f = (180 + 120 * np.sin(2 * np.pi * 0.6 * t + r.uniform(0, 3))) * pitch
    ph = 2 * np.pi * np.cumsum(f) / SR
    stick = (np.sin(ph) > 0.6).astype(np.float32)  # stick-slip pulses
    x = bandpass_fft(stick * (1 + 0.3 * noise(n, r)), 300, 4000)
    fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.08 * SR))
    return norm(x * fade, 0.6)


def paper_slap(seed=0, dur=0.4, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    slap = bandpass_fft(noise(n, r), 800 * pitch, 9000) * env_ad(n, 0.0004, 0.04, 5)
    flutter = bandpass_fft(noise(n, r), 2000, 8000) * env_ad(n, 0.005, 0.12, 5) * 0.25
    thud = np.sin(2 * np.pi * 140 * _t(dur)[:n]) * env_ad(n, 0.001, 0.05, 5) * 0.5
    return norm(slap + flutter + thud)


def footsteps(seed=0, dur=2.4, pitch=1.0, rate=2.2):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.12 * SR)
    t = 0.05
    while t < dur - 0.15:
        heel = bandpass_fft(noise(k, r), 100 * pitch, 2500) * env_ad(k, 0.001, 0.03, 5)
        heel += np.sin(2 * np.pi * 110 * np.arange(k) / SR) * env_ad(k, 0.001, 0.04, 5) * 0.6
        place(x, heel * r.uniform(0.7, 1.0), t)
        t += 1 / rate * r.uniform(0.93, 1.07)
    return norm(reverb(x, 0.3, 0.2, r)[:n], 0.8)


def thud(seed=0, dur=0.8, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    body = np.sin(2 * np.pi * 55 * pitch * t * (1 + np.exp(-t * 20))) * env_ad(n, 0.002, 0.3, 4)
    dust = lp(noise(n, r), 900) * env_ad(n, 0.002, 0.2, 5) * 0.5
    return norm(body + dust)


def glass_break(seed=0, dur=1.5, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = bandpass_fft(noise(n, r), 2500, 12000) * env_ad(n, 0.0005, 0.08, 5)
    for _ in range(40):
        k = int(r.uniform(0.02, 0.15) * SR)
        f = r.uniform(2500, 7000) * pitch
        ping = np.sin(2 * np.pi * f * np.arange(k) / SR) * env_ad(k, 0.0005, k / SR, 6)
        place(x, ping * r.uniform(0.1, 0.4), r.exponential(0.25))
    return norm(reverb(x, 0.3, 0.2, r)[:n])


def heartbeat(seed=0, dur=3.0, pitch=1.0, bpm=70):
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.2 * SR)
    tt = np.arange(k) / SR
    beat = np.sin(2 * np.pi * 50 * pitch * tt) * env_ad(k, 0.005, 0.08, 4)
    t = 0.05
    while t < dur - 0.4:
        place(x, beat, t)
        place(x, beat * 0.7, t + 0.22)
        t += 60 / bpm
    return norm(x, 0.9)


def wind(seed=0, dur=5.0, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    gust = 0.6 + 0.4 * np.sin(2 * np.pi * 0.15 * t + r.uniform(0, 6)) * np.sin(2 * np.pi * 0.07 * t)
    x = bandpass_fft(noise(n, r, "pink"), 150 * pitch, 1200 * pitch) * gust
    fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.8 * SR))
    return norm(x * fade, 0.6)


def bell(seed=0, dur=3.0, pitch=1.0):
    t = _t(dur)
    f0 = 520 * pitch
    x = sum(a * np.sin(2 * np.pi * f0 * m * t) * np.exp(-t * d)
            for m, a, d in [(0.5, 0.5, 0.8), (1, 1, 1.2), (1.19, 0.6, 1.6), (1.56, 0.4, 2.2), (2.0, 0.3, 2.8), (2.74, 0.2, 3.5)])
    return norm(x * np.clip(t / 0.002, 0, 1), 0.7)


def clock_tick(seed=0, dur=4.0, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.03 * SR)
    for i, t in enumerate(np.arange(0.05, dur - 0.05, 0.5)):
        f = (3200 if i % 2 else 2600) * pitch
        tick = bandpass_fft(noise(k, r), f * 0.7, f * 1.3) * env_ad(k, 0.0003, 0.01, 6)
        place(x, tick, t)
    return norm(x, 0.6)


def typewriter(seed=0, dur=2.5, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.05 * SR)
    t = 0.05
    while t < dur - 0.3:
        key = bandpass_fft(noise(k, r), 1200 * pitch, 7000) * env_ad(k, 0.0003, 0.012, 6)
        key += np.sin(2 * np.pi * 300 * np.arange(k) / SR) * env_ad(k, 0.0005, 0.01, 6) * 0.4
        place(x, key * r.uniform(0.6, 1.0), t)
        t += r.uniform(0.07, 0.16)
    place(x, bell(seed, 0.6, 3.2) * 0.3, dur - 0.5)
    return norm(x, 0.7)


def rumble(seed=0, dur=3.0, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    x = bandpass_fft(noise(n, r, "brown"), 20, 160 * pitch) + 0.3 * np.sin(2 * np.pi * 38 * t)
    e = np.clip(t / 0.6, 0, 1) * np.clip((dur - t) / 0.8, 0, 1)
    return norm(x * e, 0.9)


def splash(seed=0, dur=2.0, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    body = lp(noise(n, r), 600 + 3000 * np.exp(-t * 6) * pitch) * env_ad(n, 0.005, 0.8, 4)
    x = body.copy()
    for _ in range(60):  # droplets: tiny rising chirps
        k = int(0.03 * SR)
        f = r.uniform(600, 2000) * pitch
        tt = np.arange(k) / SR
        drop = np.sin(2 * np.pi * (f * tt + 4000 * tt ** 2)) * env_ad(k, 0.001, 0.02, 5)
        place(x, drop * r.uniform(0.05, 0.25), r.uniform(0.05, dur * 0.8))
    return norm(x)


def gavel(seed=0, dur=1.0, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.25 * SR)
    tt = np.arange(k) / SR
    hit = (np.sin(2 * np.pi * 420 * pitch * tt) + 0.5 * np.sin(2 * np.pi * 1130 * pitch * tt)) * env_ad(k, 0.0005, 0.05, 5)
    hit += bandpass_fft(noise(k, r), 500, 5000) * env_ad(k, 0.0003, 0.01, 6)
    for i, t in enumerate([0.02, 0.32]):
        place(x, hit * (1 if i == 0 else 0.85), t)
    return norm(reverb(x, 0.5, 0.3, r)[:n])


def metal_groan(seed=0, dur=2.5, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    f = (60 + 25 * np.sin(2 * np.pi * 0.4 * t + r.uniform(0, 6)) + 10 * noise(n, r, "brown")) * pitch
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(ph * m) / m for m in (1, 2.03, 3.1, 4.4, 6.7))
    x = x * (1 + 0.5 * bandpass_fft(noise(n, r), 1, 12))
    e = np.clip(t / 0.4, 0, 1) * np.clip((dur - t) / 0.5, 0, 1)
    return norm(reverb(x * e, 0.8, 0.35, r)[:n], 0.8)


def rivet_pop(seed=0, dur=0.5, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    ping = np.sin(2 * np.pi * 1800 * pitch * t) * env_ad(n, 0.0003, 0.12, 5)
    crack = noise(n, r) * env_ad(n, 0.0003, 0.008, 6)
    return norm(reverb(ping * 0.6 + crack, 0.4, 0.3, r)[:n])


def camera_flash(seed=0, dur=0.8, pitch=1.0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    pop = noise(n, r) * env_ad(n, 0.0003, 0.02, 6)
    whine = np.sin(2 * np.pi * (3000 + 4000 * t) * pitch * t) * np.clip(t - 0.05, 0, 1) * env_ad(n, 0.1, 0.6, 3) * 0.15
    return norm(pop + whine, 0.7)


def impact_hit(seed=0, dur=1.5, pitch=1.0):
    """Cinematic 'boom' for a hard cut / verdict line."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    sub = np.sin(2 * np.pi * 45 * pitch * t * (1 + 0.5 * np.exp(-t * 8))) * env_ad(n, 0.003, 1.0, 3.5)
    hit = bandpass_fft(noise(n, r), 80, 4000) * env_ad(n, 0.0005, 0.08, 5) * 0.6
    return norm(reverb(sub + hit, 1.0, 0.3, r)[:n])


# ---------- extra effects (bar, street, comedy, institutions) ----------
def _tone(f, d, decay, harm=((1, 1.0),)):
    t = _t(d)
    return sum(a * np.sin(2 * np.pi * f * m * t) for m, a in harm) * np.exp(-t * decay)


def glass_clink(seed=0, dur=1.2, pitch=1.0):
    """Two glasses touching: bright inharmonic ring."""
    r = np.random.default_rng(seed)
    f = r.uniform(2300, 2700) * pitch
    x = _tone(f, dur, 5.5, ((1, 1), (1.47, 0.5), (2.09, 0.35), (2.76, 0.2)))
    n = len(x)
    x[: int(0.004 * SR)] += noise(int(0.004 * SR), r) * 0.6
    return norm(reverb(x.astype(np.float32), 0.3, 0.15, r)[:n], 0.8)


def pour(seed=0, dur=1.0, pitch=1.0):
    """Liquid poured into a glass: bubbly noise with a rising pitch as it fills."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    x = bandpass_fft(noise(n, r, "pink"), 300, 3000) * 0.06
    k = int(0.025 * SR)
    tt = np.arange(k) / SR
    for i in range(int(dur * 70)):
        at = r.uniform(0, dur * 0.95)
        f = (500 + 900 * at / dur + r.uniform(-120, 120)) * pitch
        b = np.sin(2 * np.pi * f * tt * (1 + 2 * tt)) * env_ad(k, 0.001, 0.015, 5)
        place(x, b * r.uniform(0.2, 0.6), at)
    e = np.clip(t / 0.05, 0, 1) * np.clip((1 - t) / 0.12, 0, 1)
    return norm(x * e, 0.7)


def gulp(seed=0, dur=1.1, pitch=1.0):
    """Two cartoon swallows and a satisfied 'ahh' breath."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.12 * SR)
    tt = np.arange(k) / SR
    g = np.sin(2 * np.pi * (180 * pitch) * tt * (1 - 2.5 * tt)) * env_ad(k, 0.004, 0.08, 4)
    place(x, g, 0.0); place(x, g * 0.8, 0.22)
    m = int(0.5 * SR)
    ah = bandpass_fft(noise(m, r, "pink"), 500, 1800) * env_ad(m, 0.08, 0.4, 3) * 0.35
    place(x, ah, 0.5)
    return norm(x, 0.8)


def squelch(seed=0, dur=0.6, pitch=1.0):
    """Wet squish (rotten food, mud)."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    x = lp(noise(n, r), 300 + 1800 * np.abs(np.sin(np.pi * t * 3)) * pitch) * env_ad(n, 0.01, 0.35, 3)
    k = int(0.06 * SR)
    tt = np.arange(k) / SR
    for _ in range(6):
        b = np.sin(2 * np.pi * r.uniform(200, 600) * pitch * tt * (1 + 6 * tt)) * env_ad(k, 0.002, 0.04, 5)
        place(x, b * 0.5, r.uniform(0, dur * 0.6))
    return norm(x, 0.8)


def crunch(seed=0, dur=0.5, pitch=1.0):
    """A big crunchy bite."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.02 * SR)
    for _ in range(26):
        g = bandpass_fft(noise(k, r), 800 * pitch, 7000) * env_ad(k, 0.0005, 0.01, 6)
        place(x, g * r.uniform(0.3, 1.0), r.exponential(0.08))
    return norm(x * env_ad(n, 0.001, 0.4, 3), 0.8)


def ice_crack(seed=0, dur=1.2, pitch=1.0):
    """Ice cracking: sharp snaps with a glassy ring."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    for i in range(7):
        k = int(0.18 * SR)
        snap = noise(k, r) * env_ad(k, 0.0002, 0.01, 6)
        snap += _tone(r.uniform(1500, 3500) * pitch, k / SR, 25)[:k] * 0.3
        place(x, snap * (1 - i * 0.1), 0.02 + r.exponential(0.12) + i * 0.05)
    return norm(reverb(x, 0.4, 0.25, r)[:n], 0.85)


def engine_roar(seed=0, dur=2.5, pitch=1.0):
    """Old car engine revving up and passing (Doppler drop at 60%)."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    f = (38 + 40 * np.clip(t / 0.55, 0, 1) ** 0.7) * pitch * np.where(t > 0.6, 0.82, 1.0)
    f = lp(f.astype(np.float32), 8)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sign(np.sin(ph * m)) / m ** 1.3 for m in (1, 2, 3, 4))
    x = bandpass_fft(x.astype(np.float32), 30, 1100) + 0.3 * bandpass_fft(noise(n, r, "pink"), 100, 1500)
    e = np.clip(t / 0.15, 0, 1) * (0.5 + 0.5 * np.exp(-((t - 0.6) / 0.25) ** 2)) * np.clip((1 - t) / 0.25, 0, 1)
    return norm(x * e, 0.85)


def car_horn(seed=0, dur=0.8, pitch=1.0):
    """1930s 'ah-oo-gah'-ish two-note honk."""
    n = int(dur * SR)
    t = _t(dur)[:n]
    f = np.where(t < dur * 0.45, 330, 290) * pitch * (1 + 0.04 * np.sin(2 * np.pi * 6 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(ph * m) / m for m in (1, 2, 3, 4, 5))
    e = np.clip(t / 0.02, 0, 1) * np.clip((dur - t) / 0.06, 0, 1)
    return norm(lp(x.astype(np.float32) * e, 2500), 0.8)


def siren(seed=0, dur=3.0, pitch=1.0):
    """Wailing 1930s siren, fading into the distance."""
    n = int(dur * SR)
    t = _t(dur)[:n]
    f = (600 + 300 * np.sin(2 * np.pi * 0.55 * t - 1.5)) * pitch * (1 - 0.05 * t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.3 * np.sin(2 * ph)
    e = np.clip(t / 0.3, 0, 1) * np.exp(-t / dur * 2.2)
    return norm(lp(x.astype(np.float32) * e, 2200), 0.7)


def trombone_wah(seed=0, dur=1.6, pitch=1.0):
    """Sad 'wah-wah-wah-waaah' comedy trombone."""
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    notes = [(233, 0.0, 0.3), (220, 0.32, 0.3), (208, 0.64, 0.3), (196, 0.96, 0.62)]
    for f0, at, d in notes:
        k = int(d * SR)
        tt = np.arange(k) / SR
        vib = 1 + 0.02 * np.sin(2 * np.pi * 5.5 * tt) * (tt > 0.25)
        ph = 2 * np.pi * np.cumsum(np.full(k, f0 * pitch) * vib) / SR
        tone = sum(np.sin(ph * m) * (0.7 ** m) for m in range(1, 8))
        wah = 0.35 + 0.65 * np.clip(np.sin(np.pi * tt / d), 0, 1)
        place(x, (lp(tone.astype(np.float32), 400 + 1600 * wah) * wah * np.clip((d - tt) / 0.04, 0, 1)), at)
    return norm(reverb(x, 0.4, 0.2)[:n], 0.75)


def gas_hiss(seed=0, dur=3.0, pitch=1.0):
    """Steady gas hiss from a pipe."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    x = bandpass_fft(noise(n, r), 3000 * pitch, 11000) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.7 * t))
    e = np.clip(t / 0.4, 0, 1) * np.clip((dur - t) / 0.4, 0, 1)
    return norm(x * e, 0.5)


def cash_register(seed=0, dur=1.4, pitch=1.0):
    """Ka-ching: drawer clunk plus a bright bell."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.12 * SR)
    clunk = lp(noise(k, r), 1200) * env_ad(k, 0.001, 0.05, 5) + _tone(140, k / SR, 30)[:k] * 0.5
    place(x, clunk, 0.0)
    place(x, norm(_tone(2100 * pitch, 1.1, 3.5, ((1, 1), (2.4, 0.4), (3.9, 0.2))).astype(np.float32), 0.8), 0.13)
    return norm(x, 0.8)


def pencil_tap(seed=0, dur=1.2, pitch=1.0):
    """Impatient pencil taps on a clipboard."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    k = int(0.03 * SR)
    for t in np.arange(0.02, dur - 0.05, 0.19):
        tap = bandpass_fft(noise(k, r), 900 * pitch, 4000) * env_ad(k, 0.0003, 0.008, 6)
        tap += _tone(700 * pitch, k / SR, 120)[:k] * 0.4
        place(x, tap * r.uniform(0.7, 1.0), t)
    return norm(x, 0.7)


def crow(seed=0, dur=0.9, pitch=1.0):
    """A single crow 'caw', twice."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    for at, d in ((0.0, 0.32), (0.42, 0.38)):
        k = int(d * SR)
        tt = np.arange(k) / SR
        f = (620 + 120 * np.sin(np.pi * tt / d)) * pitch
        ph = 2 * np.pi * np.cumsum(f) / SR
        tone = sum(np.sign(np.sin(ph * m)) * 0.6 ** m for m in (1, 2, 3))
        rasp = 1 + 0.8 * np.sign(np.sin(2 * np.pi * 70 * tt))
        call = bandpass_fft((tone * rasp).astype(np.float32), 500, 3500) * np.sin(np.pi * tt / d) ** 0.5
        place(x, call, at)
    return norm(reverb(x, 0.6, 0.3, r)[:n], 0.7)


def phone_ring(seed=0, dur=2.0, pitch=1.0):
    """Old bell telephone ring burst."""
    n = int(dur * SR)
    t = _t(dur)[:n]
    clapper = (np.sin(2 * np.pi * 20 * t) > 0).astype(np.float32)
    on = (t % 1.6 < 1.0).astype(np.float32)
    x = (np.sin(2 * np.pi * 1300 * pitch * t) + 0.6 * np.sin(2 * np.pi * 1950 * pitch * t)) * (0.4 + 0.6 * clapper) * on
    return norm(lp(x.astype(np.float32), 5000), 0.6)


def electric_buzz(seed=0, dur=1.0, pitch=1.0):
    """Harsh electric buzz with a 'clunk' switch at the start."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    ph = 2 * np.pi * 60 * pitch * t
    x = sum(np.sign(np.sin(ph * m)) / m for m in (1, 2, 3, 5)) * (0.8 + 0.2 * noise(n, r, "brown"))
    x = bandpass_fft(x.astype(np.float32), 50, 3000) + bandpass_fft(noise(n, r), 2000, 6000) * 0.05
    x *= np.clip(t / 0.02, 0, 1) * np.clip((dur - t) / 0.08, 0, 1)
    k = int(0.1 * SR)
    clunk = lp(noise(k, r), 800) * env_ad(k, 0.001, 0.04, 5)
    out = norm(x, 0.7)
    out[:k] += clunk
    return norm(out, 0.85)


def pen_scratch(seed=0, dur=1.0, pitch=1.0):
    """Fountain pen signing a document."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    strokes = np.clip(np.sin(2 * np.pi * 3.2 * t + r.uniform(0, 6)) + 0.3, 0, 1)
    x = bandpass_fft(noise(n, r), 2500 * pitch, 9000) * strokes * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * t))
    return norm(x * np.clip((dur - t) / 0.1, 0, 1), 0.5)


def shop_bell(seed=0, dur=1.2, pitch=1.0):
    """Little brass bell on a door: a few quick jingles."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    for i in range(4):
        b = _tone(r.uniform(2900, 3300) * pitch, dur, 6, ((1, 1), (2.3, 0.3)))
        place(x, b.astype(np.float32) * (1 - i * 0.2), i * 0.07 + r.uniform(0, 0.02))
    return norm(x, 0.7)


def sting(seed=0, dur=2.2, pitch=1.0):
    """Ominous low brass-like sting (dissonant cluster swelling then fading)."""
    n = int(dur * SR)
    t = _t(dur)[:n]
    x = np.zeros(n)
    for f in (73.4, 77.8, 110, 155.6):
        ph = 2 * np.pi * f * pitch * t
        x += sum(np.sin(ph * m) * 0.6 ** m for m in range(1, 7))
    e = np.clip(t / 0.08, 0, 1) * np.exp(-t * 1.4)
    return norm(lp((x * e).astype(np.float32), 1400), 0.85)


def pop(seed=0, dur=0.35, pitch=1.0):
    """Cartoon 'pop' for quick cut-ins."""
    n = int(dur * SR)
    t = _t(dur)[:n]
    x = np.sin(2 * np.pi * (300 + 1500 * np.exp(-t * 40)) * pitch * t) * env_ad(n, 0.001, 0.08, 5)
    return norm(x.astype(np.float32), 0.8)


def crowd_gasp(seed=0, dur=1.0, pitch=1.0):
    """A small group gasping in shock (sharp inhale)."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n, np.float32)
    for i in range(5):
        m = int(r.uniform(0.35, 0.55) * SR)
        tt = np.linspace(0, 1, m)
        g = bandpass_fft(noise(m, r, "pink"), 600 * r.uniform(0.8, 1.3) * pitch, 3500) * (np.clip(tt / 0.15, 0, 1) * np.exp(-tt * 4))
        place(x, g, r.uniform(0, 0.08))
    return norm(x, 0.7)


# ---------- background-life events (used by ambience beds, also fine as cues) ----------
def horse_cart(seed=0, dur=5.0, pitch=1.0):
    """A horse and cart passing at a walk: clip-clop on cobbles plus wooden wheel rumble, swelling and fading."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    x = np.zeros(n, np.float32)
    k = int(0.05 * SR)
    stride, tt = 1 / 1.7, 0.1
    while tt < dur - 0.1:
        for off in (0.0, 0.11, 0.5, 0.61):   # two pairs of hooves per stride
            a = tt + off * stride * r.uniform(0.95, 1.05)
            c = bandpass_fft(noise(k, r), 900 * pitch, 3800) * env_ad(k, 0.0005, 0.012, 6)
            c += np.sin(2 * np.pi * r.uniform(260, 340) * pitch * np.arange(k) / SR) * env_ad(k, 0.0005, 0.02, 6) * 0.5
            place(x, c * r.uniform(0.5, 1.0), a)
        tt += stride
    wheels = bandpass_fft(noise(n, r, "brown"), 40, 400) * 0.25 * (0.7 + 0.3 * np.sin(2 * np.pi * 3.1 * t))
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    return norm(reverb((x + wheels) * e, 0.35, 0.3, r)[:n], 0.7)


def el_train(seed=0, dur=7.0, pitch=1.0):
    """Distant elevated train passing: low rumble with rhythmic wheel clacks over rail joints."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    x = bandpass_fft(noise(n, r, "brown"), 25, 300 * pitch) * 0.8
    x += bandpass_fft(noise(n, r, "pink"), 300, 1600) * 0.12
    k = int(0.04 * SR)
    tt = 0.2
    while tt < dur - 0.2:
        for off in (0.0, 0.09):
            c = bandpass_fft(noise(k, r), 200, 1800) * env_ad(k, 0.001, 0.02, 5)
            place(x, c * 0.9, tt + off)
        tt += r.uniform(0.55, 0.7)
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    return norm(lp(x * e, 1200), 0.8)


def drip(seed=0, dur=0.3, pitch=1.0):
    """One water drip: a short rising 'plink'."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = _t(dur)[:n]
    f = r.uniform(900, 1600) * pitch * (1 + 1.5 * np.clip(t / 0.03, 0, 1))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_ad(n, 0.001, 0.05, 5)
    return norm(x, 0.6)


def distant_horn(seed=0, dur=1.0, pitch=1.0):
    """A far-off old car horn, two soft honks, muffled by distance."""
    r = np.random.default_rng(seed)
    x = np.zeros(int(dur * SR), np.float32)
    for i, d in enumerate((0.28, 0.4)):
        m = int(d * SR)
        tt = np.arange(m) / SR
        f = r.uniform(300, 360) * pitch
        h = np.sign(np.sin(2 * np.pi * f * tt)) * 0.5 + np.sin(2 * np.pi * f * 1.5 * tt) * 0.3
        place(x, lp(h.astype(np.float32), 900) * env_ad(m, 0.02, d, 2), 0.05 + i * 0.42)
    return norm(reverb(x, 0.5, 0.45, r)[: len(x)], 0.6)


EFFECTS = {f.__name__: f for f in [gunshot, whoosh, whip_pan, fire, crowd_murmur, door_slam, door_creak,
                                   paper_slap, footsteps, thud, glass_break, heartbeat, wind, bell, clock_tick,
                                   typewriter, rumble, splash, gavel, metal_groan, rivet_pop, camera_flash,
                                   impact_hit, glass_clink, pour, gulp, squelch, crunch, ice_crack, engine_roar,
                                   car_horn, siren, trombone_wah, gas_hiss, cash_register, pencil_tap, crow,
                                   phone_ring, electric_buzz, pen_scratch, shop_bell, sting, pop, crowd_gasp,
                                   horse_cart, el_train, drip, distant_horn]}


def make(name, seed=0, dur=None, pitch=1.0):
    if name not in EFFECTS:
        raise SystemExit(f"unknown sfx '{name}'. Options: {', '.join(EFFECTS)}")
    kw = {"seed": seed, "pitch": pitch}
    if dur:
        kw["dur"] = dur
    return EFFECTS[name](**kw)


def room_tone(dur, seed=7, kind="interior"):
    """Quiet, non-repeating bed: pink/brown noise + faint electrical hum (interior) or air (exterior)."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    bed = noise(n, r, "brown") * 0.7 + bandpass_fft(noise(n, r, "pink"), 80, 2500) * 0.3
    t = np.arange(n) / SR
    if kind == "interior":
        bed += 0.04 * (np.sin(2 * np.pi * 60 * t) + 0.5 * np.sin(2 * np.pi * 120 * t))
    else:
        bed += 0.15 * bandpass_fft(noise(n, r, "pink"), 300, 1500) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.1 * t))
    return norm(bed, 1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--render", metavar="DIR")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if a.list or not a.render:
        print("\n".join(f"{k:14s} {EFFECTS[k].__doc__ or ''}".rstrip() for k in EFFECTS))
        return
    out = Path(a.render)
    for k in a.only or EFFECTS:
        save_wav(out / f"{k}.wav", make(k, a.seed))
        print("  wrote", out / f"{k}.wav")
    save_wav(out / "room_tone.wav", room_tone(6) * 0.5)


if __name__ == "__main__":
    main()
