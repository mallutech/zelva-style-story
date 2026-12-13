#!/usr/bin/env python3
"""Step 3a - free voices with Piper (local, open-source TTS).

Reads <project>/script_by_character.md, speaks every line with the voice mapped to
its character, and writes:
  audio/lines/NNN_SPEAKER.wav   one file per line (re-record any of them by hand and re-run with --reuse)
  audio/voice.wav               the full voice track, 48 kHz mono, lines joined with short gaps
  audio/lines.json              start/end of every line inside voice.wav

Voice map: <project>/voices.yaml (optional), e.g.
  NARRATOR: {voice: en_US-ryan-medium, length_scale: 1.08}
  JELL:     {voice: en_GB-alan-medium, length_scale: 0.95}
  _gap: 0.28          # seconds between lines
  _tail: 1.5          # silence after the verdict line

Paid upgrade (optional): generate the same NNN_SPEAKER.wav files in ElevenLabs or record
them yourself, drop them in audio/lines/ with the same names and run with --reuse.

Usage: python scripts/tts_local.py projects/my_story [--reuse]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KIT, SR, load_wav, parse_script_by_character, save_wav, write_json  # noqa: E402

DEFAULT_ROTATION = ["en_GB-alan-medium", "en_US-joe-medium", "en_US-amy-medium"]


def trim_silence(x, thr=0.008, pad=0.04):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    a = max(0, idx[0] - int(pad * SR))
    b = min(len(x), idx[-1] + int(pad * SR))
    return x[a:b]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--reuse", action="store_true", help="keep existing line wavs (recorded/ElevenLabs takes)")
    a = ap.parse_args()
    proj = Path(a.project)
    lines = parse_script_by_character(proj / "script_by_character.md")
    if not lines:
        sys.exit("no 'SPEAKER: text' lines found in script_by_character.md")
    cfg = {}
    if (proj / "voices.yaml").exists():
        cfg = yaml.safe_load((proj / "voices.yaml").read_text()) or {}
    gap, tail = float(cfg.get("_gap", 0.28)), float(cfg.get("_tail", 1.5))
    voice_dir = KIT / "assets" / "voices"
    rot = iter(DEFAULT_ROTATION * 10)
    speakers = {}
    for ln in lines:
        s = ln["speaker"]
        if s not in speakers:
            c = dict(cfg.get(s) or {})
            c.setdefault("voice", "en_US-ryan-medium" if s == "NARRATOR" else next(rot))
            c.setdefault("length_scale", 1.08 if s == "NARRATOR" else 1.0)
            speakers[s] = c
    outdir = proj / "audio" / "lines"
    outdir.mkdir(parents=True, exist_ok=True)

    track, meta, t = [], [], 0.0
    for ln in lines:
        c = speakers[ln["speaker"]]
        f = outdir / f"{ln['idx']:03d}_{ln['speaker']}.wav"
        if not (a.reuse and f.exists()):
            model = voice_dir / f"{c['voice']}.onnx"
            if not model.exists():
                sys.exit(f"voice {model} missing - run scripts/setup_check.py")
            with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as tf:
                tf.write(ln["text_spoken"])
            cmd = [sys.executable, "-m", "piper", "-m", str(model), "-i", tf.name, "-f", str(f),
                   "--length-scale", str(c["length_scale"]),
                   "--noise-scale", str(c.get("noise_scale", 0.6)),
                   "--sentence-silence", str(c.get("sentence_silence", 0.25))]
            subprocess.run(cmd, check=True, capture_output=True)
            print(f"  spoke {f.name}: {ln['text_spoken'][:60]}")
        x = trim_silence(load_wav(f))
        x = x / (np.max(np.abs(x)) + 1e-9) * 0.89          # peak-normalise each line
        track.append(x)
        meta.append({"idx": ln["idx"], "speaker": ln["speaker"], "text": ln["text_display"],
                     "start": round(t, 3), "end": round(t + len(x) / SR, 3)})
        t += len(x) / SR
        g = float(c.get("gap_after", gap))
        track.append(np.zeros(int(g * SR), np.float32))
        t += g
    track.append(np.zeros(int(tail * SR), np.float32))
    voice = np.concatenate(track)
    save_wav(proj / "audio" / "voice.wav", voice)
    write_json(proj / "audio" / "lines.json", {"duration": round(len(voice) / SR, 3), "lines": meta})
    print(f"voice.wav: {len(voice)/SR:.2f}s, {len(lines)} lines, speakers: "
          + ", ".join(f"{k}={v['voice']}" for k, v in speakers.items()))


if __name__ == "__main__":
    main()
