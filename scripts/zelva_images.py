#!/usr/bin/env python3
"""Draw every picture of a Zelva-style project with SureThing's image tool (surething image generate) (no Kie, no outside account).

  uv run python <skill>/scripts/zelva_images.py <project> [--only name1 name2] [--redo name] [--model M]

Reads <project>/shots.yaml:
  characters: {hero: "full visual description ..."}      # one entry per recurring person
  images:                                                # every picture the story needs
    sheet_hero: {kind: sheet, char: hero}                # the MASTER: 4-view model sheet, drawn first
    p01_street: {kind: plate, blocks: "ENV ZELVA", prompt: "..."}            # empty background, 9:16
    p08_hall:   {kind: wide_plate, blocks: "ENV ZELVA", prompt: "..."}       # 3:2, for sideways sweeps
    k04_top:    {kind: key, blocks: "CHAR ENV ZELVA", prompt: "<hero> ..."}  # full frame WITH the character drawn in
    c02_hero_point: {kind: cutout, prompt: "<hero> pointing ..."}           # transparent figure for multiplane shots
    fg_leaves:  {kind: fg, prompt: "huge tropical leaves"}                   # transparent near-lens object (blurred at render)
Every <name> tag in a prompt pulls in sheet_<name> as a reference image, so faces/clothes stay on-model.
Output: <project>/images/<name>.png. Existing files are skipped (delete one, or --redo it, to redraw).
"""
import argparse
import asyncio
import json
import re
import shutil
import sys
from pathlib import Path

import yaml

SKILL = Path(__file__).resolve().parent.parent
LOOK = json.loads((SKILL / "assets" / "look.json").read_text())

FRAME = ("A single vertical frame from a 2D animated film (one picture, not a sheet, no panels, no borders). "
         "Keep the main subject inside the central 80% of the width; the edges get cropped. ")
KINDS = {
    "sheet": ("3:2", "opaque"),
    "plate": ("2:3", "opaque"),
    "wide_plate": ("3:2", "opaque"),
    "key": ("2:3", "opaque"),
    "cutout": ("2:3", "transparent"),
    "fg": ("2:3", "transparent"),
}


def tags_in(txt, chars):
    return [c for c in sorted(chars, key=len, reverse=True) if f"<{c}>" in txt]


def build_prompt(name, spec, chars):
    kind = spec.get("kind", "key")
    if kind == "sheet":
        c = spec["char"]
        return ("Make a character model sheet of this one person: four full-body views side by side, left to right front, "
                "three-quarter, side profile and back, standing in a neutral pose, evenly spaced, on a plain flat white "
                "background. No text, no labels, no captions, no other people, no scenery. " + LOOK["CHAR"] +
                " The person: " + chars[c]), []
    txt = spec["prompt"]
    used = tags_in(txt, chars)
    for i, c in enumerate(used, 1):
        txt = txt.replace(f"<{c}>", f"the person from reference image {i} ({chars[c].split(':')[0].split(',')[0]})")
    refs = [f"images/sheet_{c}.png" for c in used] + list(spec.get("refs", []))
    same = (" Every person must match their reference model sheet exactly: same face, hair, clothes and colours; "
            "draw them in the pose described, never as a sheet. ") if used else ""
    blocks = " ".join(LOOK[b] for b in spec.get("blocks", "CHAR ENV ZELVA").split())
    if kind in ("plate", "wide_plate"):
        return (FRAME if kind == "plate" else "A wide background painting from a 2D animated film. ") + blocks + \
            " An empty set: absolutely no people or animals in it. The shot: " + txt, refs
    if kind == "key":
        return FRAME + blocks + same + "The shot: " + txt, refs
    if kind == "cutout":
        return ("One cut-out figure for a 2D animated film, isolated on a fully transparent background: no floor, no scenery, "
                "no cast shadow, no frame. " + LOOK["CHAR"] + same + " The figure: " + txt), refs
    if kind == "fg":
        return ("One foreground object for a 2D animated film, isolated on a fully transparent background, filling most of the "
                "picture, no scenery, no shadow. Flat matte colour with black ink outlines, dark values. No text. The object: " + txt), refs
    raise SystemExit(f"{name}: unknown kind {kind}")


