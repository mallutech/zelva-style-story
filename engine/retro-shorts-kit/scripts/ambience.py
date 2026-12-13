#!/usr/bin/env python3
"""Background life: scene-matched ambience beds under every shot, crossfaded at cuts.

Used by mix_audio.py when shots.yaml has an `ambience:` block. Each bed is rendered once
for the whole timeline, so a scene you cut back to picks up where it left off (no restart),
and it is only heard while a shot that uses it is on screen.

  ambience:
    level_db: 0                 # master trim for every bed
    crossfade: 0.35             # seconds, equal-power crossfade at scene cuts
    duck_db: 6                  # beds dip this much while someone is talking (slow, no pumping)
    by_bg:                      # which bed plays under which background plate (matched on file stem)
      bg_speakeasy: speakeasy
      bg_bronx_1933: street_day
    beds:
      speakeasy:
        - {file: sfx/restaurant_ambience.wav, gain_db: -24, lowpass: 2600, skip: 3}
        - {events: [{name: glass_clink}], every: [2.5, 6], gain_db: -30, pan: 0.7}
        - {hum: 60, gain_db: -46}
      street_day:
        - {file: sfx/karlova_0001.wav, gain_db: -26, lowpass: 3000, highpass: 120}
        - {events: [{name: horse_cart, dur: 5}], every: [6, 10], gain_db: -28, lowpass: 2500}
  shots:
    - id: s07
      ambience: speakeasy        # per-shot override (or `ambience: none` for a dry shot)

Layer types (all take gain_db, lowpass, highpass, pan/width):
  file:   loop a long recording (random start, 1 s loop crossfades; `skip` seconds trims a bad start,
          `use: [a, b]` limits it to one stretch). Mono files get a decorrelated stereo image.
  noise:  pink|brown|white noise (`band: [lo, hi]`, `am_hz` for a fan's whirr / slow gusts with `am_depth`).
  hum:    mains-like tone at this frequency plus harmonics.
  events: scatter one-shots at random gaps (`every: [min, max]` seconds). Each event is a procedural
          sfx (`name`, optional dur/pitch) or a slice of a file (`file`, `start`, `dur`). Random pan within
          +-pan, random level within +-`jitter_db`, optional `reverb: 0.3` for distance.
          `at: [t1, t2]` places them at fixed timeline seconds instead (e.g. a cart passing in one shot).

gain_db is relative to the narration's speech level (0 = as loud as the voice). The house rule is a
bed about 24 dB under the voice, so the sum of a bed's layers usually sits around -22 to -26.
"""
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sfx as S  # noqa: E402
from common import SR, db, load_wav  # noqa: E402

_cache = {}


def _load(path):
    if path not in _cache:
        _cache[path] = load_wav(path)
    return _cache[path]


def _rms(x):
    return float(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12)


def _filt(x, lo=None, hi=None):
    if hi:
        x = sosfilt(butter(4, float(hi), "low", fs=SR, output="sos"), x, axis=0)
    if lo:
        x = sosfilt(butter(2, float(lo), "high", fs=SR, output="sos"), x, axis=0)
    return x.astype(np.float32)


def _loop(src, n, rng, xf=SR):
    """Fill n samples from src with random-offset chunks joined by 1 s equal-power crossfades."""
    if len(src) < 3 * xf:
        reps = int(np.ceil(n / len(src))) + 1
        return np.tile(src, reps)[:n]
    out = np.zeros(n + xf, np.float32)
    fade_in = np.sqrt(np.linspace(0, 1, xf, dtype=np.float32))
    fade_out = fade_in[::-1]
    pos = 0
    while pos < n:
        a = int(rng.integers(0, max(1, len(src) - 2 * xf)))
        chunk = src[a:].copy()
        chunk[:xf] *= fade_in
        chunk[-xf:] *= fade_out
        j = min(len(out), pos + len(chunk))
        out[pos:j] += chunk[: j - pos]
        pos += len(chunk) - xf
    return out[:n]


def _pan(x, pan):
    gl, gr = np.sqrt((1 - pan) / 2) * 1.414, np.sqrt((1 + pan) / 2) * 1.414
    return np.stack([x * gl, x * gr], -1)


