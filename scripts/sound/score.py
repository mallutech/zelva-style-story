#!/usr/bin/env python3
"""Procedural dark cyber-thriller score for the Marcus Hutchins reel, cued to words.json.
usage: score.py <project_dir>   -> <project>/audio/score.wav (48 kHz stereo, peak-normalised)

Sections (seconds come from word times):
  hook     0 -> May2017         D-minor pad, heartbeat sub on quarters, sparse ticks
  attack   May2017 -> 'In'      120 bpm: sub 8ths, 16th hats, opening arp, kick from 'Two hundred'; builds
  save     'In' -> 'And'        lighter pulse, arp, builds again with a riser into 'And the virus'
  stop     'And' -> 'That'      near-silence: thin high pad dying out before 'stops'
  switch   'That' -> 'The world' low drone creeping back
  hero     'The world' -> 'August' warm D-major swell
  turn     'August' -> 'Writing' glitchy darker return (phrygian), kick on 'FBI agents', riser into the drop
  drop     'Writing' -> 'As'    hard silence
  teen     'As' -> 'He pleaded' low ominous drone + slow tick
  court    'He pleaded' -> 'he had already' subdued pad, soft pulse
  resolve  -> fades to zero before the last word ends
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve

SR = 48000
proj = Path(sys.argv[1])
W = json.loads((proj / "words.json").read_text())["words"]
ws = lambda i: W[i]["start"]
TOTAL = sf.info(str(proj / "audio" / "voice.wav")).duration
N = int(TOTAL * SR)
T = np.arange(N) / SR
rng = np.random.default_rng(3)

t_may, t_two, t_in, t_and, t_stops, t_that, t_world, t_aug = ws(21), ws(30), ws(47), ws(72), ws(75), ws(76), ws(82), ws(93)
t_agents, t_charge, t_not, t_writing, t_as, t_pleaded, t_already, t_end = ws(100), ws(107), ws(109), ws(113), ws(115), ws(127), ws(146), W[-1]["end"]
print(f"cues: may {t_may:.2f} two {t_two:.2f} in {t_in:.2f} and {t_and:.2f} stops {t_stops:.2f} that {t_that:.2f} world {t_world:.2f} "
      f"aug {t_aug:.2f} agents {t_agents:.2f} writing {t_writing:.2f} as {t_as:.2f} pleaded {t_pleaded:.2f} already {t_already:.2f} end {t_end:.2f}")

BPM = 120
BEAT = 60 / BPM


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def auto(points):
    """piecewise-linear automation curve over the timeline: [(t, v), ...]"""
    ts, vs = zip(*sorted(points))
    return np.interp(T, ts, vs).astype(np.float32)


def lp_var(x, fc_curve, order=2):
    """time-varying low-pass without zipper noise: a bank of fixed filters, crossfaded per sample in log-frequency."""
    fc = np.clip(np.asarray(fc_curve, np.float64)[: len(x)], 60, 15000)
    lo, hi = np.log2(fc.min()), np.log2(fc.max())
    if hi - lo < 0.05:
        return sosfilt(butter(order, float(fc.mean()), "lowpass", fs=SR, output="sos"), x)
    bank_f = 2 ** np.linspace(lo, hi, max(3, int((hi - lo) * 3) + 2))
    pos = (np.log2(fc) - lo) / (hi - lo) * (len(bank_f) - 1)
    y = np.zeros_like(x, dtype=np.float64)
    for k, f in enumerate(bank_f):
        w = np.clip(1 - np.abs(pos - k), 0, 1)
        if w.max() <= 0:
            continue
        y += sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x) * w
    return y.astype(np.float32)


def hp(x, f, o=2):
    return sosfilt(butter(o, f, "highpass", fs=SR, output="sos"), x)


def lp(x, f, o=2):
    return sosfilt(butter(o, f, "lowpass", fs=SR, output="sos"), x)


def saw(freq, n, phase=0.0):
    ph = (phase + np.cumsum(np.full(n, freq) / SR)) % 1.0
    return 2 * ph - 1


def adsr(n, a, r, sustain_len):
    e = np.ones(n, np.float32)
    ka = min(n, max(1, int(a * SR)))
    e[:ka] = np.linspace(0, 1, ka) ** 1.5
    ks = int(sustain_len * SR)
    kr = max(1, n - ks)
    if ks < n:
        e[ks:] = np.linspace(1, 0, n - ks) ** 2
    return e


def place(dst, src, at):
    i = int(at * SR)
    if i >= len(dst):
        return
    i0 = max(0, i)
    src = src[i0 - i:]
    j = min(len(dst), i0 + len(src))
    dst[i0:j] += src[: j - i0]


# ---------------------------------------------------------------- chord plan: (start, end, [midi notes], section)
D, F, A, Bb, G, C, E, Eb = 50, 53, 57, 46, 43, 48, 52, 51
chords = []


def prog(t0, t1, seq, bar=2.0, sec=""):
    t = t0
    i = 0
    while t < t1 - 0.05:
        chords.append((t, min(t + bar, t1), seq[i % len(seq)], sec))
        t += bar
        i += 1


Dm, Bbmaj, Gm, Amaj, Fmaj, Cmaj = [38, 50, 53, 57], [34, 46, 50, 53], [43, 50, 55, 58], [45, 49, 52, 57], [41, 48, 53, 57], [36, 48, 52, 55]
Dmaj9, Gmaj, Bm, Dmaj = [38, 50, 54, 57, 64], [43, 50, 55, 59], [47, 50, 54, 59], [38, 50, 54, 57]
Ebmaj = [39, 51, 55, 58]
prog(0, t_may, [Dm, Dm, Bbmaj, Amaj], 2.2, "hook")
prog(t_may, t_in, [Dm, Bbmaj, Gm, Amaj], 2.0, "attack")
prog(t_in, t_and, [Dm, Fmaj, Cmaj, Bbmaj], 2.0, "save")
chords.append((t_and, t_stops + 0.1, [62, 69], "stop"))
chords.append((t_that - 0.2, t_world, [38, 45, 50], "switch"))
prog(t_world, t_aug, [Dmaj, Gmaj, Bm, Gmaj], 2.0, "hero")
prog(t_aug, t_writing, [Dm, Ebmaj, Dm, Ebmaj, Gm, Amaj], 2.0, "turn")
chords.append((t_as - 0.1, t_pleaded, [38, 45, 51], "teen"))
prog(t_pleaded, t_already, [Dm, Bbmaj, Fmaj, Cmaj], 2.2, "court")
chords.append((t_already - 0.1, t_end, Dmaj9, "resolve"))

# ---------------------------------------------------------------- PAD (detuned saws, slow envelopes, moving low-pass)
pad = np.zeros((N, 2), np.float32)
for (c0, c1, notes, sec) in chords:
    rel = 0.8 if sec not in ("turn",) else 0.4
    if sec == "turn" and c1 >= t_writing - 0.01:
        rel = 0.02   # hard drop on "Writing"
    n = int((c1 - c0 + rel) * SR)
    att = {"hero": 0.9, "resolve": 1.2, "stop": 0.05, "switch": 1.2, "teen": 0.6}.get(sec, 0.35)
    e = adsr(n, att, rel, c1 - c0)
    for side, det in ((0, -1), (1, 1)):
        acc = np.zeros(n, np.float32)
        for m in notes:
            f = hz(m)
            for cents in (-9 * det, 0, 6 * det):
                acc += saw(f * 2 ** (cents / 1200), n, rng.uniform()) * (0.6 if m < 45 else 0.35)
            if sec == "stop":
                acc += np.sin(2 * np.pi * f * np.arange(n) / SR) * 1.5
        acc *= e
        place(pad[:, side], acc, c0)
pad_fc = auto([(0, 500), (t_may - 0.5, 700), (t_may, 700), (t_two, 1100), (t_in - 0.3, 1800), (t_in, 900), (t_and - 0.5, 1700),
               (t_and, 2500), (t_that, 300), (t_world - 0.2, 900), (t_world + 1.5, 2600), (t_aug - 0.2, 2200), (t_aug, 600),
               (t_writing, 1600), (t_as, 350), (t_pleaded - 0.2, 500), (t_pleaded, 900), (t_already, 1100), (t_end, 1800), (TOTAL, 1800)])
for s in (0, 1):
    pad[:, s] = lp_var(pad[:, s], pad_fc)

# ---------------------------------------------------------------- SUB-BASS pulse
sub = np.zeros(N, np.float32)


def root_at(t):
    for (c0, c1, notes, sec) in chords:
        if c0 <= t < c1:
            return notes[0], sec
    return None, None


def sub_note(f, length, punch=1.0):
    n = int(length * SR)
    tt = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * 2 * f * tt) + 0.12 * np.sin(2 * np.pi * 3 * f * tt)
    e = (1 - np.exp(-tt / 0.004)) * np.exp(-tt / (0.18 * punch))
    return (x * e).astype(np.float32)


def grid(t0, t1, step):
    k = np.ceil(t0 / step)
    out = []
    while k * step < t1 - 0.02:
        out.append(k * step)
        k += 1
    return out


# hook: heartbeat (two hits per 1.1 s)
for b in grid(0.0, t_may - 0.3, 1.1):
    m, _ = root_at(b)
    if m:
        place(sub, sub_note(hz(m), 0.5, 1.3), b)
        place(sub, sub_note(hz(m), 0.4, 1.0) * 0.6, b + 0.24)
# attack: 8ths, louder from 'Two hundred'
for b in grid(t_may, t_in - 0.05, BEAT / 2):
    m, _ = root_at(b)
    if m:
        acc = 1.0 if (b / (BEAT / 2)) % 2 < 0.5 else 0.7
        place(sub, sub_note(hz(m), 0.3, 0.8) * acc * (1.0 if b > t_two else 0.8), b)
# save: 8ths lighter
for b in grid(t_in, t_and - 0.1, BEAT / 2):
    m, _ = root_at(b)
    if m:
        place(sub, sub_note(hz(m), 0.28, 0.7) * 0.75, b)
# hero: soft quarters
for b in grid(t_world + 0.9, t_aug - 0.3, BEAT):
    m, _ = root_at(b)
    if m:
        place(sub, sub_note(hz(m), 0.6, 1.8) * 0.55, b)
# turn: 8ths, dropout on 'The charge?'
for b in grid(t_aug + 0.4, t_writing - 0.12, BEAT / 2):
    if t_charge - 0.1 < b < t_not - 0.1:
        continue
    m, _ = root_at(b)
    if m:
        place(sub, sub_note(hz(m), 0.3, 0.8) * (0.95 if b > t_agents else 0.75), b)
# teen: slow half-note pulse
for b in grid(t_as + 0.2, t_pleaded - 0.1, BEAT * 2):
    place(sub, sub_note(hz(38), 0.9, 2.5) * 0.7, b)
# court: soft quarters
for b in grid(t_pleaded + 0.3, t_already - 0.2, BEAT * 1.1):
    m, _ = root_at(b)
    if m:
        place(sub, sub_note(hz(m), 0.6, 1.6) * 0.45, b)
sub = lp(sub, 220, 4)
# cut anything past the drop/near-silence boundaries hard
for a0, a1 in ((t_and, t_that - 0.2), (t_writing - 0.03, t_as - 0.1)):
    sub[int(a0 * SR):int(a1 * SR)] = 0

# ---------------------------------------------------------------- KICK (attack + turn)
kick = np.zeros(N, np.float32)


def kick_hit():
    n = int(0.35 * SR)
    tt = np.arange(n) / SR
    f = 45 + 90 * np.exp(-tt * 35)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
    x[:int(0.004 * SR)] += np.random.default_rng(1).standard_normal(int(0.004 * SR)) * 0.3
    return x.astype(np.float32)


for b in grid(t_two, t_in - 0.3, BEAT):
    place(kick, kick_hit() * 0.8, b)
for b in grid(t_agents, t_charge - 0.1, BEAT):
    place(kick, kick_hit() * 0.75, b)
for b in grid(t_not, t_writing - 0.15, BEAT / 2):
    place(kick, kick_hit() * 0.6, b)

# ---------------------------------------------------------------- HATS (ticking)
hats = np.zeros((N, 2), np.float32)
hn = rng.standard_normal(int(0.08 * SR))


def hat(dec=0.03, open_=False):
    n = int((0.25 if open_ else 0.08) * SR)
    x = rng.standard_normal(n)
    x = hp(x, 7000, 4)
    tt = np.arange(n) / SR
    return (x * np.exp(-tt / (0.12 if open_ else dec))).astype(np.float32)


def hat_track(t0, t1, step, lvl, accent_every=4, pan=0.3, swing=0.0, glitch=False):
    for k, b in enumerate(grid(t0, t1, step)):
        a = lvl * (1.0 if k % accent_every == 0 else 0.55) * rng.uniform(0.85, 1.0)
        h = hat(0.02 + 0.015 * (k % accent_every == 0))
        if glitch and rng.uniform() < 0.18:   # stutter: 3 quick repeats
            for r in range(3):
                p = rng.uniform(-1, 1) * pan
                place(hats[:, 0], h * a * 0.6 * (1 - p), b + r * step / 3)
                place(hats[:, 1], h * a * 0.6 * (1 + p), b + r * step / 3)
            continue
        p = pan * (1 if k % 2 else -1)
        place(hats[:, 0], h * a * (1 - p), b + (swing if k % 2 else 0))
        place(hats[:, 1], h * a * (1 + p), b + (swing if k % 2 else 0))


hat_track(1.1, t_may - 0.2, BEAT, 0.25)
hat_track(t_may + 0.2, t_two, BEAT / 2, 0.45)
hat_track(t_two, t_in - 0.2, BEAT / 4, 0.55)
hat_track(t_in + 0.5, t_and - 0.2, BEAT / 2, 0.4)
hat_track(t_and - 2.0, t_and - 0.1, BEAT / 4, 0.35)
hat_track(t_aug + 0.3, t_charge - 0.1, BEAT / 4, 0.5, glitch=True)
hat_track(t_not, t_writing - 0.12, BEAT / 4, 0.55, glitch=True)
hat_track(t_as + 0.3, t_pleaded - 0.1, BEAT, 0.35)   # slow clock tick
hat_track(t_pleaded + 0.5, t_already - 0.3, BEAT * 1.1, 0.2)

# ---------------------------------------------------------------- ARP (pluck saws, 16ths)
arp = np.zeros((N, 2), np.float32)


def pluck(f, length=0.16, bright=1.0):
    n = int(length * SR)
    tt = np.arange(n) / SR
    x = saw(f, n) * 0.6 + np.sign(np.sin(2 * np.pi * f * 1.003 * tt)) * 0.3
    x = lp(x, 900 + 3500 * bright)
    return (x * (1 - np.exp(-tt / 0.002)) * np.exp(-tt / 0.07)).astype(np.float32)


def arp_track(t0, t1, step, lvl, bright_curve, glitch=False, up=12):
    for k, b in enumerate(grid(t0, t1, step)):
        notes = None
        for (c0, c1, ns, sec) in chords:
            if c0 <= b < c1:
                notes = ns
        if not notes:
            continue
        pat = [notes[1], notes[2], notes[3] if len(notes) > 3 else notes[1] + 12, notes[2]]
        m = pat[k % 4] + up
        br = float(bright_curve[min(int(b * SR), N - 1)])
        p = pluck(hz(m), 0.18, br) * lvl
        if glitch and rng.uniform() < 0.15:
            frag = p[: int(0.02 * SR)]
            p = np.tile(frag, 4)[: len(p)]
            p = np.round(p * 6) / 6   # crush
        pn = 0.35 * np.sin(k * 0.7)
        place(arp[:, 0], p * (1 - pn), b)
        place(arp[:, 1], p * (1 + pn), b + 0.011)   # tiny delay for width


bright = auto([(0, 0.1), (t_may, 0.1), (t_two, 0.4), (t_in - 0.3, 0.9), (t_in, 0.3), (t_and, 0.8), (t_aug, 0.2), (t_writing, 0.7), (TOTAL, 0.5)])
arp_track(t_may + BEAT * 2, t_in - 0.1, BEAT / 4, 0.5, bright)
arp_track(t_in + 0.4, t_and - 0.1, BEAT / 4, 0.42, bright)
arp_track(t_world + 0.3, t_aug - 0.4, BEAT / 2, 0.25, auto([(0, 0.5), (TOTAL, 0.5)]), up=24)   # bell-like hero arp
arp_track(t_aug + 1.0, t_charge - 0.1, BEAT / 4, 0.45, bright, glitch=True)
arp_track(t_not, t_writing - 0.12, BEAT / 4, 0.5, bright, glitch=True)
# a simple delay on the arp
dl = int(BEAT * 0.75 * SR)
for s in (0, 1):
    a = arp[:, s].copy()
    arp[dl:, 1 - s] += a[:-dl] * 0.3
arp[int((t_writing - 0.03) * SR):int((t_as - 0.1) * SR)] = 0
arp[int(t_and * SR):int((t_that - 0.2) * SR)] = 0

# ---------------------------------------------------------------- RISERS + DRONES
fx = np.zeros((N, 2), np.float32)


def riser(d):
    n = int(d * SR)
    tt = np.arange(n) / SR
    u = tt / d
    x = rng.standard_normal(n)
    y = lp_var(x, (400 + 7000 * u ** 2).astype(np.float32))
    y = hp(y, 200)
    tone = np.sin(2 * np.pi * np.cumsum(110 * (1 + 3 * u ** 2)) / SR) * 0.4
    return ((y * 0.6 + tone) * u ** 2.5).astype(np.float32)


for (t1, d, lvl) in ((t_may, 1.3, 0.5), (t_two, 1.2, 0.35), (t_and, 2.2, 0.55), (t_world, 1.6, 0.35), (t_writing - 0.03, 1.7, 0.6)):
    r = riser(d) * lvl
    place(fx[:, 0], r, t1 - d)
    place(fx[:, 1], r, t1 - d)
# low dark drone layer for the turn and teen sections (detuned sines + slow wobble)
dr = (np.sin(2 * np.pi * 73.42 * T) + np.sin(2 * np.pi * 73.9 * T) + 0.5 * np.sin(2 * np.pi * 77.78 * T)) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.3 * T))
dr_env = auto([(0, 0), (t_aug, 0), (t_aug + 1, 0.35), (t_writing - 0.03, 0.5), (t_writing, 0), (t_as, 0), (t_as + 0.8, 0.5), (t_pleaded, 0.35),
               (t_pleaded + 1.5, 0), (TOTAL, 0)])
fx[:, 0] += dr * dr_env
fx[:, 1] += dr * dr_env

# ---------------------------------------------------------------- MASTER
# gains per stem
mix = pad * 0.32 + arp * 0.55 + hats * 0.45 + fx * 0.35
mix[:, 0] += sub * 0.9 + kick * 0.8
mix[:, 1] += sub * 0.9 + kick * 0.8
# section intensity (overall level automation; music builds through the attack)
lvl = auto([(0, 0.0), (0.15, 0.6), (t_may - 0.2, 0.7), (t_may, 0.75), (t_two, 0.85), (t_in - 0.1, 1.0), (t_in, 0.75), (t_and - 0.1, 0.95),
            (t_and, 0.35), (t_stops - 0.1, 0.12), (t_stops + 0.15, 0.0), (t_that - 0.2, 0.0), (t_that + 0.6, 0.45), (t_world, 0.6),
            (t_world + 1.2, 0.95), (t_aug - 0.2, 0.9), (t_aug, 0.7), (t_agents, 0.85), (t_writing - 0.05, 1.0), (t_writing - 0.02, 0.0),
            (t_as - 0.1, 0.0), (t_as + 0.6, 0.6), (t_pleaded, 0.55), (t_already, 0.6), (t_already + 0.6, 0.55), (t_end - 0.15, 0.0), (TOTAL, 0.0)])
mix *= lvl[:, None]
# soft saturation + a touch of room
mix = np.tanh(mix * 1.2) / 1.2
ir_n = int(1.2 * SR)
ir = rng.standard_normal(ir_n) * np.exp(-5 * np.arange(ir_n) / ir_n)
ir = lp(ir, 4000)
for s in (0, 1):
    wet = fftconvolve(mix[:, s], ir * (1 if s else -1))[:N]
    mix[:, s] = mix[:, s] * 0.82 + wet / (np.max(np.abs(wet)) + 1e-9) * np.max(np.abs(mix[:, s])) * 0.22
mix = hp(mix.T, 30).T
# hard silence windows (applied after reverb so tails cannot leak): the drop and everything after the last word
fade = int(0.02 * SR)
w0, w1 = int((t_writing - 0.02) * SR), int((t_as - 0.12) * SR)
mix[w0:w1] = 0
mix[w0 - fade:w0] *= np.linspace(1, 0, fade)[:, None]
e0 = int((t_end - 0.12) * SR)
mix[e0:] = 0
mix[e0 - int(0.6 * SR):e0] *= np.linspace(1, 0, int(0.6 * SR))[:, None] ** 2
mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.89
sf.write(str(proj / "audio" / "score.wav"), mix.astype(np.float32), SR)
print(f"score.wav {N / SR:.2f}s, silent {w0 / SR:.2f}-{w1 / SR:.2f} and from {e0 / SR:.2f}")
