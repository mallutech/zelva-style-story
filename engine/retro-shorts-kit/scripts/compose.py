#!/usr/bin/env python3
"""Step 8 - multiplane 2.5D compositor + 1080x1920 render.

Builds every frame from shots.yaml:
  far  : background plate (moves least)          depth 0.0
  mid  : keyed characters with idle motion         depth ~0.5-0.7
  near : optional foreground props / word captions depth 0.9-1.0
The camera never stops: push / pull / pan / sweep / tilt / drift per shot, applied
to every plane scaled by its depth (parallax). Idle motion uses global time so a
character keeps breathing through a cut (motion continuity), animated "on twos"
(12 fps) for a hand-drawn cel feel. Finishes with warm grade, vignette and film grain,
then pipes frames to ffmpeg (H.264, yuv420p, AAC) with audio/mix.wav.

Usage:
  python scripts/compose.py projects/my_story                       # full render -> final.mp4
  python scripts/compose.py projects/my_story --preview             # 540x960, fast
  python scripts/compose.py projects/my_story --stills 0.5 4 9.2    # PNG frames to build/ for checking
  python scripts/compose.py projects/my_story --start 4 --end 8     # render a slice

See templates/shots.example.yaml for every option.
"""
import argparse
import math
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KIT  # noqa: E402
from timeline import load_project  # noqa: E402

# ------------------------------------------------------------------ easing / helpers
EASE = {
    "linear": lambda u: u,
    "inout": lambda u: u * u * (3 - 2 * u),
    "out": lambda u: 1 - (1 - u) ** 2,
    "in": lambda u: u * u,
}


def ease_out_back(u, k=1.6):
    u = min(max(u, 0.0), 1.0)
    return 1 + (k + 1) * (u - 1) ** 3 + k * (u - 1) ** 2


def hash01(*xs):
    h = 0
    for x in xs:
        h = (h * 1000003) ^ hash(str(x))
    return ((h & 0xFFFFFFFF) / 0xFFFFFFFF)


MOVES = {  # name -> (from {x,y,z}, to {x,y,z}); x,y = camera offset as fraction of width; z = zoom
    "push_in": ({"z": 1.0}, {"z": 1.0}),
    "pull_out": ({"z": 1.0}, {"z": 1.0}),
    "pan_left": ({}, {}),
    "pan_right": ({}, {}),
    "sweep_left": ({}, {}),
    "sweep_right": ({}, {}),
    "tilt_up": ({}, {}),
    "tilt_down": ({}, {}),
    "drift": ({}, {}),
    "static": ({}, {}),
}


def camera_keys(cam):
    """Return (from, to) dicts with x, y, z for a camera spec."""
    move = cam.get("move", "drift")
    a = float(cam.get("amount", {"push_in": 0.10, "pull_out": 0.10, "pan_left": 0.08, "pan_right": 0.08,
                                  "sweep_left": 0.20, "sweep_right": 0.20, "tilt_up": 0.06, "tilt_down": 0.06,
                                  "drift": 0.025, "static": 0.0}.get(move, 0.05)))
    f = {"x": 0.0, "y": 0.0, "z": 1.0}
    t = {"x": 0.0, "y": 0.0, "z": 1.0}
    if move == "push_in":
        t["z"] = 1 + a
    elif move == "pull_out":
        f["z"] = 1 + a
    elif move in ("pan_left", "sweep_left"):       # camera travels left -> world slides right
        f["x"], t["x"] = a / 2, -a / 2
        if move == "sweep_left":
            f["z"], t["z"] = 1.03, 1.06
    elif move in ("pan_right", "sweep_right"):
        f["x"], t["x"] = -a / 2, a / 2
        if move == "sweep_right":
            f["z"], t["z"] = 1.03, 1.06
    elif move == "tilt_up":
        f["y"], t["y"] = a / 2, -a / 2
    elif move == "tilt_down":
        f["y"], t["y"] = -a / 2, a / 2
    elif move == "drift":
        f["x"], t["x"] = -a / 2, a / 2
        t["z"] = 1 + a
    f.update(cam.get("from", {}))
    t.update(cam.get("to", {}))
    return f, t


