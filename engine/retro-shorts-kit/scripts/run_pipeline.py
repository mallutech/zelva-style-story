#!/usr/bin/env python3
"""One command from script to MP4 (after images are in images/ and shots.yaml exists).

  python scripts/run_pipeline.py projects/my_story                # voice -> timing -> key -> lint -> mix -> render
  python scripts/run_pipeline.py projects/my_story --from mix      # resume at a step
  python scripts/run_pipeline.py projects/my_story --recorded      # you supplied audio/voice.wav yourself
  python scripts/run_pipeline.py projects/my_story --preview       # 540x960 quick check

Steps: voice, timing, key, lint, mix, render
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["voice", "timing", "key", "lint", "mix", "render"]


def run(*args):
    print(f"\n=== {' '.join(str(a) for a in args)}")
    r = subprocess.run([sys.executable, *map(str, args)])
    if r.returncode:
        sys.exit(f"step failed: {args[0]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--from", dest="start", default="voice", choices=STEPS)
    ap.add_argument("--recorded", action="store_true", help="skip TTS; use your own audio/voice.wav")
    ap.add_argument("--reuse", action="store_true", help="TTS: keep existing line wavs (recordings / ElevenLabs takes)")
    ap.add_argument("--whisper-model", default="base.en")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    p = Path(a.project)
    todo = STEPS[STEPS.index(a.start):]
    if "voice" in todo and not a.recorded:
        run(HERE / "tts_local.py", p, *(["--reuse"] if a.reuse else []))
    if "timing" in todo:
        run(HERE / "word_timing.py", p, "--model", a.whisper_model)
    if "key" in todo:
        run(HERE / "key_green.py", p)
    if not (p / "shots.yaml").exists():
        run(HERE / "storyboard.py", "draft", p)
        sys.exit("\nNo shots.yaml yet: a draft was written to shots.draft.yaml. Assign images, save as shots.yaml, "
                 "then re-run with --from lint.")
    if "lint" in todo:
        run(HERE / "storyboard.py", "lint", p)
    if "mix" in todo:
        run(HERE / "mix_audio.py", p)
    if "render" in todo:
        run(HERE / "compose.py", p, *(["--preview"] if a.preview else []))


if __name__ == "__main__":
    main()