_FILE_IDS = {}


async def _sh(*cmd):
    pr = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await pr.communicate()
    if pr.returncode != 0:
        raise RuntimeError(f"{cmd[:3]} exit {pr.returncode}: {err.decode()[-400:]} {out.decode()[-400:]}")
    return out.decode()


def _json_tail(txt):
    i = txt.find("{")
    return json.loads(txt[i:])


async def _file_id(path):
    """Upload a reference picture once and reuse its SureThing file id."""
    if path not in _FILE_IDS:
        r = _json_tail(await _sh("surething", "file", "upload", path))
        d = r.get("data", r)
        fid = d.get("file_id") or d.get("fileId") or d.get("id")
        if not fid:
            raise RuntimeError(f"upload of {path} returned no file id: {r}")
        _FILE_IDS[path] = fid
    return _FILE_IDS[path]


async def draw(proj, name, spec, chars, model, sem):
    """SureThing port: draws with `surething image generate` (replaces the platform's coworker_text2im)."""
    out = proj / "images" / f"{name}.png"
    if out.exists():
        return name, "exists"
    prompt, refs = build_prompt(name, spec, chars)
    ar, bgmode = KINDS[spec.get("kind", "key")]
    paths = [str(proj / r) for r in refs]
    for p in paths:
        if not Path(p).exists():
            return name, f"missing reference {p} (draw the sheet first)"
    async with sem:
        for attempt in range(3):
            use_model = spec.get("model", model)
            try:
                cmd = ["surething", "image", "generate", "--model", use_model, "--aspect-ratio", ar,
                       "--output-format", "png", "--background", bgmode]
                if paths:
                    ids = [await _file_id(p) for p in paths]
                    cmd += ["--image-file-id", ids[0]]
                    if len(ids) > 1:
                        cmd += ["--reference-image-file-ids", ",".join(ids[1:])]
                cmd.append(prompt)
                r = _json_tail(await _sh(*cmd))
                d = r.get("data", r)
                imgs = d.get("images") or []
                if not imgs:
                    raise RuntimeError(f"no image returned: {str(r)[:400]}")
                url = imgs[0].get("temp_url") or imgs[0].get("url")
                await _sh("curl", "-sSfL", "-o", str(out), url)
                (proj / "prompts").mkdir(exist_ok=True)
                with open(proj / "prompts" / "image_log.md", "a") as f:
                    f.write(f"## {name}  ({spec.get('kind','key')}, {use_model}, refs: {', '.join(refs) or 'none'}, file {imgs[0].get('file_id')})\n{prompt}\n\n")
                return name, "ok"
            except Exception as e:
                print(f"  {name}: retry {attempt + 1}: {e}", flush=True)
    return name, "FAILED"


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--redo", nargs="*", default=[])
    ap.add_argument("--model", default="gpt-image-2.5-flare")
    ap.add_argument("--parallel", type=int, default=5)
    ap.add_argument("--print", action="store_true", help="print prompts, draw nothing")
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    cfg = yaml.safe_load((proj / "shots.yaml").read_text())
    chars, imgs = cfg.get("characters", {}), cfg.get("images", {})
    for c in chars:   # every character gets a master sheet even if not listed
        imgs.setdefault(f"sheet_{c}", {"kind": "sheet", "char": c})
    (proj / "images").mkdir(exist_ok=True)
    for n in a.redo:
        (proj / "images" / f"{n}.png").unlink(missing_ok=True)
    todo = {n: s for n, s in imgs.items() if not a.only or n in a.only}
    if a.print:
        for n, s in todo.items():
            print(f"## {n}\n{build_prompt(n, s, chars)}\n")
        return
    sem = asyncio.Semaphore(a.parallel)
    sheets = {n: s for n, s in todo.items() if s.get("kind") == "sheet"}
    rest = {n: s for n, s in todo.items() if s.get("kind") != "sheet"}
    for batch in (sheets, rest):   # masters first: every other picture uses them as references
        res = await asyncio.gather(*(draw(proj, n, s, chars, a.model, sem) for n, s in batch.items()))
        for n, msg in res:
            print(f"  {n}: {msg}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
