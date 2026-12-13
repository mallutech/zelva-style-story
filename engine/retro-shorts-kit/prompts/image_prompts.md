# Image prompt templates (free: Google Flow / Gemini)

Free paths, pick one:
- **Google Flow** — https://labs.google/flow → new project → *Images* (Imagen/"Nano Banana" image models; image generation has been 0 credits on the free tier — check the credit counter before each batch, limits change). Batches of 6 work well.
- **Gemini app** — https://gemini.google.com → "Create image". Free daily quota; ask for one image per message if it merges them.
- **Agent-driven:** if your agent has a browser (Antigravity browser, Claude Code + Playwright MCP), have it open Flow, paste one batch, wait, download all 6 into `images/` with the exact names, then run the next batch. You stay signed in to your own Google account; the agent never needs a password.

The fastest way to get prompts for *your* story: fill `assets:` in shots.yaml and run
`python scripts/storyboard.py prompts <project>` → `prompts/flow_batches.md` (6 per batch, missing files first).

## Locked style (end of every prompt)

```text
Style: hand-inked retro 1950s cel cartoon, thick confident black ink outlines, flat cel shading with one shadow tone, caricatured exaggerated faces, limited muted palette (mustard, teal, brick red, olive, cream), subtle paper grain, vintage animation still, no text, no letters, no watermark.
```

## Templates

**Character on green** (`char_<name>_<pose>.png`)
```text
{who: age, job, era, outfit in the SAME words every time}, {pose/action}, {expression}. Single character only, full figure with feet visible, centered, isolated on a perfectly flat solid pure green (#00FF00) chroma-key background, no floor, no cast shadow, no green in the character. Vertical 9:16. Style: …
```

**Victim close-up on green** (`char_<name>_cu.png`)
```text
Close-up head and shoulders of {who}, {emotion}, eyes readable, looking {direction}. Isolated on a perfectly flat solid pure green (#00FF00) chroma-key background, no shadow, no green in the character. Vertical 9:16. Style: …
```

**Crowd on green** (`char_crowd_<n>.png`, for sideways sweeps)
```text
A small crowd of 4-6 {who} side by side, {reaction}, full figures, isolated on a perfectly flat solid pure green (#00FF00) chroma-key background, no floor, no shadow. Wide 16:9. Style: …
```

**Background plate** (`bg_<place>.png`)
```text
{place, era, season, time of day, key landmark}. Clean empty background plate, absolutely no people or characters, strong depth with foreground framing elements, eye-level camera, vertical 9:16. Style: …
```

**Wide plate for sweeps** (`bg_<place>_wide.png`) — same, ending `very wide panoramic establishing view, 16:9`.

**Prop on green** (`prop_<thing>.png`) — `{object}. Single object only, centered, isolated on a perfectly flat solid pure green (#00FF00) chroma-key background, no shadow. Style: …`

## Batch of 6 — copy-paste example

```text
Generate 6 separate images, one per numbered prompt, locked retro cel style, characters on flat green.
1. [char_grocer_angry] A heavy-set 1930s grocer in a white apron and paper hat, arms crossed, sneering. Single character only, full figure with feet visible, centered, isolated on a perfectly flat solid pure green (#00FF00) background, no floor, no shadow. Vertical 9:16. Style: hand-inked retro 1950s cel cartoon, thick black ink outlines, flat cel shading, caricatured faces, muted mustard/teal/brick/cream palette, paper grain, no text.
2. [char_grocer_point] The same grocer (white apron, paper hat) pointing at the door, shouting. …same tail…
3. [char_boy_cu] Close-up head and shoulders of a thin 10-year-old boy in a patched sweater, eyes wet, looking up. …green tail…
4. [bg_grocery] 1930s small-town grocery interior, wooden shelves of tins, counter with a brass till, door with a bell. Clean empty background plate, no people, foreground framing, vertical 9:16. …style…
5. [bg_street_night] The same small-town main street at night, one street lamp, rain. Clean empty plate, no people, vertical 9:16. …style…
6. [prop_bread] A single loaf of bread wrapped in paper. Single object only, on flat pure green (#00FF00), no shadow. …style…
```

## Fixes for bad generations
- Green spill / green clothing → add "no green anywhere on the character", re-roll.
- Cast shadow on the green → add "no shadow, no floor, character floating on flat colour".
- Text or signage appears → add "no text, no letters, blank signs".
- Character off-model → paste the identical outfit sentence and attach the first good image as a reference (Flow "ingredients" / Gemini image upload).
- Plate has people in it → "absolutely empty, nobody, no figures in windows".
