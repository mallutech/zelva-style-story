#!/usr/bin/env python3
"""Step 4/5 helper - draft the shot list, lint it against the editing rules, and print
copy-paste image prompts in batches of 6 for Google Flow / Gemini.

  python scripts/storyboard.py draft   projects/my_story [--villain BULLY] [--target 1.5]
      -> shots.draft.yaml + storyboard.draft.md (timing from words.json, 1 sentence = 1 shot,
         long sentences split so a new visual lands about every 1.5 s, camera moves planned
         for continuity). You/your agent then assigns images and saves it as shots.yaml.

  python scripts/storyboard.py lint    projects/my_story
      -> checks shots.yaml against rules/storyboard_rules.md (shot length, villain cadence,
         close-ups only for victims, camera continuity, missing files, captions).

  python scripts/storyboard.py prompts projects/my_story
      -> prompts/flow_batches.md: every image in `assets:` as a full prompt with the locked
         style, 6 per batch, missing files first.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KIT, read_json  # noqa: E402

STYLE_LOCK = ("hand-inked retro 1950s cel cartoon, thick confident black ink outlines, flat cel shading with one "
              "shadow tone, caricatured exaggerated faces, limited muted palette (mustard, teal, brick red, olive, cream), "
              "subtle paper grain, vintage animation still, no text, no letters, no watermark")
KIND_TEMPLATES = {
    "character": ("{desc}. Single character only, full figure with feet visible, centered, isolated on a perfectly flat "
                  "solid pure green (#00FF00) chroma-key background, no floor, no cast shadow, no green in the character. "
                  "Vertical 9:16. Style: {style}."),
    "closeup": ("Close-up head and shoulders of {desc}. Strong emotion, eyes readable. Isolated on a perfectly flat solid "
                "pure green (#00FF00) chroma-key background, no shadow, no green in the character. Vertical 9:16. Style: {style}."),
    "group": ("{desc}. A small crowd of 3-6 characters side by side, full figures, isolated on a perfectly flat solid pure "
              "green (#00FF00) chroma-key background, no floor, no shadow. Wide 16:9. Style: {style}."),
    "plate": ("{desc}. Clean empty background plate, absolutely no people or characters, strong depth with foreground "
              "framing elements, eye-level camera, vertical 9:16. Style: {style}."),
    "wide_plate": ("{desc}. Clean empty background plate, no people, very wide panoramic establishing view for a slow "
                   "sideways camera sweep, 16:9. Style: {style}."),
    "prop": ("{desc}. Single object only, centered, isolated on a perfectly flat solid pure green (#00FF00) chroma-key "
             "background, no shadow. Style: {style}."),
}

LATERAL = {"pan_left": -1, "sweep_left": -1, "pan_right": 1, "sweep_right": 1}


def sentences(words):
    out, cur = [], []
    for w in words:
        cur.append(w)
        if w["eos"]:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def split_long(sent, target, maxlen):
    dur = sent[-1]["end"] - sent[0]["start"]
    if dur <= maxlen or len(sent) < 4:
        return [sent]
    n = max(2, round(dur / target))
    # prefer splits at commas, else at even time
    pieces, rest = [], sent
    for k in range(n - 1, 0, -1):
        d = rest[-1]["end"] - rest[0]["start"]
        goal = rest[0]["start"] + d / (k + 1)
        cands = range(2, len(rest) - 1)
        if not cands:
            break
        best = min(cands, key=lambda i: abs(rest[i]["start"] - goal) - (0.3 if rest[i - 1]["text"].endswith(",") else 0))
        pieces.append(rest[:best])
        rest = rest[best:]
    pieces.append(rest)
    return pieces


def plan_camera(i, n, prev_dir, speaker):
    if i == 0:
        return {"move": "push_in", "amount": 0.14}, prev_dir
    if i == n - 1:
        return {"move": "push_in", "amount": 0.08, "ease": "out"}, prev_dir
    cycle = ["pan", "push_in", "pan", "sweep", "pull_out", "pan", "push_in"]
    kind = cycle[i % len(cycle)]
    if speaker != "NARRATOR":
        kind = "push_in"
    if kind in ("pan", "sweep"):
        d = prev_dir or 1
        if i % 9 == 0:
            d = -d   # change direction rarely, and only after a push/pull separator
        name = ("pan_" if kind == "pan" else "sweep_") + ("right" if d > 0 else "left")
        return {"move": name}, d
    return {"move": kind}, prev_dir


def cmd_draft(a):
    proj = Path(a.project)
    words = read_json(proj / "words.json")["words"]
    shots, groups = [], []
    for s in sentences(words):
        groups += split_long(s, a.target, a.max)
    prev_dir = None
    for i, g in enumerate(groups):
        cam, prev_dir = plan_camera(i, len(groups), prev_dir, g[0]["speaker"])
        text = " ".join(w["text"] for w in g)
        sp = g[0]["speaker"]
        shot = {"id": f"s{i+1:02d}", "word": words.index(g[0]), "text": text, "camera": cam,
                "bg": "images/TODO_plate.png",
                "layers": [{"image": f"keyed/TODO_{sp.lower()}.png" if sp != "NARRATOR" else "keyed/TODO_character.png",
                            "x": 0.5, "y": 1.0, "h": 0.62, "depth": 0.6, "idle": ["breathe", "sway"],
                            **({"speaker": sp} if sp != "NARRATOR" else {})}],
                "sfx": []}
        if i == len(groups) - 1:
            shot["note"] = "VERDICT - hold, slow push, no SFX after the line, let the silence land"
        shots.append(shot)
    cfg = {"fps": 30, "size": [1080, 1920], "voice": "audio/voice.wav", "audio": "audio/mix.wav", "words": "words.json",
           "room_tone": {"kind": "interior", "level_db": -40},
           "captions": {"font": "assets/fonts/Anton-Regular.ttf", "size": 118, "color": "#FFD400", "y": 0.70, "max_words": 3},
           "style": {"grain": 0.05, "vignette": 0.42, "warmth": 0.06, "on_twos": True},
           "assets": {}, "shots": shots}
    (proj / "shots.draft.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False, width=140, allow_unicode=True))
    md = ["# Storyboard draft", "", f"{len(shots)} shots for {words[-1]['end']:.1f}s of speech "
          f"(avg {words[-1]['end']/max(1,len(shots)):.2f}s per shot)", "",
          "| # | time | speaker | line | camera | visual (fill in) |", "|---|---|---|---|---|---|"]
    for s in shots:
        md.append(f"| {s['id']} | {words[s['word']]['start']:.2f}s | {words[s['word']]['speaker']} | {s['text']} | "
                  f"{s['camera']['move']} | |")
    (proj / "storyboard.draft.md").write_text("\n".join(md) + "\n")
    print(f"wrote shots.draft.yaml + storyboard.draft.md: {len(shots)} shots")


def cmd_lint(a):
    proj = Path(a.project)
    sys.path.insert(0, str(KIT / "scripts"))
    from timeline import load_project
    cfg, words = load_project(proj)
    shots = cfg["shots"]
    assets = cfg.get("assets") or {}
    role = {k: (v or {}).get("role") for k, v in assets.items()}
    issues, warn = [], []

    def stem(p):
        return Path(p).stem if p else None
    for s in shots:
        d = s["_end"] - s["_start"]
        if s is shots[-1] and words:   # the verdict shot may hold through the closing silence
            d = words[-1]["end"] - s["_start"]
        if d > a.max_shot:
            warn.append(f"{s['id']}: {d:.1f}s long - rule 2 wants a new visual about every 1.5s (max ~{a.max_shot}s)")
        for f in [s.get("bg")] + [L.get("image") for L in s.get("layers") or []]:
            if f and not (proj / f).exists():
                issues.append(f"{s['id']}: missing file {f}")
        for L in s.get("layers") or []:
            r = role.get(stem(L.get("image")))
            if float(L.get("h", 0.6)) >= 0.85 and r not in ("victim", None) and r != "victim":
                warn.append(f"{s['id']}: close-up of a '{r}' - close-ups are for victims only (rule 6)")
    n = len(shots)
    avg = cfg["_total"] / max(1, n)
    if avg > 2.0:
        warn.append(f"average shot {avg:.2f}s - aim for ~1.5s (~{int(cfg['_total']/1.5)} shots)")
    # villain cadence
    vill = [k for k, r in role.items() if r == "villain"]
    if vill:
        times = [s["_start"] for s in shots if any(stem(L.get("image")) in vill for L in s.get("layers") or [])]
        times = [0.0] + times + [cfg["_total"]]
        gaps = [b - a_ for a_, b in zip(times, times[1:])]
        if max(gaps) > 10.5:
            warn.append(f"villain off screen for {max(gaps):.1f}s - rule 5 wants them back every 5-10s")
    # camera continuity
    prev = None
    for s in shots:
        mv = (s.get("camera") or {}).get("move", "drift")
        if mv == "static":
            warn.append(f"{s['id']}: static camera - rule 9: the camera never stops")
        d = LATERAL.get(mv)
        if prev and d and prev == -d:
            warn.append(f"{s['id']}: {mv} reverses the previous shot's pan - rule 10 (continuity); put a push/pull between")
        prev = d or prev if d else (None if mv in ("push_in", "pull_out") else prev)
    if not cfg.get("captions"):
        warn.append("no captions block")
    last = shots[-1]
    if last["_end"] - (words[-1]["end"] if words else 0) < 0.8:
        warn.append("verdict needs ~1-2s of silence after the last word (rule 24)")
    print(f"{n} shots, {cfg['_total']:.1f}s, avg {avg:.2f}s/shot")
    for i in issues:
        print("  ERROR ", i)
    for w in warn:
        print("  warn  ", w)
    if not issues and not warn:
        print("  all rules pass")
    return 1 if issues else 0


def cmd_prompts(a):
    proj = Path(a.project)
    cfg = yaml.safe_load((proj / "shots.yaml").read_text())
    style = (cfg.get("style") or {}).get("prompt_style", STYLE_LOCK)
    assets = cfg.get("assets") or {}
    rows = []
    for name, spec in assets.items():
        spec = spec or {}
        kind = spec.get("kind", "character")
        prompt = KIND_TEMPLATES[kind].format(desc=spec.get("prompt", name), style=style)
        exists = any((proj / "images" / f"{name}{e}").exists() for e in (".png", ".jpg", ".jpeg", ".webp"))
        rows.append((exists, name, kind, prompt))
    rows.sort(key=lambda r: r[0])
    out = ["# Image prompts - paste one batch at a time into Google Flow (labs.google/flow) or Gemini", "",
           "Save each result into `images/` with the exact file name shown. Characters and props must be on flat green; "
           "plates must have nobody in them. Re-roll anything with green on the character, cast shadows, or text.", ""]
    for b in range(0, len(rows), 6):
        out.append(f"## Batch {b//6+1}")
        out.append("")
        out.append("```text")
        out.append(f"Generate {len(rows[b:b+6])} separate images, one per numbered prompt, all in the same locked style: {style}.")
        for k, (ex, name, kind, p) in enumerate(rows[b:b + 6], 1):
            out.append(f"{k}. [{name}] {p}")
        out.append("```")
        out.append("")
        for ex, name, kind, p in rows[b:b + 6]:
            out.append(f"- [{'x' if ex else ' '}] `images/{name}.png` ({kind})")
        out.append("")
    (proj / "prompts").mkdir(exist_ok=True)
    (proj / "prompts" / "flow_batches.md").write_text("\n".join(out))
    print(f"wrote prompts/flow_batches.md: {len(rows)} images in {(len(rows)+5)//6} batches, "
          f"{sum(1 for r in rows if not r[0])} still missing")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draft")
    d.add_argument("project")
    d.add_argument("--target", type=float, default=1.5)
    d.add_argument("--max", type=float, default=2.4)
    li = sub.add_parser("lint")
    li.add_argument("project")
    li.add_argument("--max-shot", type=float, default=3.0)
    p = sub.add_parser("prompts")
    p.add_argument("project")
    a = ap.parse_args()
    return {"draft": cmd_draft, "lint": cmd_lint, "prompts": cmd_prompts}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main() or 0)
