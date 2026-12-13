# Retro Shorts Kit — free retro 2.5D cartoon true-story Shorts

A free, self-contained version of the "retro 2.5D animation" workflow (Zelva Studio style, as shown by Income Shift),
with no paid skill pack. You give it a true story; it gives you a 1080×1920 Short: flat factual narration, a new
shot about every 1.5 s, multiplane parallax with a camera that never stops, characters that breathe and sway,
word-synced yellow captions, room tone and procedural SFX. No music.

| Step | Tool | Cost |
|---|---|---|
| Story + script + storyboard | any AI agent (Antigravity/Gemini, Claude Code…) or you, following `rules/` | free tier |
| Voices | **Piper** local TTS (or record yourself; ElevenLabs optional) | free |
| Word timestamps | **faster-whisper** (local) | free |
| Images | **Google Flow** / Gemini, copy-paste batches of 6 from `prompts/` | free tier |
| Keying, parallax, captions, SFX, render | the Python scripts here + **ffmpeg** | free |

## Install (once)

1. Install **Python 3.10+** and **ffmpeg** (Windows: `winget install ffmpeg`; macOS: `brew install ffmpeg`; Linux: `apt install ffmpeg`).
2. In this folder:
   ```bash
   python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   python scripts/setup_check.py                           # downloads 4 Piper voices (~250 MB) + the caption font
   ```
3. Check the pipeline works on the included example:
   ```bash
   python scripts/run_pipeline.py examples/molasses_1919
   ```
   → `examples/molasses_1919/final.mp4` (about 1 min on a laptop).

## Use it with an agent

- **Google Antigravity:** open this folder as the workspace (or copy it into your skills folder; `SKILL.md` has the
  frontmatter). Say **"set yourself up"**, then **"start"**.
- **Claude Code / Codex / Cursor:** open the folder; `CLAUDE.md` / `AGENTS.md` are read automatically. Same commands.
- **By hand:** follow the steps below.

## The workflow

```text
start ─► script.md ─► script_by_character.md ─► voice.wav ─► words.json ─► shots.yaml ─► images/ ─► keyed/ ─► mix.wav ─► final.mp4
         (formula)      (per speaker)            (Piper)      (whisper)     (24 rules)    (Flow ×6)  (key)     (SFX)      (render)
```

```bash
python scripts/new_project.py my_story                     # projects/my_story/ from templates
# write script.md + script_by_character.md   (rules/script_formula.md)
python scripts/tts_local.py     projects/my_story          # free voices -> audio/voice.wav
python scripts/word_timing.py   projects/my_story          # -> words.json
python scripts/storyboard.py draft   projects/my_story     # -> shots.draft.yaml; edit into shots.yaml
python scripts/storyboard.py prompts projects/my_story     # -> prompts/flow_batches.md (paste into Flow, 6 at a time)
# save the images into projects/my_story/images/ with the listed names
python scripts/key_green.py     projects/my_story          # -> keyed/*.png + keyed/_preview.png
python scripts/storyboard.py lint    projects/my_story     # rule check
python scripts/compose.py projects/my_story --stills 1 5 9 # eyeball frames in build/
python scripts/run_pipeline.py  projects/my_story --from mix   # mix + 1080x1920 render -> final.mp4
```

Own voice instead of TTS: record each line as `audio/lines/000_NARRATOR.wav`, `001_JELL.wav`… (names match
the line order) and run `tts_local.py --reuse`, or drop one `audio/voice.wav` and use `run_pipeline.py --recorded`.

## What is in here

| Path | What |
|---|---|
| `AGENTS.md`, `SKILL.md`, `CLAUDE.md`, `GEMINI.md` | agent instructions (same content, different entry points) |
| `rules/script_formula.md` | cold open → one beat per sentence → verdict, then silence |
| `rules/storyboard_rules.md` | the 24 editing rules (1 sentence = 1 shot, ~1.5 s per visual, villain every 5–10 s…) |
| `rules/style_bible.md` | the locked retro cel look, palette, style string |
| `prompts/image_prompts.md` | Flow/Gemini templates, a copy-paste batch of 6, fixes for bad generations |
| `prompts/story_finder.md` | the "start" prompt: 10 true stories |
| `templates/` | blank project files + `shots.example.yaml` |
| `scripts/` | the pipeline (below) |
| `examples/molasses_1919/` | complete worked example (pipeline test): 8 images, voices, words.json, shots.yaml. Re-render with `run_pipeline.py examples/molasses_1919 --from render` |

