#!/usr/bin/env python3
"""Zelva-style story reel, one front door. Free by default: the platform draws, the kit animates, the user's mp3 is the voice.

  Z="uv run -q --with numpy --with scipy --with pyyaml --with pillow --with opencv-python-headless --with faster-whisper python <agent_dir>/skills/zelva_style_story/scripts/zelva.py"
  $Z new    <slug>                      # project folder in the retro kit: projects/<slug>/
  $Z intake <project> narration.mp3     # voice.wav + 2 s silence tail, transcript if no script, words.json
  $Z images <project>                   # every picture in shots.yaml `images:` (masters first)   [the platform image tool]
  $Z lint   <project>                   # Zelva grammar + kit rules: shot lengths, moving camera, pins, angles, whips, depth
  $Z mix    <project>                   # voice + SFX + ambience beds + room tone, -14 LUFS, true end silence
  $Z stills <project> 0.5 3.2 ...       # PNG frames to check framing before the full render
  $Z render <project> [--preview]       # final.mp4 1080x1920 30 fps
  $Z sheet  <project>                   # frame sheet (2 fps) + contact sheets (5 fps) in build/
  $Z check  <project>                   # ffprobe, loudness, end silence, caption timing summary
  $Z clip   <project> <shot> --yes      # OPTIONAL paid step: the platform video tool clip for one shot (see SKILL.md)
"""
import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
KIT = Path(os.environ.get("ZELVA_KIT") or (Path(__file__).resolve().parent.parent / "engine" / "retro-shorts-kit"))
PY = sys.executable


def run(*a):
    r = subprocess.run([str(x) for x in a])
    if r.returncode:
        sys.exit(r.returncode)


def proj_of(p):
    p = Path(p)
    if not p.exists() and (KIT / "projects" / str(p)).exists():
        p = KIT / "projects" / str(p)
    return p.resolve()


def load(proj):
    sys.path.insert(0, str(KIT / "scripts"))
    from timeline import load_project
    return load_project(proj)


def cmd_new(slug):
    p = KIT / "projects" / slug
    for d in ("audio", "images", "build", "sfx", "clips"):
        (p / d).mkdir(parents=True, exist_ok=True)
    tpl = SKILL / "assets" / "shots.template.yaml"
    if not (p / "shots.yaml").exists():
        (p / "shots.yaml").write_text(tpl.read_text())
    print(p)


def cmd_lint(proj):
    cfg, words = load(proj)
    shots = cfg["shots"]
    errs, warns = [], []
    for k in list(cfg.get("images", {})) + [f"sheet_{c}" for c in cfg.get("characters", {})]:
        if not (proj / "images" / f"{k}.png").exists():
            errs.append(f"image not drawn yet: images/{k}.png")
    last_word = words[-1]["end"] if words else 0
    whips = 0
    for i, s in enumerate(shots):
        sid = s.get("id", f"#{i}")
        d = s["_end"] - s["_start"]
        last = i == len(shots) - 1
        if d < 1.0:
            warns.append(f"{sid}: {d:.2f}s is a flash; Zelva shots run 1.5-2.5 s")
        elif d > 3.0 and not (last and s["_start"] < last_word and d - (s["_end"] - last_word) <= 3.0):
            warns.append(f"{sid}: {d:.2f}s - split it, a new angle every 1.5-2.5 s")
        for key in ("bg", "clip"):
            if s.get(key) and not (proj / s[key]).exists():
                errs.append(f"{sid}: missing {s[key]}")
        for L in s.get("layers") or []:
            for img in [L.get("image")] + [p[1].get("image") for p in L.get("poses") or [] if isinstance(p[1], dict)]:
                if img and not (proj / img).exists():
                    errs.append(f"{sid}: missing {img}")
        cam = s.get("camera") or {}
        path = cam.get("path")
        if path:
            vals = {json.dumps(k[1], sort_keys=True) for k in path}
            if len(path) < 2 or len(vals) < 2:
                errs.append(f"{sid}: camera path does not move - the camera ALWAYS moves")
            ts = [float(k[0]) for k in path]
            gaps = [b - a for a, b in zip(ts, ts[1:])]
            if gaps and max(gaps) > 1.5:
                warns.append(f"{sid}: camera pins {max(gaps):.1f}s apart; pin about every 0.7 s")
            if ts[0] > 0.05 or ts[-1] < d - 0.35:
                warns.append(f"{sid}: camera pins cover {ts[0]:.1f}-{ts[-1]:.1f}s of a {d:.1f}s shot (the spline extrapolates)")
        elif cam.get("move", "drift") == "static" and not s.get("clip"):
            errs.append(f"{sid}: static camera")
        if i and s.get("angle") and s.get("angle") == shots[i - 1].get("angle"):
            warns.append(f"{sid}: same angle '{s['angle']}' as the shot before - Zelva changes the angle at every cut")
        if s.get("transition_in") == "whip":
            whips += 1
    depth = sum(1 for s in shots if s.get("bg_blur") or any(L.get("blur") for L in s.get("layers") or []))
    if shots and depth / len(shots) < 0.3:
        warns.append(f"only {depth}/{len(shots)} shots have depth of field or a blurred foreground (aim for a third or more)")
    if cfg["_total"] > 8 and whips == 0:
        warns.append("no whip pans - use them between scenes")
    if words and shots[-1]["_end"] < last_word:
        errs.append("the last shot ends before the last word")
    if not cfg.get("end_silence"):
        warns.append("end_silence is off: the reel should end on true silence after the last word")
    for e in errs:
        print("ERROR ", e)
    for w in warns:
        print("warn  ", w)
    print(f"{len(shots)} shots, {cfg['_total']:.1f}s, avg {cfg['_total'] / max(1, len(shots)):.2f}s/shot, {whips} whips, "
          f"{depth} with depth blur: {'FAIL' if errs else 'OK'}")
    if errs:
        sys.exit(1)


