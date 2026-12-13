#!/usr/bin/env python3
"""Procedural cyber-thriller SFX pack (numpy/scipy only). usage: cyber_sfx.py <out_dir>"""
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
import soundfile as sf

SR = 48000
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)


def t_(d):
    return np.arange(int(d * SR)) / SR


def bp(x, lo, hi, o=4):
    return sosfilt(butter(o, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def lpf(x, f, o=4):
    return sosfilt(butter(o, f, "lowpass", fs=SR, output="sos"), x)


def hpf(x, f, o=4):
    return sosfilt(butter(o, f, "highpass", fs=SR, output="sos"), x)


def lp_var(x, fc):
    fc = np.clip(np.asarray(fc, np.float64), 60, 16000)
    lo, hi = np.log2(fc.min()), np.log2(fc.max())
    bank = 2 ** np.linspace(lo, hi, max(3, int((hi - lo) * 3) + 2))
    pos = (np.log2(fc) - lo) / max(1e-6, hi - lo) * (len(bank) - 1)
    y = np.zeros(len(x))
    for k, f in enumerate(bank):
        y += lpf(x, f, 2) * np.clip(1 - np.abs(pos - k), 0, 1)
    return y


def wn(n):
    return rng.standard_normal(n)


def pink(n):
    f = np.fft.rfft(wn(n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    fr[0] = fr[1]
    x = np.fft.irfft(f / np.sqrt(fr), n)
    return x / np.max(np.abs(x))


def env(n, a, d, curve=5.0):
    t = np.arange(n) / SR
    return np.clip(t / max(a, 1e-4), 0, 1) * np.exp(-curve * np.clip(t - a, 0, None) / max(d, 1e-4))


def verb(x, size=0.6, mix=0.25, damp=3000):
    n = int(size * SR)
    ir = lpf(wn(n), damp) * np.exp(-5 * np.arange(n) / n)
    wet = fftconvolve(x, ir)[: len(x)]
    wet = wet / (np.max(np.abs(wet)) + 1e-9) * np.max(np.abs(x) + 1e-9)
    return x * (1 - mix) + wet * mix


def place(dst, src, at):
    i = int(at * SR)
    j = min(len(dst), i + len(src))
    if i < len(dst):
        dst[i:j] += src[: j - i]


def norm(x, p=0.9):
    return x / (np.max(np.abs(x)) + 1e-9) * p


def save(name, x, p=0.9, fade=0.01):
    x = norm(np.asarray(x, np.float64), p)
    k = int(fade * SR)
    if k:
        x[-k:] *= np.linspace(1, 0, k)
    sf.write(OUT / f"{name}.wav", x.astype(np.float32), SR)


def loopable(x, xf=1.0):
    """crossfade tail into head so a bed loops cleanly"""
    k = int(xf * SR)
    head = x[:k].copy()
    x = x[k:].copy()
    x[-k:] = x[-k:] * np.linspace(1, 0, k) + head * np.linspace(0, 1, k)
    return x


def click(strength=1.0, bright=1.0):
    n = int(0.05 * SR)
    hi = bp(wn(n), 1800 * bright, 7000) * env(n, 0.0002, 0.006)
    lo = np.sin(2 * np.pi * rng.uniform(180, 260) * t_(0.05)[:n]) * env(n, 0.0005, 0.018) * 0.5
    return (hi + lo) * strength


# keyboard: fast mechanical typing
d = 2.4
x = np.zeros(int(d * SR))
tt = 0.02
while tt < d - 0.1:
    s = rng.uniform(0.5, 1.0)
    place(x, click(s, rng.uniform(0.8, 1.2)), tt)
    place(x, click(s * 0.35, 1.4), tt + rng.uniform(0.04, 0.07))   # key release
    tt += rng.choice([rng.uniform(0.06, 0.13), rng.uniform(0.2, 0.32)], p=[0.85, 0.15])
save("keyboard", verb(x, 0.25, 0.12))

# enter key: heavy thock + release
x = np.zeros(int(0.6 * SR))
place(x, click(1.0, 0.7) + np.pad(np.sin(2 * np.pi * 110 * t_(0.05)) * env(int(0.05 * SR), 0.001, 0.03), (0, 0)), 0.0)
place(x, click(0.5, 1.3), 0.11)
save("enter_key", verb(x, 0.3, 0.18))

# knuckles: small cracks
x = np.zeros(int(0.8 * SR))
for i, tt in enumerate([0.0, 0.09, 0.15, 0.27, 0.33]):
    n = int(0.03 * SR)
    place(x, bp(wn(n), 900, 4500) * env(n, 0.0002, 0.004) * rng.uniform(0.6, 1), tt)
save("knuckles", verb(x, 0.2, 0.15), 0.8)

# monitor hum bed (loop): UK 50 Hz hum + fan + faint coil whine
d = 9
t = t_(d)
x = (0.5 * np.sin(2 * np.pi * 50 * t) + 0.3 * np.sin(2 * np.pi * 100 * t) + 0.12 * np.sin(2 * np.pi * 150 * t))
fan = bp(pink(len(t)), 120, 900) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.3 * t)) * 0.9
whine = np.sin(2 * np.pi * 7800 * t) * 0.012
save("monitor_hum", loopable(x * 0.5 + fan + whine), 0.7, 0)

# alarm: two-tone beeps
d = 1.6
x = np.zeros(int(d * SR))
for i in range(4):
    f = 988 if i % 2 == 0 else 784
    n = int(0.16 * SR)
    tt = t_(0.16)[:n]
    sq = np.sign(np.sin(2 * np.pi * f * tt)) * 0.6 + np.sin(2 * np.pi * f * 2 * tt) * 0.2
    place(x, lpf(sq, 4500) * np.clip(np.minimum(tt / 0.005, (0.16 - tt) / 0.01), 0, 1), i * 0.32)
save("alarm", verb(x, 0.5, 0.22), 0.75)

# red spread: rising digital whoosh + crackle
d = 1.6
t = t_(d)
n = len(t)
u = t / d
noi = wn(n)
fcv = 200 + 5000 * u ** 1.6
sweep = lp_var(noi, fcv * 1.4 + 100) - lp_var(noi, fcv * 0.6)
sweep *= np.sin(np.pi * np.clip(u * 1.1, 0, 1)) ** 1.5
saw = ((t * (80 + 500 * u ** 2)) % 1 * 2 - 1)
saw = lpf(saw, 2500) * u ** 2 * 0.4
crackle = np.zeros(n)
for _ in range(90):
    k = int(rng.uniform(0.002, 0.012) * SR)
    seg = np.repeat(rng.uniform(-1, 1, k // 40 + 1), 40)[:k] * rng.uniform(0.2, 0.7)
    place(crackle, seg, rng.uniform(0, d) ** 0.7 * d ** 0.3)
crackle = hpf(crackle, 800) * (0.2 + u)
save("red_spread", sweep + saw + crackle * 0.4)

# screen flicks: cascade of electric ticks (screens turning red)
d = 2.0
x = np.zeros(int(d * SR))
tt = 0.0
gap = 0.18
while tt < d - 0.1:
    n = int(0.04 * SR)
    tk = bp(wn(n), 2500, 9000) * env(n, 0.0001, 0.006) + np.sin(2 * np.pi * 1600 * t_(0.04)[:n]) * env(n, 0.0005, 0.02) * 0.3
    place(x, tk * rng.uniform(0.5, 1), tt)
    tt += gap
    gap = max(0.04, gap * 0.88)
save("screen_flicks", verb(x, 0.4, 0.25), 0.7)


def stutter(d, seed, base=None):
    r = np.random.default_rng(seed)
    n = int(d * SR)
    x = np.zeros(n)
    frag = base if base is not None else (np.sign(np.sin(2 * np.pi * r.uniform(200, 900) * t_(0.03))) * 0.5 + r.standard_normal(int(0.03 * SR)) * 0.5)
    pos = 0
    while pos < n:
        L = int(r.uniform(0.012, 0.04) * SR)
        f = frag[: L] if len(frag) >= L else np.resize(frag, L)
        hold = int(r.choice([1, 8, 24, 60]))
        f = np.repeat(f[::hold], hold)[:L]   # sample-and-hold bit crush
        x[pos:pos + L] += f[: n - pos] * r.uniform(0.3, 1.0)
        pos += L + int(r.uniform(0, 0.012) * SR)
    return hpf(x, 150)


# glitch small
save("glitch_small", stutter(0.3, 3) * np.linspace(1, 0.3, int(0.3 * SR)), 0.7)

# glitch hit: stutter + sub drop + distorted burst + tail
d = 1.8
t = t_(d)
n = len(t)
x = np.zeros(n)
place(x, stutter(0.35, 11) * 0.8, 0.0)
sub = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 2.5) + 28) / SR) * env(n, 0.002, 1.2, 3.5)
burst = np.tanh(4 * bp(wn(n), 200, 3000) * env(n, 0.001, 0.12)) * 0.5
x += sub * 0.9 + burst
save("glitch_hit", verb(x, 1.0, 0.25, 2000))

# padlock slam: latch click + metal clank + sub thump
d = 1.3
t = t_(d)
n = len(t)
x = np.zeros(n)
clank = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * dk) for f, a, dk in
            [(612, 1, 9), (1437, 0.7, 12), (2213, 0.5, 15), (3170, 0.35, 20), (4420, 0.2, 26)])
