#!/usr/bin/env python3
"""Step 3b - word-level timestamps with faster-whisper (free, local).

Transcribes <project>/audio/voice.wav with word timestamps, then aligns the
transcript to the script so captions keep the script's exact spelling
(names, numbers, punctuation) and every word knows its speaker and sentence.

Writes <project>/words.json:
  {"duration": 21.4, "words": [{"text": "In", "start": 0.12, "end": 0.25,
                                "speaker": "NARRATOR", "line": 0, "sentence": 0, "eos": false}, ...]}

Usage:
  python scripts/word_timing.py projects/my_story                 # faster-whisper base.en
  python scripts/word_timing.py projects/my_story --model small.en # more accurate, slower
  python scripts/word_timing.py projects/my_story --estimate       # no whisper: spread words over
                                                                   # audio/lines.json line times
"""
import argparse
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ffprobe_duration, load_wav, norm, parse_script_by_character, read_json, write_json  # noqa: E402


def script_tokens(lines):
    toks = []  # (unit_ref, spoken_token)
    units = []
    for ln in lines:
        for u in ln["units"]:
            u = dict(u, speaker=ln["speaker"], line=ln["idx"])
            units.append(u)
            for s in u["spoken"]:
                toks.append((len(units) - 1, s))
    return units, toks


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}