| Script | Does |
|---|---|
| `setup_check.py` | checks ffmpeg/python/packages, downloads Piper voices + font |
| `tts_local.py` | Piper TTS per character → `audio/voice.wav`, `lines.json` |
| `word_timing.py` | faster-whisper word timestamps, aligned to the script's spelling → `words.json` |
| `storyboard.py` | `draft` timed shot list · `lint` rule check · `prompts` Flow batches of 6 |
| (tip) | images generated with a real transparent background can skip keying: copy them into `keyed/` |
| `key_green.py` | auto key-colour, spill removal, speckle cleanup, soft edge, trim, preview sheet |
| `sfx.py` | 23 procedural SFX + room tone (pure numpy); `--render dir` to audition |
| `mix_audio.py` | voice + room tone + SFX cues, ducking, −14 LUFS → `audio/mix.wav` |
| `compose.py` | multiplane parallax, camera moves, idle motion, transitions, captions, grade → H.264 MP4 |
| `run_pipeline.py` | runs everything in order, resumable with `--from` |

## shots.yaml reference

```yaml
fps: 30
size: [1080, 1920]
cut_lead: 0.08                 # cut this long before the shot's first word
fade_out: 0.8
end_silence: true             # true digital silence after the last word (the verdict beat)
room_tone: {kind: interior|exterior, level_db: -40}
sfx_duck_db: 7                 # SFX dip under the voice
ambience:                      # optional "background life": one bed per scene, crossfaded at cuts (scripts/ambience.py)
  level_db: 0                  # master trim for all beds
  crossfade: 0.35
  duck_db: 6                   # beds dip slowly under speech (no pumping)
  by_bg: {bg_street: street, bg_bar: bar}      # background plate (file stem) -> bed name
  beds:
    bar:
      - {file: sfx/restaurant_ambience.wav, skip: 4, gain_db: -25, lowpass: 2200}   # looped, random offsets, wide stereo
      - {events: [{name: glass_clink}], every: [2, 5], gain_db: -26, pan: 0.8, reverb: 0.3}
      - {hum: 60, gain_db: -44}
    street:
      - {file: sfx/howling_wind.wav, gain_db: -30, lowpass: 1500}
      - {events: [{name: horse_cart, dur: 6}], at: [6.2], gain_db: -21}             # fixed timeline seconds
      - {noise: pink, band: [80, 1500], am_hz: 3, gain_db: -36}                     # fan whirr / air
captions: {font: assets/fonts/Anton-Regular.ttf, size: 124, color: "#FFD400", y: 0.70,
           max_words: 3, mode: build|chunk|word, pop: true, uppercase: true, speaker_colors: {JELL: "#FFFFFF"}}
style: {grain: 0.055, vignette: 0.45, warmth: 0.06, contrast: 1.06, on_twos: true}
assets:                        # every image: kind (plate|wide_plate|character|closeup|group|prop), role, prompt
  char_jell: {kind: character, role: villain, prompt: "..."}
shots:
  - id: s01
    word: 0                    # or start: 0.0 / dur: 1.5 ; end defaults to next shot
    bg: images/bg_street.png
    bg_focus: [0.6, 0.4]       # point of the plate at frame centre (0-1)
    bg_zoom: 1.0
    bg_dim: 0.8                # optional: darken the plate (night, shadows)
    camera: {move: push_in|pull_out|pan_left|pan_right|sweep_left|sweep_right|tilt_up|tilt_down|drift|static,
             amount: 0.12, ease: linear|inout|out|in}      # or from: {x,y,z} to: {x,y,z}
    shake: {amp: 0.03, at: 1.1, decay: 0.6}      # or a list of shakes, e.g. one per stamp hit
    transition_in: cut|whip|flash|dip
    layers:
      - image: keyed/char_jell.png
        x: 0.5          # feet position, fraction of width
        y: 1.0          # feet position, fraction of height
        h: 0.62         # character height, fraction of frame height (>= 0.85 = close-up)
        depth: 0.6      # 0 far … 1 near (parallax + zoom strength); > 0.95 = foreground over grade
        idle: [breathe, sway, shift, bob, tremble]
        enter: rise|pop|slide_left|slide_right
        move: {dx: -0.3, dy: 0, walk: true, ease: linear}
        at: 0.3         # appear 0.3 s after the cut (entrance plays from here); until: 1.2 hides it again
        speaker: JELL   # bobs while this character's words are spoken
        flip: false
        opacity: 1.0    # < 1 for ghosts;  dim: 0.5 puts a figure in shadow;  idle_amount: 2 exaggerates idle motion
        anchor: bottom|center|top
    sfx:
      - {name: gunshot, at: 0.0, gain_db: -6, dur: 1.2, pitch: 1.0, pan: 0.0, seed: 1}
      - {file: sfx/my_door.wav, at: 0.4, gain_db: -8}     # your own sample (peak-normalised like the procedural ones)
      - {file: sfx/pouring_wine.wav, start: 5.1, len: 0.75, fade: 0.08, at: 1.0, gain_db: -17}   # one slice of a long recording
    ambience: bar              # optional per-shot bed override (`none` = dry)
```

