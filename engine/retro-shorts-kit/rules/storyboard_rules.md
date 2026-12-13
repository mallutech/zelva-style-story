# Storyboard & editing rules (24)

`python scripts/storyboard.py lint <project>` checks the rules marked **[lint]**.

## Rhythm
1. **1 sentence = 1 shot.** Every new sentence is a cut. [draft]
2. **A new visual about every 1.5 s** (~33 shots per 60 s). Long sentences split into 2–3 shots at a comma. [lint: warns > 3 s]
3. Cut **on the word**, a hair early (0.08 s, `cut_lead`), never mid-word.
4. The cold-open shot is the strongest image you have, already moving at frame 1.

## Who is on screen
5. **The recurring villain appears every 5–10 s.** Give the asset `role: villain`. [lint]
6. **Close-ups only for victims** (head-and-shoulders, `h` ≥ 0.85). Villains get mid shots and low angles, never sympathy close-ups. [lint]
7. **Crowds get slow sideways sweeps** (`sweep_left/right`), never push-ins.
8. One focal character per shot. Two at most; a third only in a crowd sweep.

## Camera
9. **The camera never stops.** Every shot has a push, pull, pan, sweep, tilt or drift; `static` is a lint warning. [lint]
10. **Motion continuity across cuts:** don't reverse a pan on the next shot; put a push/pull between direction changes. Use `linear` ease mid-sequence so speed carries through the cut. [lint]
11. Push in on revelations, pull out on scale ("fifty feet tall", "two million gallons").
12. Tilt up for height/power, tilt down for falls and aftermath.
13. Impacts (shots, crashes, bursts) get `shake` + a `flash` or `whip` transition — max 3 per minute.
14. The verdict shot is the slowest move in the video (`ease: out`) and may `dip` in.

## Depth (multiplane)
15. Every shot is built from planes: far plate (`depth 0`), mid characters (`0.5–0.7`), optional near props (`> 0.95`).
16. Characters always have idle motion (`breathe`, `sway`, `shift`, `bob`; `tremble` for fear). Nobody is a frozen sticker.
17. Characters stand on the plate's floor line (`y ≈ 1.0`, anchored at the feet), scaled to the plate's perspective.
18. Re-use plates with a different `bg_focus`/`bg_zoom` rather than generating near-duplicates.

## Captions
19. **Word-synced yellow captions** (`#FFD400`, heavy condensed font, thick black outline), 1–3 words at a time, building as spoken, active word pops.
20. Captions sit in the lower-middle third (`y ≈ 0.68–0.72`), clear of faces and of the Shorts UI at the bottom.
21. Dialogue lines can use another caption colour (`speaker_colors`).

## Sound
22. **No music.** Room tone under everything (interior/exterior) + procedural SFX under the voice.
23. ~1 SFX per 3 s of runtime (≈19 per minute): whooshes on whips, the literal sound of each event (gunshot, door, paper slap, fire, crowd). SFX duck under the voice.
24. **The verdict, then silence.** Nothing after the last line except room tone and the fade (1–2 s). [lint]

## Asset budget
~56 images for 60 s: 30–40 character/prop cut-outs on flat green + 12–20 clean background plates.
Batch them 6 at a time (Flow limits); see `prompts/image_prompts.md`.