x += clank * np.clip(t / 0.001, 0, 1) * 0.6
x += bp(wn(n), 1000, 8000) * env(n, 0.0002, 0.015) * 0.8
x += np.sin(2 * np.pi * (55 + 40 * np.exp(-t * 20)) * t) * env(n, 0.002, 0.45, 4) * 1.0
pre = np.zeros(n)
place(pre, bp(wn(int(0.02 * SR)), 2000, 7000) * env(int(0.02 * SR), 0.0002, 0.004) * 0.5, 0.0)
x = np.concatenate([pre[: int(0.06 * SR)], x])[:n]
save("padlock", verb(x, 0.7, 0.2))

# power down: falling saw + closing filter + whine
d = 1.9
t = t_(d)
n = len(t)
f = 30 + 380 * np.exp(-t * 2.2)
saw = (np.cumsum(f) / SR) % 1 * 2 - 1
y = lp_var(saw, 120 + 3500 * np.exp(-t * 3))
whine = np.sin(2 * np.pi * np.cumsum(3200 * np.exp(-t * 2.8) + 60) / SR) * 0.12 * np.exp(-t * 1.5)
x = (y + whine) * np.clip(t / 0.01, 0, 1) * np.exp(-t * 1.3)
x[: int(0.03 * SR)] += bp(wn(int(0.03 * SR)), 300, 3000) * env(int(0.03 * SR), 0.0005, 0.01) * 0.6
save("power_down", verb(x, 0.6, 0.2))

