#!/usr/bin/env python3
"""Step 7 - the sound bed: voice + room tone + procedural SFX (+ optional `music:` score bed).

Reads <project>/shots.yaml and writes <project>/audio/mix.wav (48 kHz stereo, -14 LUFS).

  shots.yaml
    room_tone: {kind: interior|exterior, level_db: -40}
    ambience: {...}                # optional scene beds ("background life") - see scripts/ambience.py
    sfx_duck_db: 6                 # SFX dip this much while someone is talking
    sfx:                           # optional absolute-time cues
      - {name: rumble, at: 3.0, gain_db: -10, dur: 4}
    shots:
      - id: s05
        sfx:                       # cue times relative to the shot start
          - {name: gunshot, at: 0.0, gain_db: -4}
          - {name: crowd_murmur, at: 0.0, gain_db: -18, dur: 3, pan: -0.3}
          - {file: sfx/pouring_wine.wav, start: 5.1, len: 0.7, gain_db: -12}   # a slice of a free recording
        transition_in: whip        # whip transitions get an automatic whip_pan whoosh

Usage: python scripts/mix_audio.py projects/my_story
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sfx as S  # noqa: E402
from common import SR, db, load_wav, save_wav  # noqa: E402
from timeline import load_project  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--stems", action="store_true", help="also write audio/stem_voice.wav, stem_sfx.wav and stem_amb.wav to check SFX vs voice")
    a = ap.parse_args()
    proj = Path(a.project)
    cfg, words = load_project(proj)
    total = cfg["_total"] + 0.1
    n = int(total * SR)

    voice = np.zeros(n, np.float32)
    v = load_wav(proj / cfg.get("voice", "audio/voice.wav"))
    voice[: min(n, len(v))] = v[:n]

    L = np.zeros(n, np.float32)
    R = np.zeros(n, np.float32)
    cues = list(cfg.get("sfx") or [])
    for s in cfg["shots"]:
        for c in s.get("sfx") or []:
            c = dict(c)
            c["at"] = s["_start"] + float(c.get("at", 0))
            cues.append(c)
        if s.get("transition_in") == "whip":
            cues.append({"name": "whip_pan", "at": max(0, s["_start"] - 0.18), "gain_db": -12, "seed": len(cues)})
    for i, c in enumerate(cues):
        if c.get("file"):   # your own sample (e.g. CC0 from Wikimedia Commons / freesound) instead of a procedural one
            x = load_wav(proj / c["file"])
            if "start" in c or "len" in c:   # use one slice of a longer recording
                a0 = int(float(c.get("start", 0)) * SR)
                x = x[a0:a0 + int(float(c.get("len", len(x) / SR)) * SR)].copy()
            fd = min(len(x) // 4, int(float(c.get("fade", 0.02)) * SR))
            if fd:
                x[:fd] *= np.linspace(0, 1, fd)
                x[-fd:] *= np.linspace(1, 0, fd)
            x = S.norm(x, 0.8) * db(float(c.get("gain_db", -10)))   # same peak scale as the procedural effects
        else:
            x = S.make(c["name"], int(c.get("seed", i)), c.get("dur"), float(c.get("pitch", 1.0))) * db(float(c.get("gain_db", -10)))
        pan = float(c.get("pan", 0.0))
        gl, gr = np.sqrt((1 - pan) / 2) * 1.414, np.sqrt((1 + pan) / 2) * 1.414
        S.place(L, x * gl, float(c["at"]))
        S.place(R, x * gr, float(c["at"]))

    # duck SFX under the voice
    env = np.sqrt(uniform_filter1d(voice ** 2, int(0.05 * SR)))
    talking = (env > 0.02).astype(np.float32)
    talking = uniform_filter1d(talking, int(0.25 * SR))
    talking = np.clip(talking * 1.5, 0, 1)
    duck = 1 - (1 - db(-float(cfg.get("sfx_duck_db", 6)))) * talking
    L *= duck
    R *= duck

    # background life: scene-matched ambience beds (see scripts/ambience.py), ducked slowly under speech
    amb = np.zeros((n, 2), np.float32)
    if cfg.get("ambience"):
        import ambience as A
        speech = voice[env > 0.02]
        vref = float(np.sqrt(np.mean(speech.astype(np.float64) ** 2))) if len(speech) else 0.1
        slow = uniform_filter1d((env > 0.02).astype(np.float32), int(0.9 * SR))
        slow = np.clip(np.maximum(slow * 2.0, uniform_filter1d(talking, int(0.3 * SR))), 0, 1)
        amb, names = A.render(cfg, proj, n, vref, slow)
        used = sorted({b for b in names if b})
        print("ambience beds:", ", ".join(used) or "none")

    # optional music bed (added 10 Dec 2026): a pre-rendered stereo score, level set relative to the speech,
    # sidechain-ducked under the voice.  shots.yaml: music: {file: audio/score.wav, level_db: -17, duck_db: 5}
    mus = np.zeros((n, 2), np.float32)
    if cfg.get("music"):
        import soundfile as _sf
        mc = cfg["music"]
        mx, msr = _sf.read(str(proj / mc["file"]), dtype="float32", always_2d=True)
        if msr != SR:
            raise SystemExit(f"music must be {SR} Hz")
        if mx.shape[1] == 1:
            mx = np.repeat(mx, 2, 1)
        k = min(n, len(mx))
        mus[:k] = mx[:k, :2]
        sp = voice[env > 0.02]
        vref_m = float(np.sqrt(np.mean(sp.astype(np.float64) ** 2))) if len(sp) else 0.1
        mm = np.abs(mus).max(1)
        live = mus[mm > 1e-4]
        mref = float(np.sqrt(np.mean(live.astype(np.float64) ** 2))) if len(live) else 1.0
        mus *= vref_m / mref * db(float(mc.get("level_db", -18)))
        # duck: fast-ish attack, slower release, so the bed breathes back up in the gaps
        sc = uniform_filter1d((env > 0.02).astype(np.float32), int(0.12 * SR))
        sc = np.clip(sc * 2.0, 0, 1)
        rel = np.empty_like(sc)
        a_rel = np.exp(-1 / (0.35 * SR))
        from scipy.signal import lfilter as _lf
        rel = np.maximum(sc, _lf([1 - a_rel], [1, -a_rel], sc).astype(np.float32))
        mus *= (1 - (1 - db(-float(mc.get("duck_db", 5)))) * np.clip(rel, 0, 1))[:, None]
        print(f"music bed: {mc['file']} at {mc.get('level_db', -18)} dB re speech, ducked {mc.get('duck_db', 5)} dB")
    rt = cfg.get("room_tone") or {}
    tone = S.room_tone(total, kind=rt.get("kind", "interior")) * db(float(rt.get("level_db", -40)))
    tone2 = np.roll(S.room_tone(total, seed=11, kind=rt.get("kind", "interior")), SR) * db(float(rt.get("level_db", -40)))

    # optional hard_silence (added 11 Dec 2026): [[t0, t1], ...] seconds where everything except the voice drops to zero
    # (SFX, ambience, room tone and music), with 20 ms ramps, e.g. under a flip line.
    for hs in cfg.get("hard_silence") or []:
        g = np.ones(n, np.float32)
        i0, i1, fr = int(float(hs[0]) * SR), int(float(hs[1]) * SR), int(0.02 * SR)
        g[i0:i1] = 0
        g[max(0, i0 - fr):i0] = np.linspace(1, 0, i0 - max(0, i0 - fr))
        g[i1:i1 + fr] = np.linspace(0, 1, len(g[i1:i1 + fr]))
        L *= g
        R *= g
        for tt in (tone, tone2):
            k = min(len(tt), n)
            tt[:k] *= g[:k]
        amb *= g[:, None]
        mus *= g[:, None]
        print(f"hard silence {hs[0]:.2f}-{hs[1]:.2f}s (voice only)")
    mix = np.stack([voice + L + tone, voice + R + tone2], -1) + amb + mus
    if a.stems:
        save_wav(proj / "audio" / "stem_amb.wav", amb)
        save_wav(proj / "audio" / "stem_voice.wav", voice)
        save_wav(proj / "audio" / "stem_sfx.wav", np.stack([L, R], -1))
        save_wav(proj / "audio" / "stem_music.wav", mus)
    # end_silence: true silence after the last spoken word (the "verdict, then silence" beat)
    if cfg.get("end_silence") and words:
        t0 = float(words[-1]["end"]) + float(cfg.get("end_silence_lead", 0.12))
        i0, fl = int(t0 * SR), int(0.12 * SR)
        ramp = np.ones(n, np.float32)
        ramp[i0:i0 + fl] = np.linspace(1, 0, len(ramp[i0:i0 + fl]))
        ramp[i0 + fl:] = 0
        mix *= ramp[:, None]
    mix /= max(1.0, np.max(np.abs(mix)) / 0.97)
    raw = proj / "audio" / "_mix_raw.wav"
    save_wav(raw, mix)
    out = proj / "audio" / "mix.wav"
    # loudness: measure, then one static gain (keeps the end silence truly silent, no pumping)
    import json as _j
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(raw), "-af", f"loudnorm=I={a.lufs}:TP=-1.5:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    meas = _j.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])
    gain = a.lufs - float(meas["input_i"])
    # a brick-wall limiter catches the few voice peaks the gain pushes past -1.5 dBTP
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af",
                    f"volume={gain + 0.4:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=false",
                    "-ar", str(SR), "-ac", "2", str(out)], check=True)
    raw.unlink()
    print(f"mix.wav: {total:.2f}s, {len(cues)} sfx cues, room tone {rt.get('kind','interior')} @ {rt.get('level_db',-40)} dB")


if __name__ == "__main__":
    main()
