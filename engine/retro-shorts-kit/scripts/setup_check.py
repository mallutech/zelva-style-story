#!/usr/bin/env python3
"""Step 0 - "set yourself up".

Checks the free toolchain and downloads the free assets the kit needs:
  * ffmpeg / ffprobe            (required - rendering + audio)
  * python packages             (numpy, pillow, opencv-python-headless, pyyaml, faster-whisper, piper-tts)
  * node                        (optional - only if your agent wants it)
  * Piper voices                (free, open-source local TTS, ~60 MB each, from huggingface.co/rhasspy/piper-voices)
  * Caption font                (Anton, SIL Open Font License, from github.com/google/fonts)
  * faster-whisper model        (downloaded on first use by word_timing.py)

Usage:
  python scripts/setup_check.py            # check + download missing assets
  python scripts/setup_check.py --check    # check only, download nothing
"""
import argparse
import importlib
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
VOICE_DIR = KIT / "assets" / "voices"
FONT_DIR = KIT / "assets" / "fonts"

PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en"
# name -> relative path inside piper-voices
VOICES = {
    "en_US-ryan-medium": "en_US/ryan/medium",      # deep, flat male - default NARRATOR
    "en_GB-alan-medium": "en_GB/alan/medium",      # British male - villains / officials
    "en_US-amy-medium": "en_US/amy/medium",        # female
    "en_US-joe-medium": "en_US/joe/medium",        # second US male
}
FONTS = {
    "Anton-Regular.ttf": "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf",
}
PACKAGES = [  # (import name, pip name, required)
    ("numpy", "numpy", True),
    ("PIL", "pillow", True),
    ("cv2", "opencv-python-headless", True),
    ("yaml", "pyyaml", True),
    ("faster_whisper", "faster-whisper", False),
    ("piper", "piper-tts", False),
]


def ok(msg):
    print(f"  [ok]   {msg}")


def bad(msg):
    print(f"  [MISS] {msg}")


def download(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"         downloading {url}")
    urllib.request.urlretrieve(url, tmp)
    tmp.rename(dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="only check, never download")
    ap.add_argument("--voices", nargs="*", default=list(VOICES), help="which Piper voices to fetch")
    a = ap.parse_args()
    problems = 0

    print("Binaries")
    for b, req in [("ffmpeg", True), ("ffprobe", True), ("node", False)]:
        p = shutil.which(b)
        if p:
            v = subprocess.run([b, "-version" if b != "node" else "--version"], capture_output=True, text=True).stdout.splitlines()
            ok(f"{b}: {v[0] if v else p}")
        else:
            (bad if req else print)(f"  {'[MISS]' if req else '[opt] '} {b} not found" + ("" if req else " (optional)"))
            problems += req

    print("Python packages  (python %s)" % sys.version.split()[0])
    for mod, pipname, req in PACKAGES:
        try:
            importlib.import_module(mod)
            ok(pipname)
        except Exception:
            bad(f"{pipname}  ->  pip install {pipname}" + ("" if req else "   (needed for local TTS / word timing)"))
            problems += req

    print("Free voices (Piper)")
    for v in a.voices:
        onnx = VOICE_DIR / f"{v}.onnx"
        js = VOICE_DIR / f"{v}.onnx.json"
        if onnx.exists() and js.exists():
            ok(v)
            continue
        if a.check:
            bad(f"{v} (run without --check to download)")
            continue
        for f in (onnx, js):
            if not f.exists():
                download(f"{PIPER_BASE}/{VOICES[v]}/{f.name}", f)
        ok(v)

    print("Caption font")
    for name, url in FONTS.items():
        f = FONT_DIR / name
        if f.exists():
            ok(name)
        elif a.check:
            bad(f"{name} (fallback: DejaVu/FreeSans Bold will be used)")
        else:
            try:
                download(url, f)
                ok(name)
            except Exception as e:  # font is nice-to-have
                bad(f"{name}: {e} - captions will fall back to a system bold font")

    print()
    print("READY" if problems == 0 else f"{problems} required item(s) missing - see above")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