# switch clunk: heavy lever + spark crackle
d = 1.4
t = t_(d)
n = len(t)
x = np.sin(2 * np.pi * (75 + 60 * np.exp(-t * 30)) * t) * env(n, 0.001, 0.35, 4)
x += bp(wn(n), 250, 2200) * env(n, 0.0005, 0.05) * 0.9
x += sum(a * np.sin(2 * np.pi * fr * t) * np.exp(-t * 25) for fr, a in [(380, .4), (910, .3), (1750, .2)])
sp = np.zeros(n)
for _ in range(60):
    k = int(rng.uniform(0.001, 0.004) * SR)
    place(sp, hpf(wn(k + 64), 3000)[:k] * rng.uniform(0.2, 0.8), 0.04 + rng.exponential(0.12))
x += sp * 0.5
save("switch_clunk", verb(x, 0.8, 0.22))

# sub impact
d = 1.6
t = t_(d)
n = len(t)
x = np.sin(2 * np.pi * np.cumsum(38 + 50 * np.exp(-t * 10)) / SR) * env(n, 0.002, 1.1, 3.6)
x += lpf(wn(n), 900) * env(n, 0.0005, 0.03) * 0.25
save("sub_impact", x)

# riser
d = 1.5
t = t_(d)
n = len(t)
u = t / d
nz = wn(n)
fcv = 300 + 6000 * u ** 2
y = lp_var(nz, fcv * 1.3) - lp_var(nz, fcv * 0.7)
tone = sum(np.sin(2 * np.pi * np.cumsum(fq * (1 + 2.5 * u ** 2)) / SR) for fq in (220, 221.5, 330)) / 3
x = (y * 0.8 + tone * 0.35) * u ** 2.2
save("riser", x, 0.85, 0.005)

