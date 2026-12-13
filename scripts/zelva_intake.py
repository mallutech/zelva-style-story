#!/usr/bin/env python3
"""Step 1: take the user's narration (mp3/wav/m4a) into a project and time every word. Free and local.

  uv run --with faster-whisper --with numpy --with pyyaml --with scipy python \
      skills/zelva_style_story/scripts/zelva_intake.py <project> <narration.mp3> [--tail 2.0] [--model small.en]

- Converts the file to <project>/audio/voice.wav (48 kHz mono) and adds --tail seconds of digital silence at the end
  (the "verdict, then silence" beat; mix_audio's end_silence keeps it truly silent).
- If <project>/script_by_character.md is missing, faster-whisper writes one from what it hears (one NARRATOR line per
  sentence). Check names and numbers in it (write numbers as {1925|nineteen twenty-five}), then run this again with
  --retime so captions use the corrected spelling.
- Then runs the retro kit's word_timing.py -> <project>/words.json (whisper words aligned to the script).
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

KIT = Path(os.environ.get("ZELVA_KIT") or (Path(__file__).resolve().parent.parent / "engine" / "retro-shorts-kit"))


def transcribe(wav, model):
    from faster_whisper import WhisperModel
    m = WhisperModel(model, device="cpu", compute_type="int8")
    import numpy as np   # decode with ffmpeg ourselves (avoids PyAV version clashes)
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    segs, _ = m.transcribe(np.frombuffer(pcm, np.float32).copy(), language="en", beam_size=5, vad_filter=False)
    text = " ".join(s.text.strip() for s in segs)
    import re
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("audio", nargs="?")
    ap.add_argument("--tail", type=float, default=2.0, help="seconds of silence after the last word")
    ap.add_argument("--model", default="small.en")
    ap.add_argument("--retime", action="store_true", help="only redo words.json (after fixing the script)")
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    (proj / "audio").mkdir(parents=True, exist_ok=True)
    wav = proj / "audio" / "voice.wav"
    if a.audio and not a.retime:
        src = Path(a.audio).resolve()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", f"apad=pad_dur={a.tail}",
                        "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)], check=True)
        print(f"voice.wav from {src.name} (+{a.tail}s silence)")
    if not wav.exists():
        sys.exit("no audio/voice.wav: pass the narration file")
    scr = proj / "script_by_character.md"
    if not scr.exists():
        lines = transcribe(wav, a.model)
        scr.write_text("# heard by faster-whisper: fix names/numbers, then re-run with --retime\n" +
                       "".join(f"NARRATOR: {l}\n" for l in lines))
        print(f"script_by_character.md written from the audio ({len(lines)} sentences) - check spellings")
    subprocess.run([sys.executable, str(KIT / "scripts" / "word_timing.py"), str(proj), "--model", a.model], check=True)


if __name__ == "__main__":
    main()
