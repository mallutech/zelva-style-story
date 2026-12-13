"""Shared helpers: script parsing, paths, small audio utils."""
import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

KIT = Path(__file__).resolve().parent.parent
SR = 48000

LINE_RE = re.compile(r"^\s*([A-Z][A-Z0-9 _'\-]{0,30})\s*:\s*(.+)$")
SAY_RE = re.compile(r"\{([^|{}]+)\|([^{}]+)\}")   # {display|spoken}
DIRECTION_RE = re.compile(r"\[[^\]]*\]")          # [whispers] stage directions are dropped
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def norm(tok: str) -> str:
    return re.sub(r"[^a-z0-9']", "", tok.lower().replace("\u2019", "'")).strip("'")


def parse_script_by_character(path):
    """Return list of lines: {idx, speaker, text_display, text_spoken, units}.

    Format, one spoken line per row:
        NARRATOR: In {1919|nineteen nineteen}, Boston was cold.
        JELL: [smug] It is perfectly safe.
    `#` lines, markdown headings and blank lines are ignored.
    Each unit = one caption word: {display, spoken_tokens[], sentence, eos}.
    """
    lines = []
    sent = 0
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith(("#", ">", "<!--", "---")):
            continue
        m = LINE_RE.match(raw)
        if not m:
            continue
        speaker, text = m.group(1).strip(), DIRECTION_RE.sub("", m.group(2)).strip()
        text = text.replace("**", "")
        if not text:
            continue
        display = SAY_RE.sub(lambda mm: mm.group(1), text)
        spoken = SAY_RE.sub(lambda mm: mm.group(2), text)
        units = []
        for si, sentence in enumerate(s for s in SENT_SPLIT.split(text) if s.strip()):
            # protect {a|b} groups while splitting on whitespace
            groups = []
            prot = SAY_RE.sub(lambda mm: (groups.append(mm.groups()) or f"\x00{len(groups)-1}\x00"), sentence)
            toks = prot.split()
            for ti, tok in enumerate(toks):
                g = re.search(r"\x00(\d+)\x00", tok)
                if g:
                    d, s = groups[int(g.group(1))]
                    pre, post = tok[: g.start()], tok[g.end():]
                    disp = pre + d + post
                    spk = [norm(x) for x in s.replace("-", " ").split() if norm(x)]
                else:
                    disp = tok
                    spk = [norm(x) for x in tok.replace("-", " ").replace("\u2014", " ").split() if norm(x)]
                if not spk and units:          # pure punctuation like "—": glue to previous word
                    units[-1]["display"] += " " + disp
                    continue
                units.append({"display": disp, "spoken": spk, "sentence": sent,
                              "eos": ti == len(toks) - 1})
            sent += 1
        lines.append({"idx": len(lines), "speaker": speaker, "text_display": display,
                      "text_spoken": spoken, "units": units})
    return lines


def ffprobe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    return float(out.stdout.strip())


def load_wav(path, sr=SR):
    """Decode any audio file to float32 mono at `sr` using ffmpeg."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def save_wav(path, x, sr=SR):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def read_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write_json(p, obj):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def db(x):
    return 10 ** (x / 20.0)