# camera flashes: shutter + flash pop + whine
d = 2.4
x = np.zeros(int(d * SR))
for tt in [0.0, 0.22, 0.5, 0.63, 0.95, 1.3, 1.45, 1.8]:
    n = int(0.3 * SR)
    sh = np.zeros(n)
    place(sh, bp(wn(int(0.01 * SR)), 1500, 7000) * env(int(0.01 * SR), 0.0002, 0.003), 0)
    place(sh, bp(wn(int(0.01 * SR)), 1200, 6000) * env(int(0.01 * SR), 0.0002, 0.003) * 0.7, 0.035)
    pop = hpf(wn(n), 400) * env(n, 0.0003, 0.02) * 0.5
    wh = np.sin(2 * np.pi * np.cumsum(2500 + 6000 * t_(0.3)[:n]) / SR) * env(n, 0.05, 0.2) * 0.06
    place(x, (sh + pop + wh) * rng.uniform(0.5, 1), tt)
save("camera_flashes", verb(x, 0.6, 0.25), 0.7)

# shimmer: warm bell cluster (D major add9)
d = 3.0
t = t_(d)
n = len(t)
x = np.zeros(n)
for i, f in enumerate([587.3, 739.99, 880, 1318.5, 1174.7, 1760]):
    tone = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 4)) * np.exp(-t * 1.6)
    place(x, tone * np.clip(t / 0.005, 0, 1) * 0.5, i * 0.07)
save("shimmer", verb(x, 1.5, 0.45, 6000), 0.6)

# neon buzz loop + neon switch-on flicker
d = 9
t = t_(d)
b = sum(np.sign(np.sin(2 * np.pi * 120 * m * t)) / m for m in (1, 2, 3))
b = bp(b, 100, 3500) * (0.9 + 0.1 * np.sin(2 * np.pi * 0.7 * t))
save("neon_buzz", loopable(b + bp(wn(len(t)), 3000, 7000) * 0.03), 0.6, 0)
d = 1.3
t = t_(d)
n = len(t)
b = bp(sum(np.sign(np.sin(2 * np.pi * 120 * m * t)) / m for m in (1, 2, 3)), 100, 4000)
gate = np.ones(n)
for a0, a1 in [(0, 0.05), (0.09, 0.12), (0.2, 0.22)]:
    gate[int(a0 * SR):int(a1 * SR)] = 0
gate[:int(0.02 * SR)] = 0
x = b * gate * np.clip((d - t) / 0.3, 0, 1)
x[int(0.02 * SR):int(0.06 * SR)] += bp(wn(int(0.04 * SR)), 400, 3000) * env(int(0.04 * SR), 0.0005, 0.01)
save("neon_on", x, 0.7)

# airport loop: murmur + rolling cases + distant chime
d = 10
t = t_(d)
n = len(t)
mur = bp(pink(n), 250, 2500) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.17 * t))
for _ in range(12):   # babble formants
    f0 = rng.uniform(120, 240)
    seg = int(rng.uniform(0.6, 1.5) * SR)
    vow = bp(np.sign(np.sin(2 * np.pi * f0 * np.arange(seg) / SR)) * 0.5, 300, 1800) * np.sin(np.pi * np.arange(seg) / seg) * 0.25
    place(mur, vow, rng.uniform(0, d - 1.6))