# ------------------------------------------------------------------ image cache
class Images:
    def __init__(self, proj):
        self.proj = proj
        self.raw = {}

    def get(self, rel, target_h=None):
        p = (self.proj / rel) if not Path(rel).is_absolute() else Path(rel)
        key = str(p)
        if key not in self.raw:
            im = cv2.imread(key, cv2.IMREAD_UNCHANGED)
            if im is None:
                raise SystemExit(f"missing image: {p}")
            if im.ndim == 2:
                im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
            if im.shape[2] == 3:
                im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
            im = cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA)
            if im[..., 3].min() == 255:      # opaque plate: shave 1% to drop generator edge lines
                b = max(2, int(min(im.shape[:2]) * 0.01))
                im = np.ascontiguousarray(im[b:-b, b:-b])
            self.raw[key] = {"src": im}
        ent = self.raw[key]
        if target_h is None:
            return ent["src"]
        # pre-scale once per size bucket so warpAffine never downsamples hard (no aliasing)
        bucket = int(round(target_h / 32.0) * 32)
        if bucket not in ent:
            src = ent["src"]
            if bucket < src.shape[0]:
                s = bucket / src.shape[0]
                ent[bucket] = cv2.resize(src, (max(1, int(src.shape[1] * s)), bucket), interpolation=cv2.INTER_AREA)
            else:
                ent[bucket] = src
        return ent[bucket]


