---
name: zelva_style_story
description: Makes a finished 1080x1920 Zelva-style story reel (2D ink art, moving 3D-style camera, yellow word captions) from the user's own narration mp3 and shot list, with SureThing drawing (surething image generate) and the bundled engine animating everything and no Kie.ai. Use when the user asks for a Zelva-style video or story animation for his audio; for the 1950s retro cartoon look use the retro-shorts kit.
---

# Zelva-style story reel (free rebuild)

the user gives the **narration mp3** (his own voice) and usually a **visual_prompts.md** shot list. You draw every picture
with SureThing's image tool, animate it with the retro kit's multiplane compositor plus the Zelva camera grammar, and deliver
`final.mp4`: 1080x1920, 30 fps, yellow word-by-word captions on his words, SFX + ambience beds, -14 LUFS, true silence
at the end. He does not need to give a story idea or a voice. No Kie.ai, no ElevenLabs, no API key, no key file.

**Engine:** this skill reuses the retro-Shorts kit bundled in this skill at `engine/retro-shorts-kit`
(override with `ZELVA_KIT=...`): its `word_timing.py` (faster-whisper), `compose.py` (multiplane renderer, captions),
`mix_audio.py` + `sfx.py` + `ambience.py` (SFX, beds, room tone, loudness, end silence). The skill adds:

| Script (in `scripts/`) | Does |
|---|---|
| `zelva.py` | one front door: `new, intake, images, lint, mix, stills, render, sheet, check, clip` |
| `zelva_intake.py` | mp3 -> `audio/voice.wav` + silence tail; transcript if no script; `words.json` |
| `zelva_images.py` | draws `images:` with `surething image generate` (refs uploaded via `surething file upload`): masters first, every other picture with its master as reference |
| `zelva_render.py` | kit renderer + camera pins (`camera.path`), roll, `wash`, `bg_blur`, blurred foreground layers, `poses:` pins, directional whip pans, optional video clips |
| `assets/look.json` | the Zelva style blocks (CHAR, ENV, LENS, ZELVA, VIDEO): flat ink European comic look, rose-pink skin `#EB949E` |

Set this once per shell (`SKILL_DIR` = the folder this SKILL.md is in):
```bash
SKILL_DIR=/path/to/zelva_style_story
Z="uv run -q --with numpy --with scipy --with pyyaml --with pillow --with opencv-python-headless --with faster-whisper --with soundfile python $SKILL_DIR/scripts/zelva.py"
```

## Steps

1. **New project.** `$Z new <slug>` -> `<kit>/projects/<slug>/` with a `shots.yaml` template. Save his mp3 there.
2. **Voice + word times.** `$Z intake <slug> his_narration.mp3` (2 s of digital silence is added as the tail).
   With no `script_by_character.md`, whisper writes one: fix names and numbers (`{1925|nineteen twenty-five}`), then
   `$Z intake <slug> --retime`. Check the printed "N/N script tokens matched" (under 90% -> fix the script).
   Never re-voice, chop or speed up his audio.
3. **Plan `shots.yaml`** from his shot list, the word list and `references/camera_grammar.md`. Read the finished
   example `references/example_eiffel_shots.yaml` first. Rules that make it Zelva:
   - a new angle every 1.5-2.5 s, cut on a word (`word:`), `angle:` different at every cut;
   - camera pins (`camera.path`) about every 0.7 s, every key different: the camera never stops;
   - bold angles (ECU inserts of eyes/hands, ground-level low, top-down overhead, over-the-shoulder);
   - depth in a third or more of shots: blurred `fg` layer near the lens or `bg_blur` behind a crisp figure;
   - one colour wash per scene, whip pans between scenes, cause before effect, filter-safe.
   Follow his shot list's content and order; where it is silent, choose the angle yourself.
   Picture kinds (`images:`): `sheet` (master, auto-added per character), `plate` / `wide_plate` (empty set),
   `key` (full frame with the character drawn in; best for close-ups, inserts, overheads), `cutout` (transparent
   figure for multiplane shots and pose pins), `fg` (transparent near-lens object). Write `<name>` in every prompt
   that shows a character, even just a hand; that pulls in their master so they stay on-model.