wheels = np.zeros(n)
place(wheels, bp(wn(int(3 * SR)), 80, 600) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 9 * t_(3)))) * np.sin(np.pi * t_(3) / 3) * 0.4, 2.0)
chime = np.zeros(n)
for i, f in enumerate([659.3, 523.3]):
    c = np.sin(2 * np.pi * f * t_(1.5)) * np.exp(-t_(1.5) * 3) * 0.15
    place(chime, c, 6.0 + i * 0.35)
save("airport", loopable(verb(mur + wheels + chime, 1.2, 0.4)), 0.7, 0)

# hospital loop: hvac + soft monitor beeps + distant alarm
d = 10
t = t_(d)
n = len(t)
hv = lpf(pink(n), 700) * 0.8
bp_ = np.zeros(n)
for k in range(10):
    m = np.sin(2 * np.pi * 1046 * t_(0.12)) * np.clip(np.minimum(t_(0.12) / 0.004, (0.12 - t_(0.12)) / 0.02), 0, 1) * 0.18
    place(bp_, m, k * 1.0 + 0.2)
al = np.zeros(n)
for k in range(6):
    m = np.sign(np.sin(2 * np.pi * 700 * t_(0.2))) * 0.05
    place(al, lpf(m, 2000), 3.0 + k * 0.45)
save("hospital", loopable(verb(hv + bp_ + al, 1.2, 0.35)), 0.7, 0)

# data drone loop (attack bed): dark detuned drone + digital chatter
d = 10
t = t_(d)
n = len(t)
dr = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f in (55, 55.4, 82.4, 110.3)) / 4
dr = dr * (0.8 + 0.2 * np.sin(2 * np.pi * 0.25 * t))
ch = np.zeros(n)
for _ in range(120):
    k = int(rng.uniform(0.005, 0.03) * SR)
    ch_seg = np.sin(2 * np.pi * rng.choice([1200, 1800, 2400, 3000]) * np.arange(k) / SR) * env(k, 0.001, k / SR)
    place(ch, ch_seg * rng.uniform(0.05, 0.2), rng.uniform(0, d - 0.05))
save("data_drone", loopable(dr * 0.7 + ch), 0.7, 0)

# badge flip: leather flap + small metal jingle
d = 0.6
t = t_(d)
n = len(t)
x = lpf(wn(n), 1500) * env(n, 0.002, 0.04) * 0.8
x += sum(np.sin(2 * np.pi * f * t) * np.exp(-t * 18) for f in (2900, 4100, 5300)) * 0.15 * np.clip((t - 0.03) / 0.001, 0, 1)
save("badge_flip", verb(x, 0.3, 0.2), 0.7)

# handcuffs: ratchet clicks + lock clank
d = 1.0
x = np.zeros(int(d * SR))
for i in range(7):
    k = int(0.03 * SR)
    tk = t_(0.03)[:k]
    rc = sum(np.sin(2 * np.pi * f * tk) for f in (3100, 4700, 6200)) * np.exp(-tk * 260) + bp(wn(k), 3000, 9000) * env(k, 0.0001, 0.002)
    place(x, rc * (0.6 + 0.05 * i), i * 0.035)
k = int(0.6 * SR)
tk = t_(0.6)[:k]
lock = sum(a * np.sin(2 * np.pi * f * tk) * np.exp(-tk * dk) for f, a, dk in [(1250, 1, 14), (2730, 0.6, 20), (4100, 0.4, 28)])
place(x, lock * 0.9 + bp(wn(k), 1500, 8000) * env(k, 0.0002, 0.005), 0.3)
save("handcuff", verb(x, 0.4, 0.2))

# highlight blip
d = 0.4
t = t_(d)
x = np.sin(2 * np.pi * np.where(t < 0.06, 1320, 1980) * t) * np.exp(-t * 9) * np.clip(t / 0.003, 0, 1)
save("highlight_blip", verb(x, 0.5, 0.3), 0.6)
print("wrote", len(list(OUT.glob("*.wav"))), "sfx to", OUT)
