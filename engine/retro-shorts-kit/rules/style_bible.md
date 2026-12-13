# Style bible — retro 2.5D cel cartoon

**Look:** hand-inked 1950s cel cartoon. Thick, confident black outlines. Flat colour with one shadow tone.
Caricatured faces: big noses, small eyes for villains, big wet eyes for victims. Paper grain. Muted
period palette: mustard `#C9A227`, teal `#2F6F6A`, brick red `#9E3B2C`, olive `#6B6B2E`, cream `#EFE3C2`, ink `#1A1410`.

**Locked style string** (paste at the end of every image prompt, never change it mid-project):

```text
hand-inked retro 1950s cel cartoon, thick confident black ink outlines, flat cel shading with one shadow tone, caricatured exaggerated faces, limited muted palette (mustard, teal, brick red, olive, cream), subtle paper grain, vintage animation still, no text, no letters, no watermark
```

**Characters:** one per image, full figure with feet, centred, on flat pure green `#00FF00`, no floor, no cast shadow.
Never dress a character in green (it keys out). Keep each character's outfit described identically in every prompt
(copy the description from `assets:` in shots.yaml) so they stay on-model.

**Plates:** nobody in them. Eye-level, strong depth, a framing element in the foreground (door frame, lamp, railing).
Vertical 9:16, or 16:9 for plates meant for sideways sweeps.

**Finish (compose.py):** warm tint (`warmth 0.06`), contrast 1.06, vignette 0.45, film grain boiling at 12 fps,
character idle motion on twos (12 fps). Captions: Anton, yellow `#FFD400`, black outline, uppercase.

**Voice:** calm, low, unhurried narrator; villains slightly faster and clipped. No music anywhere.