4. **Draw.** `$Z images <slug>` (run from any folder). Masters first; look at each sheet before the rest is drawn
   (`--only sheet_x`, then the full run). Redraw one with `--redo name`. Look at every picture: invented text,
   wrong face, extra fingers -> redraw. Default model `gpt-image-2.5-flare` (override `--model`); uses SureThing credits per picture, a 60 s reel is ~45 pictures. Tell the user the picture count before a full run.
5. **Lint, sound, stills.** `$Z lint <slug>` until no ERROR. `$Z mix <slug>`. `$Z stills <slug> 0.5 2.1 ...` (one per
   shot) and look at them: captions off faces, no plate edge, figures on their floor line, fg not covering the subject.
6. **Render + check.** `$Z render <slug>` (~2.5 s of wall time per second of reel here; long reels can go on a worker
   sandbox). `$Z check <slug>` (h264 1080x1920, aac 48 kHz, -14 LUFS, silence after the last word) and `$Z sheet <slug>`,
   then view `build/frame_sheet.jpg` for frozen shots, off-model faces, wrong order, captions over faces.
7. **Deliver** `final.mp4` with the frame sheet and a NOTES.md (what changed from his shot list, measured numbers).

## Captions
Default = the yellow captions of his earlier reels: Anton, `#FFD400`, thick black outline, up to 3 words building
word by word with a pop, `y: 0.76`. The original Zelva lowercase look is one line:
`captions: {font: assets/fonts/Anton-Regular.ttf, size: 100, color: "#E2B010", uppercase: false, y: 0.785, max_words: 3, mode: chunk}`.

## Optional: real camera moves (costs credits, off by default)
**SureThing port note:** `$Z clip` still calls the platform's `text_to_video` and will NOT run here. For a hero clip, use
`surething video generate` manually (read /skills/generate-video/SKILL.md), strip audio with ffmpeg, save to
`clips/<shot_id>.mp4`, then add `clip:` to the shot. Original the platform text below for reference.

For one hero shot (an orbit or a character really acting) `$Z clip <slug> <shot_id> --model h3-max-turbo-reference-768p --seconds 4`
prints the estimate; add `--yes` to run it. It sends the shot's plate/cut-outs/master sheets and its `video_prompt:`
text, strips the clip's audio and saves `clips/<shot_id>.mp4`; then add `clip: clips/<shot_id>.mp4` (and
`clip_map: [[shot_s, clip_s], ...]` to land clip moments on narration seconds) to that shot. Captions, wash, fg layers
and whips still apply on top. Cost on the platform credits: about 40 credits/s at 480p, 64/s at 768p, 128/s at 1080p plus
reference tokens (a 4 s 768p clip is roughly 260 credits); 1-15 s per clip; faces can drift from the master. Ask
the user before spending. Without it, everything above is the fallback and is the default.

## Edge cases
- No shot list: plan from the transcript (one beat per sentence, split long ones at commas).
- Transparent cut-outs come back with alpha 0-254; no green keying is needed. Never dress a figure to match the plate.
- 2:3 pictures are cropped to 9:16: keep subjects in the central 80% width (the prompts already say so).
- A pose pin (`poses:`) restarts nothing else; don't combine it with a layer `move:` (move with the camera instead).
- Plates zoomed below `z: 1.0` can show an edge; keep `z >= 1.0`. Roll over ~6 degrees costs a big zoom.
- Whisper splits or merges a word: fix the script line, `--retime`. Shot `word:` indexes shift if word counts change.

## Credit
The look follows Zelva Studio's style; the pinned-keyframe method was shared by Samarth (@samarthg1911). Make original
stories; don't re-upload someone else's video.
