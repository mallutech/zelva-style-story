# Zelva camera grammar, in shots.yaml terms

Measured frame by frame from Zelva Studio shorts (method shared by Samarth, @samarthg1911). Use it when writing `shots:`.

| Zelva rule | How to write it |
|---|---|
| A new angle every 1.5-2.5 s (30 s = 12-16 shots) | one shot per 1.5-2.5 s, cut on a word (`word:` index); set `angle:` so lint catches two same angles in a row |
| The camera always moves inside a shot | `camera.path` keys at 0, ~0.7, ~1.4 ... and the shot end; every key differs. Never a still frame |
| Pinned keyframes about every 0.7 s (0.5 s in action) | camera keys every 0.7 s, plus `poses:` pins on the beat (hat tip on "Tower", a stamp on each word) |
| Push-in to an extreme close-up | `z` 1.0 -> 1.18 over the shot on a `key` image with `bg_depth: 0.9` |
| Spiralling crane down from overhead | overhead `key`, `z` 1.10 -> 1.0 with `r` -4 -> 0 |
| Orbit round a character | multiplane: plate depth 0, figure 0.7, fg 1.5; move `x` -0.04 -> 0.04 with `r` 1 -> -1 (layers slide at different speeds) |
| Dolly backward ahead of a walker | `z` falls slowly 1.13 -> 1.02 while the figure has `move: {walk: true}` |
| Crane up / tilt | `y` 0.07 -> -0.04 (plus a little `z`) |
| Sideways sweep across a crowd | `wide_plate` + group cut-out, `x` -0.08 -> 0.05 |
| Bold angles | prompts say it: extreme close-up of eyes/hands (inserts), ground-level low angle, top-down overhead, over-the-shoulder |
| Depth: something blurred in the near foreground | an `fg` image layer, `depth: 1.4-1.6`, `blur: 14-20`, `dim: 0.4-0.5`; or `bg_blur: 3-6` behind a crisp figure |
| One dominant colour of light | `wash: {color, amount 0.08-0.25}`: golden sunset `#ff8a3d`, night navy/teal `#2c5a8c` |
| Whip pans between scenes | `transition_in: whip`, `whip_dir: 1` or `-1` (a whoosh is added to the mix by itself) |
| Impacts | `shake: [{amp: 0.012, at: 0.56, decay: 0.2}]` + a `thud`/`impact_hit` cue at the same second; cause before effect |
| Retimed to the narration | shot starts are word indexes from `words.json`; pose pins and SFX use seconds you read off the word list |
| End | the payoff line, then true silence (`end_silence: true`, intake adds a 2 s tail) with the slowest move of the reel |

Keep it filter-safe: no gore, no stabbing, no blood close-ups. Always write the character tag (`<hero>`) in any prompt that
shows them, even hands, or the image model invents a stranger. `onoda_takes_example.json` is the original skill's 29 s plan
(Kie format, kept only as a source of shot ideas: read its `pins` and `move` text, do not run it).