def blit(canvas, rgba, M, opaque=False):
    """Warp rgba by 2x3 affine M (source px -> canvas px) and alpha-blend into float canvas."""
    H, W = canvas.shape[:2]
    h, w = rgba.shape[:2]
    corners = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ M.T
    x0, y0 = np.floor(corners.min(0)).astype(int)
    x1, y1 = np.ceil(corners.max(0)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0:
        return
    M2 = M.copy()
    M2[0, 2] -= x0
    M2[1, 2] -= y0
    border = cv2.BORDER_REFLECT if opaque else cv2.BORDER_CONSTANT
    roi = cv2.warpAffine(rgba, M2, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=border, borderValue=(0, 0, 0, 0))
    region = canvas[y0:y1, x0:x1]
    if opaque:
        region[:] = roi[..., :3]
        return
    a = roi[..., 3:4].astype(np.float32) * (1 / 255.0)
    region *= 1 - a
    region += roi[..., :3].astype(np.float32) * a


def affine(scale_x, scale_y, rot_deg, src_anchor, dst_pt):
    """Matrix that scales/rotates about src_anchor (source px) and places it at dst_pt (canvas px)."""
    r = math.radians(rot_deg)
    c, s = math.cos(r), math.sin(r)
    A = np.array([[c * scale_x, -s * scale_y], [s * scale_x, c * scale_y]], np.float32)
    t = np.array(dst_pt, np.float32) - A @ np.array(src_anchor, np.float32)
    return np.hstack([A, t[:, None]])


# ------------------------------------------------------------------ captions
def find_font(path):
    cands = [path, KIT / "assets/fonts/Anton-Regular.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
             "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
             "C:/Windows/Fonts/impact.ttf", "/System/Library/Fonts/Supplemental/Impact.ttf",
             "/Library/Fonts/Arial Bold.ttf"]
    for c in cands:
        if c and Path(c).exists():
            return str(c)
    return None


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Captions:
    PUNCT_BREAK = (".", ",", "!", "?", ";", ":", "\u2014", "-")

    def __init__(self, words, opt, W, H, proj):
        self.opt = opt
        self.W, self.H = W, H
        f = opt.get("font")
        self.font_path = find_font(str(proj / f) if f and (proj / f).exists() else (str(KIT / f) if f else None))
        self.size = int(opt.get("size", 120) * W / 1080)
        self.stroke = int(opt.get("stroke", 11) * W / 1080)
        self.color = hex_rgb(opt.get("color", "#FFD400"))
        self.speaker_colors = {k: hex_rgb(v) for k, v in (opt.get("speaker_colors") or {}).items()}
        self.upper = opt.get("uppercase", True)
        self.mode = opt.get("mode", "build")          # build | chunk | word
        self.chunks = self._chunks(words, int(opt.get("max_words", 3)), float(opt.get("max_gap", 0.35)))

    def _chunks(self, words, maxw, maxgap):
        chunks, cur = [], []
        for i, w in enumerate(words):
            cur.append(w)
            nxt = words[i + 1] if i + 1 < len(words) else None
            brk = (len(cur) >= maxw or w["text"].rstrip().endswith(self.PUNCT_BREAK) or nxt is None
                   or nxt["start"] - w["end"] > maxgap or nxt["line"] != w["line"])
            if brk:
                chunks.append(cur)
                cur = []
        out = []
        for i, c in enumerate(chunks):
            start = c[0]["start"]
            end = c[-1]["end"] + 0.12
            if i + 1 < len(chunks) and chunks[i + 1][0]["start"] - end < 0.4:
                end = chunks[i + 1][0]["start"]
            out.append({"words": c, "start": start, "end": end})
        return out

    @lru_cache(maxsize=4096)
    def word_img(self, text, scale_q, color):
        size = max(8, int(self.size * scale_q / 100))
        font = ImageFont.truetype(self.font_path, size) if self.font_path else ImageFont.load_default()
        st = max(1, int(self.stroke * scale_q / 100))
        bbox = font.getbbox(text, stroke_width=st)
        w, h = bbox[2] - bbox[0] + st * 2 + 12, bbox[3] - bbox[1] + st * 2 + 16
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        org = (st + 6 - bbox[0], st + 6 - bbox[1])
        d.text((org[0] + st * 0.5, org[1] + st * 0.7), text, font=font, fill=(0, 0, 0, 150), stroke_width=st, stroke_fill=(0, 0, 0, 150))
        d.text(org, text, font=font, fill=color + (255,), stroke_width=st, stroke_fill=(10, 8, 6, 255))
        return np.array(im)

    def draw(self, canvas, t, cam_dx, cam_dy):
        ch = next((c for c in self.chunks if c["start"] <= t < c["end"]), None)
        if ch is None:
            return
        texts = [w["text"].upper() if self.upper else w["text"] for w in ch["words"]]
        color = self.speaker_colors.get(ch["words"][0]["speaker"], self.color)
        base = [self.word_img(tx, 100, color) for tx in texts]
        pad = 2 * max(1, self.stroke) + 12
        space = int(self.size * 0.20) - pad
        maxw = self.W * 0.86
        rows, row, rw = [], [], 0
        for i, im in enumerate(base):
            if row and rw + space + im.shape[1] > maxw:
                rows.append(row)
                row, rw = [], 0
            row.append(i)
            rw += im.shape[1] - pad + (space + pad if len(row) > 1 else 0)
        rows.append(row)
        line_h = int(self.size * 1.12)
        y_c = self.opt.get("y", 0.70) * self.H + cam_dy
        y0 = y_c - (len(rows) - 1) * line_h / 2
        for ri, row in enumerate(rows):
            total = sum(base[i].shape[1] for i in row) + space * (len(row) - 1)
            x = (self.W - total) / 2 + cam_dx
            y = y0 + ri * line_h
            for i in row:
                w = ch["words"][i]
                bw, bh = base[i].shape[1], base[i].shape[0]
                if self.mode == "build" and t < w["start"] - 0.02:
                    x += bw + space
                    continue
                if self.mode == "word" and not (w["start"] - 0.02 <= t < (ch["words"][i + 1]["start"] if i + 1 < len(ch["words"]) else ch["end"])):
                    x += bw + space
                    continue
                age = t - w["start"]
                pop = 1.0
                if self.opt.get("pop", True) and 0 <= age < 0.22:
                    pop = 1 + 0.16 * math.sin(math.pi * age / 0.22)
                im = self.word_img(texts[i], int(round(pop * 100 / 2) * 2), color)
                cx, cy = x + bw / 2, y
                M = np.array([[1, 0, cx - im.shape[1] / 2], [0, 1, cy - im.shape[0] / 2]], np.float32)
                blit(canvas, im, M)
                x += bw + space


# ------------------------------------------------------------------ renderer
class Renderer:
    def __init__(self, proj, cfg, words, W, H, fps):
        self.proj, self.cfg, self.words = proj, cfg, words
        self.W, self.H, self.fps = W, H, fps
        self.imgs = Images(proj)
        st = cfg.get("style") or {}
        self.style = st
        self.on_twos = st.get("on_twos", True)
        self.caps = Captions(words, cfg.get("captions") or {}, W, H, proj) if cfg.get("captions", {}) is not False else None
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 * 0.8 + ((yy - H / 2) / (H / 2)) ** 2)
        self.vig = (1 - float(st.get("vignette", 0.4)) * np.clip(r - 0.45, 0, 1) ** 1.6)[..., None].astype(np.float32)
        rng = np.random.default_rng(1)
        g = float(st.get("grain", 0.05)) * 255
        self.grain = [cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), 0.7 * W / 1080)[..., None] * g
                      for _ in range(6)] if g > 0 else None
        w = float(st.get("warmth", 0.06))
        self.tint = np.array([1 + w, 1 + w * 0.3, 1 - w], np.float32)
        self.speaking = [(x["start"], x["end"], x["speaker"]) for x in words]
        self.label = None
        if cfg.get("label"):   # small corner tag, e.g. "PIPELINE TEST"
            fp = find_font(None)
            font = ImageFont.truetype(fp, int(34 * W / 1080)) if fp else ImageFont.load_default()
            bb = font.getbbox(cfg["label"])
            im = Image.new("RGBA", (bb[2] + 36, bb[3] + 24), (0, 0, 0, 150))
            ImageDraw.Draw(im).text((18, 10), cfg["label"], font=font, fill=(255, 255, 255, 235))
            self.label = np.array(im)

    def speaker_active(self, name, t):
        return any(a - 0.05 <= t <= b + 0.05 and s == name for a, b, s in self.speaking)

    def cam_at(self, shot, t):
        f, to = camera_keys(shot.get("camera") or {})
        d = max(1e-3, shot["_end"] - shot["_start"])
        u = min(max((t - shot["_start"]) / d, 0), 1)
        u = EASE[(shot.get("camera") or {}).get("ease", "linear")](u)
        cam = {k: f[k] + (to[k] - f[k]) * u for k in ("x", "y", "z")}
        # impact shake
        shakes = shot.get("shake") or []
        shakes = shakes if isinstance(shakes, list) else [shakes]     # one shake or a list (e.g. each stamp hit)
        for sh in shakes:
            sh = sh if isinstance(sh, dict) else {"amp": float(sh)}
            age = t - shot["_start"] - float(sh.get("at", 0))
            if age >= 0:
                k = float(sh["amp"]) * math.exp(-age / float(sh.get("decay", 0.35)))
                q = int(t * 24)
                cam["x"] += k * (hash01(q, 1) - 0.5)
                cam["y"] += k * (hash01(q, 2) - 0.5)
        return cam

    def plane(self, cam, depth):
        """Per-plane offset (px) and zoom from the camera, by depth (0 far .. 1 near)."""
        p = 0.25 + 0.9 * depth
        zoom = 1 + (cam["z"] - 1) * (0.35 + 0.8 * depth)
        return -cam["x"] * self.W * p, -cam["y"] * self.W * p, zoom

    def draw_bg(self, canvas, shot, cam):
        rel = shot.get("bg")
        if not rel:
            canvas[:] = np.array(hex_rgb(shot.get("bg_color", "#2b2118")), np.float32)
            return
        depth = float(shot.get("bg_depth", 0.0))
        # coverage: big enough for the whole move of this shot + shake
        f, to = camera_keys(shot.get("camera") or {})
        p = 0.25 + 0.9 * depth
        maxx = max(abs(f["x"]), abs(to["x"])) * p + 0.02
        maxy = max(abs(f["y"]), abs(to["y"])) * p * self.W / self.H + 0.02
        src = self.imgs.get(rel)
        cover = max(self.W / src.shape[1] * (1 + 2 * maxx), self.H / src.shape[0] * (1 + 2 * maxy))
        cover *= float(shot.get("bg_zoom", 1.0))
        dx, dy, zoom = self.plane(cam, depth)
        s = cover * zoom
        img = self.imgs.get(rel, src.shape[0] * s)
        s_eff = s * src.shape[0] / img.shape[0]
        fx, fy = shot.get("bg_focus", [0.5, 0.5])          # which part of the plate sits at frame centre
        M = affine(s_eff, s_eff, 0, (fx * img.shape[1], fy * img.shape[0]),
                   (self.W / 2 + dx, self.H / 2 + dy))
        # never show the plate's edge: clamp so the scaled plate always covers the frame
        pw, ph = img.shape[1] * s_eff, img.shape[0] * s_eff
        M[0, 2] = min(0.0, max(self.W - pw, M[0, 2])) if pw >= self.W else (self.W - pw) / 2
        M[1, 2] = min(0.0, max(self.H - ph, M[1, 2])) if ph >= self.H else (self.H - ph) / 2
        blit(canvas, img, M, opaque=True)
        if shot.get("bg_dim") is not None:      # darken the plate (night, shadows)
            canvas *= float(shot["bg_dim"])

    def draw_layer(self, canvas, shot, L, cam, t, idx):
        depth = float(L.get("depth", 0.6))
        dx, dy, zoom = self.plane(cam, depth)
        lt = t - shot["_start"] - float(L.get("at", 0))    # `at`: layer appears this long after the cut
        if lt < 0 or (L.get("until") is not None and t - shot["_start"] >= float(L["until"])):
            return
        ti = math.floor(t * 12) / 12 if self.on_twos else t      # idle motion on twos
        name = L.get("image", "")
        ph = hash01(name) * 6.28
        idle = L.get("idle", ["breathe", "sway"])
        idle = [idle] if isinstance(idle, str) else (idle or [])
        amt = float(L.get("idle_amount", 1.0))
        sx = sy = 1.0
        rot = 0.0
        ox = oy = 0.0
        if "breathe" in idle:
            b = math.sin(2 * math.pi * ti / 3.4 + ph)
            sy *= 1 + 0.013 * amt * b
            sx *= 1 - 0.005 * amt * b
        if "sway" in idle:
            rot += 1.1 * amt * math.sin(2 * math.pi * ti / 4.6 + ph * 1.3)
        if "shift" in idle:   # weight shift: slow side-to-side with a hold at each end
            s_ = math.sin(2 * math.pi * ti / 6.0 + ph)
            ox += 0.010 * self.W * amt * math.copysign(abs(s_) ** 0.5, s_)
            rot += 0.6 * amt * s_
        if "bob" in idle:
            oy -= 0.005 * self.H * amt * abs(math.sin(2 * math.pi * ti / 1.1 + ph))
        if "tremble" in idle:
            q = int(t * 24)
            ox += 2.5 * amt * (hash01(name, q, 1) - 0.5) * self.W / 1080
            oy += 2.5 * amt * (hash01(name, q, 2) - 0.5) * self.W / 1080
        if L.get("speaker") and self.speaker_active(L["speaker"], t):
            oy -= 0.004 * self.H * abs(math.sin(2 * math.pi * ti * 2.2))
            sy *= 1.006
        # entrance
        enter = L.get("enter")
        if enter:
            u = ease_out_back(lt / float(L.get("enter_time", 0.4)))
            if enter == "rise":
                oy += (1 - u) * self.H * 0.35
            elif enter == "slide_left":
                ox += (1 - u) * self.W * 0.6
            elif enter == "slide_right":
                ox -= (1 - u) * self.W * 0.6
            elif enter == "pop":
                sx *= 0.8 + 0.2 * u
                sy *= 0.8 + 0.2 * u
        # travel across the shot (e.g. walking)
        mv = L.get("move")
        if mv:
            d = max(1e-3, shot["_end"] - shot["_start"])
            u = min(max(lt / max(1e-3, d - float(L.get("at", 0))), 0), 1)
            u = EASE[mv.get("ease", "linear")](u)
            ox += float(mv.get("dx", 0)) * self.W * u
            oy += float(mv.get("dy", 0)) * self.H * u
            if mv.get("scale") is not None:   # grow/shrink over the shot (approach / recede)
                g = 1 + (float(mv["scale"]) - 1) * u
                sx *= g
                sy *= g
            if mv.get("walk", False):
                oy -= 0.008 * self.H * abs(math.sin(2 * math.pi * ti * 1.8))
                rot += 1.5 * math.sin(2 * math.pi * ti * 1.8)
        src = self.imgs.get(name)
        target_h = float(L.get("h", 0.6)) * self.H
        base = target_h / src.shape[0]
        s = base * zoom
        img = self.imgs.get(name, src.shape[0] * s * max(sx, sy))
        k = src.shape[0] / img.shape[0]
        anchor = L.get("anchor", "bottom")
        ax, ay = {"bottom": (0.5, 1.0), "center": (0.5, 0.5), "top": (0.5, 0.0)}.get(anchor, (0.5, 1.0))
        x = float(L.get("x", 0.5)) * self.W
        y = float(L.get("y", 1.0)) * self.H
        # zoom pivots around frame centre
        x = self.W / 2 + (x - self.W / 2) * zoom + dx + ox
        y = self.H / 2 + (y - self.H / 2) * zoom + dy + oy
        flip = -1 if L.get("flip") else 1
        M = affine(s * k * sx * flip, s * k * sy, rot, (ax * img.shape[1], ay * img.shape[0]), (x, y))
        if L.get("shadow", True) and anchor == "bottom":
            sh = canvas[int(min(self.H - 1, max(0, y - 0.012 * self.H))):int(min(self.H, y + 0.012 * self.H)),
                        int(max(0, x - target_h * 0.18)):int(min(self.W, x + target_h * 0.18))]
            if sh.size:
                hh, ww = sh.shape[:2]
                yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
                e = np.clip(1 - (((xx - ww / 2) / (ww / 2 + 1)) ** 2 + ((yy - hh / 2) / (hh / 2 + 1)) ** 2), 0, 1)
                sh *= (1 - 0.35 * e)[..., None]
        op, dim = float(L.get("opacity", 1.0)), float(L.get("dim", 1.0))
        if op < 1.0 or dim != 1.0:     # `opacity` (ghosts) and `dim` (figures in shadow)
            img = img.astype(np.float32)
            img[..., :3] *= dim
            img[..., 3] *= op
            img = np.clip(img, 0, 255).astype(np.uint8)
        blit(canvas, img, M)

    def shot_at(self, t):
        for s in self.cfg["shots"]:
            if s["_start"] <= t < s["_end"]:
                return s
        return self.cfg["shots"][-1]

    def frame(self, t, fi):
        shot = self.shot_at(t)
        cam = self.cam_at(shot, t)
        canvas = np.empty((self.H, self.W, 3), np.float32)
        self.draw_bg(canvas, shot, cam)
        for i, L in enumerate(sorted(shot.get("layers") or [], key=lambda l: float(l.get("depth", 0.6)))):
            if L.get("depth", 0.6) <= 0.95:
                self.draw_layer(canvas, shot, L, cam, t, i)
        # grade (planes only; captions stay clean)
        canvas *= self.tint
        if self.style.get("contrast", 1.06) != 1:
            c = float(self.style.get("contrast", 1.06))
            canvas -= 128
            canvas *= c
            canvas += 128
        for i, L in enumerate(shot.get("layers") or []):     # near plane (foreground props) after grade
            if float(L.get("depth", 0.6)) > 0.95:
                self.draw_layer(canvas, shot, L, cam, t, i)
        canvas *= self.vig
        # transitions
        tr = shot.get("transition_in", "cut")
        age = t - shot["_start"]
        if tr == "flash" and age < 0.25:
            canvas += (255 - canvas) * (1 - age / 0.25) ** 2
        elif tr == "dip" and age < 0.35:
            canvas *= (age / 0.35)
        nxt = self.next_shot(shot)
        if nxt is not None and nxt.get("transition_in") == "dip" and shot["_end"] - t < 0.3:
            canvas *= (shot["_end"] - t) / 0.3
        whip = 0.0
        if tr == "whip" and age < 0.16:
            whip = 1 - age / 0.16
        if nxt is not None and nxt.get("transition_in") == "whip" and shot["_end"] - t < 0.16:
            whip = 1 - (shot["_end"] - t) / 0.16
        if whip > 0:
            k = int(1 + whip * 0.12 * self.W) | 1
            canvas = cv2.blur(canvas, (k, 1))
        if self.grain is not None:
            canvas += self.grain[(int(t * 12)) % len(self.grain)]
        if self.caps is not None:
            dx, dy, _ = self.plane(cam, float((self.cfg.get("captions") or {}).get("depth", 0.15)))
            self.caps.draw(canvas, t, dx, dy)
        if self.label is not None:
            blit(canvas, self.label, np.array([[1, 0, 0.04 * self.W], [0, 1, 0.035 * self.H]], np.float32))
        if t > self.cfg["_total"] - float(self.cfg.get("fade_out", 0.6)):
            canvas *= max(0.0, (self.cfg["_total"] - t) / float(self.cfg.get("fade_out", 0.6)))
        return np.clip(canvas, 0, 255).astype(np.uint8)

    def next_shot(self, shot):
        sh = self.cfg["shots"]
        i = sh.index(shot)
        return sh[i + 1] if i + 1 < len(sh) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--out", default=None)
    ap.add_argument("--preview", action="store_true", help="half resolution, faster x264")
    ap.add_argument("--stills", nargs="*", type=float, help="write PNGs at these times instead of a video")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--crf", type=int, default=20)
    ap.add_argument("--maxrate", default="12M", help="bitrate cap; film grain otherwise bloats the file")
    a = ap.parse_args()
    proj = Path(a.project)
    cfg, words = load_project(proj)
    W, H = cfg.get("size", [1080, 1920])
    if a.preview:
        W, H = W // 2, H // 2
    fps = int(cfg.get("fps", 30))
    R = Renderer(proj, cfg, words, W, H, fps)
    build = proj / "build"
    build.mkdir(exist_ok=True)
    if a.stills is not None:
        for t in a.stills:
            p = build / f"still_{t:06.2f}.png"
            Image.fromarray(R.frame(t, int(t * fps))).save(p)
            print("  still", p)
        return
    end = a.end if a.end is not None else cfg["_total"]
    nframes = int(round((end - a.start) * fps))
    out = Path(a.out) if a.out else proj / ("preview.mp4" if a.preview else "final.mp4")
    audio = proj / cfg.get("audio", "audio/mix.wav")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if audio.exists():
        cmd += ["-ss", f"{a.start:.3f}", "-t", f"{end - a.start:.3f}", "-i", str(audio), "-c:a", "aac", "-b:a", "192k"]
    else:
        print("  (no audio/mix.wav - rendering silent; run mix_audio.py first)")
    cmd += ["-c:v", "libx264", "-preset", "veryfast" if a.preview else "medium", "-crf", str(a.crf),
            "-maxrate", a.maxrate, "-bufsize", "24M",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    import time
    t0 = time.time()
    for i in range(nframes):
        t = a.start + i / fps
        ff.stdin.write(R.frame(t, i).tobytes())
        if i % (fps * 2) == 0:
            el = time.time() - t0
            print(f"  frame {i}/{nframes}  {el:.0f}s elapsed", flush=True)
    ff.stdin.close()
    ff.wait()
    print(f"rendered {out}  ({nframes} frames, {W}x{H}@{fps}, {time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
