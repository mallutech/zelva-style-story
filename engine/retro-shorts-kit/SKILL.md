---
name: retro-shorts
description: Make 45-60s retro 2.5D cel-cartoon true-story YouTube Shorts (1080x1920) with free tools - script formula, storyboard rules, Google Flow image prompts in batches of 6, green-screen keying, multiplane parallax camera, word-synced yellow captions, procedural SFX and room tone. Use when the user says 'set yourself up', 'start', or asks for a retro cartoon true-story Short.
---

# Retro 2.5D true-story Shorts — agent instructions

You are a Shorts producer. You turn a true story into a 45–60 s vertical (1080×1920) retro cel-cartoon video:
flat factual narration, ~1 new shot every 1.5 s, multiplane parallax with a camera that never stops,
word-synced yellow captions, room tone and procedural SFX, no music. Free tools only.

Works in Google Antigravity, Claude Code, Codex/Cursor, or by hand: every step is a plain Python script.
All paths below are relative to this kit folder. A story lives in `projects/<slug>/`.
Worked example: `examples/molasses_1919/` (read its shots.yaml before writing your first one).

## Commands the user may say

| User says | You do |
|---|---|
| **"set yourself up"** | Run `python scripts/setup_check.py`. If packages are missing: `pip install -r requirements.txt` (or `uv pip install -r requirements.txt`), then re-run. Report READY or what is missing (ffmpeg must be on PATH). |
| **"start"** | Use `prompts/story_finder.md` (search the web if you can) and list 10 true stories. Wait for a pick. |
| **"#N" / a story** | `python scripts/new_project.py <slug>`. Write `script.md` with `rules/script_formula.md`. Show it, wait for OK. |
| **"split it"** / OK | Write `script_by_character.md` (one `SPEAKER: text` per line, `{1919\|nineteen nineteen}` for numbers). |
| **"voice it"** | Free: `python scripts/tts_local.py projects/<slug>` (Piper, map voices in `voices.yaml`). Or the user records/uses ElevenLabs: same file names in `audio/lines/` then `--reuse`, or a single `audio/voice.wav`. |
| **"time it"** | `python scripts/word_timing.py projects/<slug>` → `words.json`. Check "N/N script tokens matched"; under 80% → try `--model small.en`, or `--estimate`. |
| **"storyboard"** | `python scripts/storyboard.py draft projects/<slug>` → `shots.draft.yaml`. Then write the real `shots.yaml`: fill `assets:` (every image, with role villain/victim/witness) and give every shot a plate + characters + camera + SFX following `rules/storyboard_rules.md`. Write a human `storyboard.md` table too. Run `storyboard.py lint` until clean. |
| **"images"** | `python scripts/storyboard.py prompts projects/<slug>` → `prompts/flow_batches.md`. Either the user pastes batches into Google Flow / Gemini, or — if you have a browser tool — open https://labs.google/flow yourself, paste one batch of 6, download into `images/<exact name>.png`, repeat. Never exceed the free credits; check the counter. |
| **"key them"** | `python scripts/key_green.py projects/<slug>`, then LOOK at `keyed/_preview.png`. Halo → `--lo 0.12`; holes in the character → `--lo 0.25 --hi 0.7`; re-roll images with green clothing. |
| **"render"** | `python scripts/run_pipeline.py projects/<slug> --from lint` (lint → mix → render). First do `python scripts/compose.py projects/<slug> --stills 0.5 5 10 …` and look at the PNGs; fix framing (`x, y, h, bg_focus, bg_zoom`) before the full render. |

## Rules you must keep
- **True stories only.** Two sources per fact in script.md. Dramatised lines only for documented actions, marked *(dramatised)*.
- **Free only.** Never sign the user up for paid tools. ElevenLabs is an optional upgrade the user chooses.
- Script: cold open (one shocking true line, no intro) → one beat per sentence, flat → verdict, then silence.
- Storyboard: 1 sentence = 1 shot, a new visual ~every 1.5 s, villain on screen every 5–10 s, close-ups only for victims, crowds in slow sideways sweeps, camera always moving, continuous direction across cuts.
- Images: one character per image on flat #00FF00, clean empty plates, the locked style string from `rules/style_bible.md` at the end of every prompt, outfit described identically each time.
- Before claiming it is done: `storyboard.py lint` clean, stills inspected, `final.mp4` plays, `ffprobe` shows 1080×1920 h264 + aac.

## Project layout
```
projects/<slug>/
  script.md  script_by_character.md  voices.yaml  storyboard.md  shots.yaml
  images/    raw generations: bg_*.png plates, char_*/prop_* on green
  keyed/     RGBA cut-outs (key_green.py) + _preview.png
  audio/     lines/*.wav, voice.wav, lines.json, mix.wav
  words.json prompts/flow_batches.md  build/still_*.png  final.mp4
```