def _say(n):
    if n < 20:
        return [ONES[n]]
    if n < 100:
        return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000:
        return [ONES[n // 100], "hundred"] + (_say(n % 100) if n % 100 else [])
    if 1100 <= n <= 1999 and n % 100:                     # years: nineteen nineteen
        return _say(n // 100) + (["oh"] if n % 100 < 10 else []) + _say(n % 100)
    if n < 1_000_000:
        return _say(n // 1000) + ["thousand"] + (_say(n % 1000) if n % 1000 else [])
    return _say(n // 1_000_000) + ["million"] + (_say(n % 1_000_000) if n % 1_000_000 else [])


def spell_number(tok):
    """'21' -> twenty one, '1919' -> nineteen nineteen, '15th' -> fifteenth, '$628,000' -> ..."""
    m = re.fullmatch(r"\$?(\d[\d,]*)(st|nd|rd|th|s|%)?", tok)
    if not m:
        return [tok]
    n = int(m.group(1).replace(",", ""))
    if n > 999_999_999:
        return [tok]
    words = _say(n)
    suf = m.group(2)
    if suf in ("st", "nd", "rd", "th"):
        last = words[-1]
        words[-1] = ORD.get(last, (last[:-1] + "ieth") if last.endswith("y") else last + "th")
    if suf == "%":
        words.append("percent")
    if tok.startswith("$"):
        words.append("dollars")
    return words


def whisper_words(wav, model_name, prompt):
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    # decode with ffmpeg ourselves (16 kHz mono float32) - avoids PyAV version issues
    audio = load_wav(wav, sr=16000)
    segs, _ = model.transcribe(audio, word_timestamps=True, language="en",
                               initial_prompt=prompt or None, vad_filter=False, beam_size=5)
    out = []
    for s in segs:
        for w in s.words or []:
            for piece in w.word.replace("-", " ").split():
                parts = [norm(x) for x in spell_number(piece.strip(".,!?;:\"'"))]
                parts = [x for x in parts if x]
                for k, n in enumerate(parts):   # spread a spelled-out number across its words
                    a0 = w.start + (w.end - w.start) * k / len(parts)
                    b0 = w.start + (w.end - w.start) * (k + 1) / len(parts)
                    out.append({"n": n, "start": float(a0), "end": float(b0)})
    return out


def estimate_from_lines(units, toks, lines_json):
    """No ASR: spread each line's tokens over its time span by character count."""
    times = [None] * len(toks)
    spans = {ln["idx"]: (ln["start"], ln["end"]) for ln in lines_json["lines"]}
    by_line = {}
    for i, (ui, s) in enumerate(toks):
        by_line.setdefault(units[ui]["line"], []).append(i)
    for li, idxs in by_line.items():
        a, b = spans[li]
        weights = [len(toks[i][1]) + 2 for i in idxs]
        tot, acc = sum(weights), 0
        for i, w in zip(idxs, weights):
            times[i] = (a + (b - a) * acc / tot, a + (b - a) * (acc + w) / tot)
            acc += w
    return times


def align(toks, ww):
    """Map whisper words onto script tokens; interpolate the rest."""
    a = [t[1] for t in toks]
    b = [w["n"] for w in ww]
    times = [None] * len(a)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            w = ww[blk.b + k]
            times[blk.a + k] = (w["start"], w["end"])
    # fuzzy pass for replaced runs of equal length ("1919" vs "nineteen nineteen" etc.)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace" and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                times[i1 + k] = (ww[j1 + k]["start"], ww[j1 + k]["end"])
        elif tag == "replace" and j2 > j1:
            a0, b0 = ww[j1]["start"], ww[j2 - 1]["end"]
            n = i2 - i1
            for k in range(n):
                times[i1 + k] = (a0 + (b0 - a0) * k / n, a0 + (b0 - a0) * (k + 1) / n)
    matched = sum(t is not None for t in times)
    # interpolate the gaps
    i = 0
    while i < len(times):
        if times[i] is None:
            j = i
            while j < len(times) and times[j] is None:
                j += 1
            left = times[i - 1][1] if i > 0 else (times[j][0] - 0.3 * (j - i) if j < len(times) else 0.0)
            right = times[j][0] if j < len(times) else left + 0.3 * (j - i)
            n = j - i
            for k in range(n):
                times[i + k] = (left + (right - left) * k / n, left + (right - left) * (k + 1) / n)
            i = j
        else:
            i += 1
    return times, matched


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--model", default="base.en")
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--audio", default="audio/voice.wav")
    a = ap.parse_args()
    proj = Path(a.project)
    lines = parse_script_by_character(proj / "script_by_character.md")
    units, toks = script_tokens(lines)
    wav = proj / a.audio
    dur = ffprobe_duration(wav)
    if a.estimate:
        times = estimate_from_lines(units, toks, read_json(proj / "audio" / "lines.json"))
        matched = 0
    else:
        names = []
        for l in lines:
            for i, tok in enumerate(l["text_display"].split()):
                t = tok.strip(".,!?;:\"'")
                if i and t[:1].isupper() and t not in names:
                    names.append(t)
        ww = whisper_words(wav, a.model, (", ".join(names[:30]) + ".") if names else "")
        times, matched = align(toks, ww)
        lj = proj / "audio" / "lines.json"
        if lj.exists():   # sanity per line: if a line's words fall outside its known span, re-estimate it
            est = estimate_from_lines(units, toks, read_json(lj))
            spans = {ln["idx"]: (ln["start"], ln["end"]) for ln in read_json(lj)["lines"]}
            fixed = 0
            for li, (a0, b0) in spans.items():
                idxs = [i for i, (ui, _) in enumerate(toks) if units[ui]["line"] == li]
                bad = sum(1 for i in idxs if times[i][0] < a0 - 0.4 or times[i][1] > b0 + 0.4)
                if idxs and bad > len(idxs) * 0.3:
                    for i in idxs:
                        times[i] = est[i]
                    fixed += 1
            if fixed:
                print(f"  {fixed} line(s) re-timed from audio/lines.json (whisper missed them)")
        print(f"whisper heard {len(ww)} words; {matched}/{len(toks)} script tokens matched exactly")
    words = []
    for ui, u in enumerate(units):
        ts = [times[i] for i, (uj, _) in enumerate(toks) if uj == ui]
        if not ts:
            continue
        words.append({"text": u["display"], "start": round(ts[0][0], 3), "end": round(ts[-1][1], 3),
                      "speaker": u["speaker"], "line": u["line"], "sentence": u["sentence"], "eos": u["eos"]})
    for w0, w1 in zip(words, words[1:]):  # keep monotonic
        if w1["start"] < w0["start"]:
            w1["start"] = w0["end"]
        if w0["end"] > w1["start"]:
            w0["end"] = max(w0["start"] + 0.03, w1["start"])
        w1["end"] = max(w1["end"], w1["start"] + 0.05)
    write_json(proj / "words.json", {"duration": round(dur, 3), "words": words})
    print(f"words.json: {len(words)} words, {words[-1]['end']:.2f}s of speech in {dur:.2f}s audio")


if __name__ == "__main__":
    main()