def cmd_sheet(proj, video=None):
    v = Path(video) if video else proj / "final.mp4"
    out = proj / "build"
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)],
                               capture_output=True, text=True).stdout)
    n2 = int(dur * 2) + 1
    cols = 8
    run("ffmpeg", "-v", "error", "-y", "-i", v, "-vf",
        f"fps=2,scale=216:384,drawtext=text='%{{pts\\:hms}}':x=6:y=6:fontsize=16:fontcolor=white:box=1:boxcolor=black@0.6,"
        f"tile={cols}x{(n2 + cols - 1) // cols}", "-frames:v", "1", "-q:v", "3", out / "frame_sheet.jpg")
    print(out / "frame_sheet.jpg")


def cmd_check(proj, video=None):
    v = Path(video) if video else proj / "final.mp4"
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(v)],
                                   capture_output=True, text=True).stdout)
    for s in pr["streams"]:
        if s["codec_type"] == "video":
            print(f"video {s['codec_name']} {s['width']}x{s['height']} {s['r_frame_rate']} {s.get('pix_fmt')}")
        else:
            print(f"audio {s['codec_name']} {s['sample_rate']} Hz {s['channels']} ch")
    print(f"duration {float(pr['format']['duration']):.2f}s")
    r = subprocess.run(["ffmpeg", "-i", str(v), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", r)
    P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)
    print(f"loudness {I[-1] if I else '?'} LUFS, true peak {P[-1] if P else '?'} dBTP")
    r = subprocess.run(["ffmpeg", "-i", str(v), "-af", "silencedetect=n=-70dB:d=0.5", "-f", "null", "-"], capture_output=True, text=True).stderr
    ss = re.findall(r"silence_start: ([\d.]+)", r)
    print(f"true silence (-70 dB) from {ss[-1]}s to the end" if ss else "no end silence found")
    try:
        _, words = load(proj)
        print(f"last word ends {words[-1]['end']:.2f}s ({len(words)} caption words)")
    except Exception:
        pass


async def cmd_clip(proj, sid, args):
    """Optional: a real camera move from the platform's video tool for one shot. Costs credits; needs --yes."""
    import yaml
    sys.path.insert(0, "/work")
    from sdk.tools.utils_tools import text_to_video
    cfg = yaml.safe_load((proj / "shots.yaml").read_text())
    look = json.loads((SKILL / "assets" / "look.json").read_text())
    shot = next(s for s in cfg["shots"] if s.get("id") == sid)
    model = args.get("--model", "h3-max-turbo-reference-768p")
    secs = int(args.get("--seconds", 4))
    imgs = [shot["bg"]] if shot.get("bg") else []
    for L in shot.get("layers") or []:
        if not L.get("blur"):
            imgs.append(L["image"])
    tags = set(re.findall(r"<(\w+)>", shot.get("video_prompt", "")))
    imgs += [f"images/sheet_{c}.png" for c in tags]
    imgs = [str(proj / i) for i in imgs][:9]
    prompt = (look["VIDEO"] + " The first image is the opening frame; keep its layout, colours and line style exactly. "
              + re.sub(r"<(\w+)>", lambda m: m.group(1), shot.get("video_prompt", "")) +
              " No text, no captions. Animate the characters with weight and snap; the camera never stops moving.")
    rate = {"h3-max-turbo-reference-480p": 40, "h3-max-turbo-reference-768p": 64, "h3-max-turbo-reference-1080p": 128}.get(model)
    print(f"{sid}: {model}, {secs}s, {len(imgs)} images, about {rate * secs if rate else '?'} credits plus reference tokens")
    if "--yes" not in args:
        sys.exit("dry run: add --yes to spend the credits")
    r = await text_to_video(prompt=prompt, model=model, image_paths=imgs, aspect_ratio="9:16", duration_seconds=secs,
                            prompt_expansion_mode="disabled")
    if r.error:
        sys.exit(r.error)
    (proj / "clips").mkdir(exist_ok=True)
    out = proj / "clips" / f"{sid}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", r.local_path, "-an", "-c:v", "copy", str(out)], check=True)
    print(f"{out}  (~${r.usd_cost_estimate or 0:.2f}). Add `clip: clips/{sid}.mp4` to shot {sid} (and clip_map to retime).")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, arg = sys.argv[1], sys.argv[2]
    rest = sys.argv[3:]
    if cmd == "new":
        return cmd_new(arg)
    proj = proj_of(arg)
    if cmd == "intake":
        run(PY, HERE / "zelva_intake.py", proj, *rest)
    elif cmd == "images":
        run(PY, HERE / "zelva_images.py", proj, *rest)
    elif cmd == "lint":
        cmd_lint(proj)
    elif cmd == "mix":
        run(PY, KIT / "scripts" / "mix_audio.py", proj, "--stems", *rest)
    elif cmd == "stills":
        run(PY, HERE / "zelva_render.py", proj, "--stills", *rest)
    elif cmd == "render":
        run(PY, HERE / "zelva_render.py", proj, *rest)
    elif cmd == "sheet":
        cmd_sheet(proj, *rest)
    elif cmd == "check":
        cmd_check(proj, *rest)
    elif cmd == "clip":
        opts = {}
        it = iter(rest[1:])
        for x in it:
            opts[x] = True if x == "--yes" else next(it, None)
        asyncio.run(cmd_clip(proj, rest[0], opts))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