def render_layer(L, n, proj, rng):
    kind = next(k for k in ("file", "noise", "hum", "events") if k in L)
    if kind == "file":
        src = _load(proj / L["file"])
        if "use" in L:
            a, b = L["use"]
            src = src[int(a * SR):int(b * SR)]
        else:
            src = src[int(float(L.get("skip", 0)) * SR):]
        src = src / _rms(src) * 0.1      # every file layer starts at the same loudness
        width = float(L.get("width", 1.0))
        left = _loop(src, n, rng)
        right = _loop(src, n, rng)       # different random offsets = wide, decorrelated stereo
        mid = (left + right) / 2
        x = np.stack([mid + (left - mid) * width, mid + (right - mid) * width], -1)
    elif kind == "noise":
        w = S.noise(n, rng, L["noise"])
        if "band" in L:
            w = S.bandpass_fft(w, *L["band"])
        if L.get("am_hz"):
            t = np.arange(n) / SR
            d = float(L.get("am_depth", 0.4))
            w = w * (1 - d + d * (0.5 + 0.5 * np.sin(2 * np.pi * float(L["am_hz"]) * t + rng.uniform(0, 6))))
        w = w / _rms(w) * 0.1
        x = np.stack([w, np.roll(w, SR // 3)], -1)
    elif kind == "hum":
        t = np.arange(n) / SR
        f = float(L["hum"])
        h = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2 * f * t) + 0.2 * np.sin(2 * np.pi * 3 * f * t)
        h = (h / _rms(h) * 0.1).astype(np.float32)
        x = np.stack([h, h], -1)
    else:
        x = np.zeros((n, 2), np.float32)
        lo, hi = L.get("every", [3, 8])
        pan, jit = float(L.get("pan", 0.6)), float(L.get("jitter_db", 4))
        times = [float(v) for v in L["at"]] if "at" in L else None   # fixed absolute times instead of random gaps
        t = times.pop(0) if times else rng.uniform(0, hi)
        while t is not None and t < n / SR:
            ev = L["events"][int(rng.integers(0, len(L["events"])))]
            if "file" in ev:
                src = _load(proj / ev["file"])
                a = float(ev.get("start", 0))
                e = src[int(a * SR):int((a + float(ev.get("dur", len(src) / SR - a))) * SR)].copy()
                f = min(len(e) // 4, int(0.02 * SR))
                if f:
                    e[:f] *= np.linspace(0, 1, f)
                    e[-f:] *= np.linspace(1, 0, f)
                e = S.norm(e, 0.8)
            else:
                e = S.make(ev["name"], int(rng.integers(0, 10_000)), ev.get("dur"),
                           float(ev.get("pitch", 1.0)) * rng.uniform(0.92, 1.08))
            if L.get("reverb"):
                e = S.reverb(e, 0.4, float(L["reverb"]), rng)
            e = e * db(rng.uniform(-jit, jit))
            st = _pan(e, rng.uniform(-pan, pan))
            i = int(t * SR)
            j = min(n, i + len(st))
            x[i:j] += st[: j - i]
            if times is not None:
                t = times.pop(0) if times else None
            else:
                t += rng.uniform(lo, hi)
        # events are scaled by peak (0.8) not RMS; -12 dB puts a typical one-shot near a loop layer's level
        x *= db(-12)
    if "pan" in L and kind != "events":
        x = x * np.array([np.sqrt(1 - L["pan"]), np.sqrt(1 + L["pan"])], np.float32)
    x = _filt(x, L.get("highpass"), L.get("lowpass"))
    return x * db(float(L.get("gain_db", -24)))


def bed_for_shot(shot, amb):
    if shot.get("ambience"):
        return None if shot["ambience"] == "none" else shot["ambience"]
    stem = Path(str(shot.get("bg", ""))).stem
    return (amb.get("by_bg") or {}).get(stem)


def render(cfg, proj, n, voice_ref, talking=None):
    """Return (stereo bed [n,2], per-shot list of bed names). voice_ref = speech RMS (linear)."""
    amb = cfg.get("ambience") or {}
    beds = amb.get("beds") or {}
    out = np.zeros((n, 2), np.float32)
    names = [bed_for_shot(s, amb) for s in cfg["shots"]]
    xf = max(1, int(float(amb.get("crossfade", 0.35)) * SR))
    for bi, (name, layers) in enumerate(beds.items()):
        mask = np.zeros(n, np.float32)
        for s, b in zip(cfg["shots"], names):
            if b == name:
                mask[int(s["_start"] * SR):int(s["_end"] * SR)] = 1
        if not mask.any():
            continue
        # linear ramp across each cut, then sqrt = equal-power crossfade between uncorrelated beds
        k = np.ones(xf, np.float32) / xf
        mask = np.sqrt(np.clip(np.convolve(mask, k, "same"), 0, 1))
        rng = np.random.default_rng(1000 + bi)
        bed = sum(render_layer(L, n, proj, rng) for L in layers)
        out += bed * mask[:, None]
    out *= voice_ref / 0.1 * db(float(amb.get("level_db", 0)))   # one master trim for all beds
    if talking is not None:
        out *= (1 - (1 - db(-float(amb.get("duck_db", 6)))) * talking)[:, None]
    return out, names