SFX names: `gunshot whoosh whip_pan fire crowd_murmur door_slam door_creak paper_slap footsteps thud glass_break
heartbeat wind bell clock_tick typewriter rumble splash gavel metal_groan rivet_pop camera_flash impact_hit
glass_clink pour gulp squelch crunch ice_crack engine_roar car_horn siren trombone_wah gas_hiss cash_register
pencil_tap crow phone_ring electric_buzz pen_scratch shop_bell sting pop crowd_gasp horse_cart el_train drip
distant_horn`.

Check the SFX against the voice with `python scripts/mix_audio.py <project> --stems`, which writes `audio/stem_voice.wav` and
`audio/stem_sfx.wav` (and `audio/stem_amb.wav` when beds are on). Keep hits in the gaps between lines and keep beds (wind, engine, rumble, heartbeat) about 8 dB under the voice.

### Background life (free real recordings)

Procedural SFX are great for hits; for a living room/street/crowd under the whole Short, use real CC0 / public-domain
recordings. `scripts/fetch_free_sfx.py` searches Wikimedia Commons and only downloads CC0/PD files (no account, no key),
converts them to 48 kHz WAV and writes `CREDITS.md`:

```bash
python scripts/fetch_free_sfx.py search "restaurant ambience" "howling wind" "rain" "clock ticking"
python scripts/fetch_free_sfx.py get projects/my_story/sfx "File:Restaurant ambience.ogg" "File:Howling wind.ogg"
```

Then map one bed per scene in `ambience:` (above). Each bed layer's `gain_db` is relative to the narration's speech level;
aim for the whole bed about 24 dB under the voice (each layer ~-25 to -35). Before using a recording, listen for
modern sounds (sirens, phones, engines), music, or clear speech, and trim with `skip:` / `use: [a, b]`.
Tip: run faster-whisper on a crowd file - if it transcribes sentences, the speech is too intelligible for a bed.

## Known limits

- Piper voices are clear but plainer than ElevenLabs; the flat-narrator style hides most of it. Recording yourself is the best free option.
- Procedural SFX are stylised (good for gunshots, whooshes, impacts, rumble, ticks; crowds and fire are approximate). Swap any cue for a real CC0 sample with `{file: sfx/door.wav, at: 0.2, gain_db: -8}`.
- Characters are cut-outs: no lip-sync or limb animation; motion is breathe/sway/shift/bob/tremble plus entrances and travel.
- Google Flow / Gemini free quotas and credit rules change; the kit never depends on a paid tier, but you may wait for quota to reset.
- Rendering is CPU-only: ~1.5–3× real time on a laptop at 1080×1920.
