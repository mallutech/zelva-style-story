"""Load shots.yaml and resolve every shot's start/end in seconds."""
from pathlib import Path

import yaml

from common import ffprobe_duration, read_json


def load_project(proj):
    proj = Path(proj)
    cfg = yaml.safe_load((proj / "shots.yaml").read_text(encoding="utf-8"))
    words = read_json(proj / cfg.get("words", "words.json")) if (proj / cfg.get("words", "words.json")).exists() else {"words": [], "duration": 0}
    voice = proj / cfg.get("voice", "audio/voice.wav")
    dur = ffprobe_duration(voice) if voice.exists() else words.get("duration", 0)
    cfg["_duration"] = max(dur, words.get("duration", 0))
    resolve_shots(cfg, words["words"])
    return cfg, words["words"]


def resolve_shots(cfg, words):
    """Shot timing can be given as:
       start: 3.2            absolute seconds
       word: 17              starts when word #17 (0-based, see words.json) starts
       (nothing)             starts where the previous shot ends
    `end` defaults to the next shot's start; the last shot runs to the end of the audio."""
    shots = cfg["shots"]
    for i, s in enumerate(shots):
        if "start" in s:
            s["_start"] = float(s["start"])
        elif "word" in s and words:
            lead = float(cfg.get("cut_lead", 0.08))   # cut a hair before the word lands
            s["_start"] = 0.0 if i == 0 else max(0.0, float(words[min(int(s["word"]), len(words) - 1)]["start"]) - lead)
        else:
            s["_start"] = None
    if shots[0]["_start"] is None:
        shots[0]["_start"] = 0.0
    for i, s in enumerate(shots):
        if s["_start"] is None:
            s["_start"] = shots[i - 1]["_end"] if "_end" in shots[i - 1] else shots[i - 1]["_start"] + float(shots[i - 1].get("dur", 1.5))
        if "end" in s:
            s["_end"] = float(s["end"])
        elif "dur" in s:
            s["_end"] = s["_start"] + float(s["dur"])
    for i, s in enumerate(shots):
        if "_end" not in s:
            nxt = next((x["_start"] for x in shots[i + 1:] if x["_start"] is not None), None)
            s["_end"] = nxt if nxt is not None else cfg["_duration"]
    shots[-1]["_end"] = max(shots[-1]["_end"], cfg["_duration"])
    cfg["_total"] = shots[-1]["_end"]
    return shots
