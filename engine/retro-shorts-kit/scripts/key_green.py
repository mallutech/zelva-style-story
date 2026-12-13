#!/usr/bin/env python3
"""Step 6a - key out the flat green behind every character image.

  python scripts/key_green.py projects/my_story            # keys images/*.png|jpg|webp except bg_* / plate_*
  python scripts/key_green.py projects/my_story --only char_jell.png --soft 1.5

For each image it:
  1. samples the border to find the actual key colour (Flow/Gemini greens are never exactly #00FF00),
  2. builds alpha from "how much greener than red/blue" a pixel is, relative to the key,
  3. removes green spill on the edges (no green halo), cleans speckles, softens the edge 1px,
  4. trims to the character and pads a little, saving keyed/<name>.png (RGBA),
  5. writes keyed/_preview.png (all cut-outs on a checkerboard) so you or your agent can eyeball it.

Rules for images that key well: one character, flat green, no green clothing/props,
no cast shadow on the green, thick dark outline. See prompts/image_prompts.md.
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def estimate_key(img):
    h, w = img.shape[:2]
    b = max(4, min(h, w) // 40)
    border = np.concatenate([img[:b].reshape(-1, 3), img[-b:].reshape(-1, 3),
                             img[:, :b].reshape(-1, 3), img[:, -b:].reshape(-1, 3)]).astype(np.float32)
    r, g, bl = border[:, 0], border[:, 1], border[:, 2]
    greenish = border[(g - np.maximum(r, bl)) > 40]
    if len(greenish) < 50:
        return np.array([0, 255, 0], np.float32), False
    return np.median(greenish, axis=0), True


def key_image(rgb, soft=1.0, lo=0.18, hi=0.55, min_island=0.002):
    img = rgb.astype(np.float32)
    key, found = estimate_key(rgb)
    key_spill = max(40.0, key[1] - max(key[0], key[2]))
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    spill = g - np.maximum(r, b)                       # >0 means greener than it should be
    s = np.clip(spill / key_spill, 0, 1.5)
    alpha = 1.0 - np.clip((s - lo) / (hi - lo), 0, 1)  # 1 = keep, 0 = key

    # clean: drop small islands of opaque pixels (stray speckles on the green)
    a8 = (alpha > 0.5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(a8, 8)
    area = a8.size
    keep = np.zeros(n, bool)
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] > min_island * area
    if n > 1 and not keep.any():
        keep[1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])] = True
    mask = keep[lab]
    alpha = np.where(mask | (alpha < 0.5), alpha, 0) * (cv2.dilate(mask.astype(np.uint8), np.ones((5, 5))) > 0)
    # fill pin-holes of green inside the character (closed shapes only)
    inv = (alpha < 0.5).astype(np.uint8)
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(inv, 4)
    for i in range(1, n2):
        x, y, w, h, ar = st2[i]
        touches = x == 0 or y == 0 or x + w == inv.shape[1] or y + h == inv.shape[0]
        if not touches and ar < 0.0004 * area:
            alpha[lab2 == i] = 1.0

    # despill: pull green down to max(r,b) where it sticks out, strongest near the edge
    edge = cv2.dilate((alpha < 0.98).astype(np.uint8), np.ones((7, 7))) > 0
    limit = np.maximum(r, b)
    g2 = np.where(edge & (g > limit), limit + (g - limit) * 0.15, g)
    g2 = np.where(~edge & (spill > 0.6 * key_spill), limit, g2)  # leftover green islands inside
    out_rgb = np.stack([r, g2, b], -1)

    # soften edge
    if soft > 0:
        alpha = cv2.GaussianBlur(alpha.astype(np.float32), (0, 0), soft)
        alpha = np.clip((alpha - 0.08) / 0.84, 0, 1)
    rgba = np.dstack([np.clip(out_rgb, 0, 255), alpha * 255]).astype(np.uint8)
    return rgba, key, found


def trim(rgba, pad=12):
    ys, xs = np.where(rgba[..., 3] > 8)
    if len(xs) == 0:
        return rgba, (0, 0, rgba.shape[1], rgba.shape[0])
    x0, x1 = max(0, xs.min() - pad), min(rgba.shape[1], xs.max() + pad + 1)
    y0, y1 = max(0, ys.min() - pad), min(rgba.shape[0], ys.max() + pad + 1)
    return rgba[y0:y1, x0:x1], (int(x0), int(y0), int(x1), int(y1))


def checker(h, w, s=24):
    yy, xx = np.mgrid[0:h, 0:w]
    c = (((yy // s) + (xx // s)) % 2).astype(np.float32)
    return (np.stack([c] * 3, -1) * 60 + 170).astype(np.float32)


def preview(cuts, path, cell=360):
    tiles = []
    for name, rgba in cuts:
        h, w = rgba.shape[:2]
        sc = cell / max(h, w)
        im = cv2.resize(rgba, (max(1, int(w * sc)), max(1, int(h * sc))), interpolation=cv2.INTER_AREA)
        bg = checker(cell, cell)
        y0, x0 = (cell - im.shape[0]) // 2, (cell - im.shape[1]) // 2
        a = im[..., 3:4].astype(np.float32) / 255
        reg = bg[y0:y0 + im.shape[0], x0:x0 + im.shape[1]]
        bg[y0:y0 + im.shape[0], x0:x0 + im.shape[1]] = reg * (1 - a) + im[..., :3] * a
        bg = np.ascontiguousarray(bg.astype(np.uint8))
        cv2.putText(bg, name[:28], (6, cell - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)
        tiles.append(bg)
    cols = min(4, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    sheet = np.full((rows * cell, cols * cell, 3), 255, np.uint8)
    for i, t in enumerate(tiles):
        sheet[(i // cols) * cell:(i // cols + 1) * cell, (i % cols) * cell:(i % cols + 1) * cell] = t
    cv2.imwrite(str(path), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--only", nargs="*", help="file names inside images/ to key")
    ap.add_argument("--soft", type=float, default=1.0, help="edge softness in px")
    ap.add_argument("--lo", type=float, default=0.18, help="lower = keys more aggressively")
    ap.add_argument("--hi", type=float, default=0.55)
    ap.add_argument("--skip-prefix", nargs="*", default=["bg_", "plate_", "fg_plate_"])
    a = ap.parse_args()
    proj = Path(a.project)
    src, dst = proj / "images", proj / "keyed"
    dst.mkdir(exist_ok=True)
    files = sorted(p for p in src.iterdir() if p.suffix.lower() in EXTS)
    if a.only:
        files = [src / f for f in a.only]
    else:
        files = [p for p in files if not any(p.name.startswith(s) for s in a.skip_prefix)]
    cuts = []
    for p in files:
        bgr = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if bgr is None:
            print("  cannot read", p)
            continue
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        rgba, key, found = key_image(rgb, a.soft, a.lo, a.hi)
        rgba, box = trim(rgba)
        out = dst / (p.stem + ".png")
        cv2.imwrite(str(out), cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
        cov = float((rgba[..., 3] > 128).mean())
        warn = "" if found else "   WARNING: no green border found - is this really on green?"
        print(f"  keyed {p.name:28s} key=rgb({int(key[0])},{int(key[1])},{int(key[2])}) "
              f"size={rgba.shape[1]}x{rgba.shape[0]} fill={cov:.0%}{warn}")
        cuts.append((p.stem, rgba))
    if cuts:
        preview(cuts, dst / "_preview.png")
        print(f"preview: {dst/'_preview.png'}")


if __name__ == "__main__":
    sys.exit(main())
