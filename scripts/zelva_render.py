#!/usr/bin/env python3
"""Zelva-style renderer: the retro kit's multiplane compositor (compose.py) plus the Zelva camera grammar.

  uv run --with numpy --with opencv-python-headless --with pillow --with pyyaml --with scipy python \
      skills/zelva_style_story/scripts/zelva_render.py <project> [--preview] [--stills 0.5 3.2 ...] [--start s --end s]

Adds to every shots.yaml option of the kit (bg, bg_focus, bg_zoom, layers, idle, shake, transition_in, sfx, ...):
  camera: {path: [[0, {z: 1.0, x: 0, y: 0, r: 0}], [0.7, {z: 1.08, x: 0.02, r: -1}], ...]}
          pinned camera keys (seconds from the shot start, about every 0.7 s). x/y = camera offset as a fraction of the
          frame width, z = zoom, r = roll in degrees. A smooth spline runs through the keys, so the camera never stops.
          The kit's {move: push_in, amount: 0.1} still works too.
  bg_blur: 6            depth of field: blur the plate (px sigma at 1080 wide) so the crisp figures pop (close shots)
  layers[].blur: 18     a soft out-of-focus layer: foreground objects passing the lens (use depth 1.2-1.6)
  layers[].poses: [[0.8, {image: images/c02_b.png}], [1.5, {h: 0.9}]]   pose pins: swap image/params at shot seconds
  wash: {color: "#ff8a3d", amount: 0.25}   one dominant colour of light per shot
  transition_in: whip + whip_dir: 1|-1     a real whip pan: both shots slide and smear in that direction
  clip: clips/s05.mp4 (+ clip_map: [[0, 0.0], [2.1, 4.8]])  optional video-tool clip as the plate, retimed so the
          clip second lands on the shot second (piecewise linear); default stretches the whole clip over the shot.
Output: <project>/final.mp4 (or preview.mp4 / build/still_*.png), audio from audio/mix.wav (run zelva.py mix first).
"""
import math
import os
import sys
from pathlib import Path

import cv2
import numpy as np

KIT = Path(os.environ.get("ZELVA_KIT") or (Path(__file__).resolve().parent.parent / "engine" / "retro-shorts-kit"))
sys.path.insert(0, str(KIT / "scripts"))
import compose as C  # noqa: E402

_orig_keys = C.camera_keys


def camera_keys(cam):
    """Coverage for path cameras: the kit only reads |x|, |y| maxima from this to size the plate."""
    path = (cam or {}).get("path")
    if not path:
        return _orig_keys(cam)
    xs = [abs(float(k[1].get("x", 0))) for k in path]
    ys = [abs(float(k[1].get("y", 0))) for k in path]
    zs = [float(k[1].get("z", 1)) for k in path]
    return {"x": max(xs), "y": max(ys), "z": zs[0]}, {"x": max(xs), "y": max(ys), "z": zs[-1]}


C.camera_keys = camera_keys


def spline(path, u):
    """Cubic Hermite through keys [[t, {x,y,z,r}], ...] with Catmull-Rom tangents (continuous velocity)."""
    ts = [float(k[0]) for k in path]
    out = {}
    for ch, dflt in (("x", 0.0), ("y", 0.0), ("z", 1.0), ("r", 0.0)):
        vs = []
        for k in path:   # a key that omits a channel holds the previous value
            vs.append(float(k[1].get(ch, vs[-1] if vs else dflt)))
        if len(ts) == 1:
            out[ch] = vs[0]
            continue
        if u <= ts[0]:
            v = vs[0] + (vs[1] - vs[0]) / max(1e-3, ts[1] - ts[0]) * (u - ts[0])
        elif u >= ts[-1]:
            v = vs[-1] + (vs[-1] - vs[-2]) / max(1e-3, ts[-1] - ts[-2]) * (u - ts[-1])
        else:
            i = max(j for j in range(len(ts) - 1) if ts[j] <= u)
            t0, t1, p0, p1 = ts[i], ts[i + 1], vs[i], vs[i + 1]
            h = t1 - t0
            m0 = (vs[i + 1] - vs[i - 1]) / (ts[i + 1] - ts[i - 1]) if i > 0 else (p1 - p0) / h
            m1 = (vs[i + 2] - vs[i]) / (ts[i + 2] - ts[i]) if i + 2 < len(ts) else (p1 - p0) / h
            s = (u - t0) / h
            v = ((2 * s ** 3 - 3 * s ** 2 + 1) * p0 + (s ** 3 - 2 * s ** 2 + s) * h * m0 +
                 (-2 * s ** 3 + 3 * s ** 2) * p1 + (s ** 3 - s ** 2) * h * m1)
        out[ch] = v
    return out


def blurred(proj, rel, sigma):
    """Pre-blur an image once (premultiplied alpha, so no dark fringes) and cache it in build/cache."""
    src = proj / rel
    out = proj / "build" / "cache" / f"{Path(rel).stem}_b{sigma:g}.png"
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        out.parent.mkdir(parents=True, exist_ok=True)
        im = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
        if im.ndim == 2 or im.shape[2] == 3:
            im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA if im.ndim == 2 else cv2.COLOR_BGR2BGRA)
        s = float(sigma) * im.shape[1] / 1080
        f = im.astype(np.float32)
        a = f[..., 3:4] / 255.0
        f[..., :3] *= a
        f = cv2.GaussianBlur(f, (0, 0), s)
        a2 = np.maximum(f[..., 3:4] / 255.0, 1e-4)
        f[..., :3] /= a2
        cv2.imwrite(str(out), np.clip(f, 0, 255).astype(np.uint8))
    return str(out.relative_to(proj))


def prepare(proj, cfg):
    for s in cfg["shots"]:
        if s.get("bg") and s.get("bg_blur"):
            s["bg"] = blurred(proj, s["bg"], float(s["bg_blur"]))
        layers = []
        for L in s.get("layers") or []:
            poses = L.pop("poses", None)
            if not poses:
                layers.append(L)
                continue
            seq = [[float(L.get("at", 0)), {}]] + [[float(t), dict(p)] for t, p in poses]
            for i, (t, p) in enumerate(seq):
                M = dict(L, **p)
                M["at"] = t
                if i + 1 < len(seq):
                    M["until"] = seq[i + 1][0]
                elif L.get("until") is not None:
                    M["until"] = L["until"]
                if i:
                    M.pop("enter", None)
                layers.append(M)
        for L in layers:
            if L.get("blur"):
                L["image"] = blurred(proj, L["image"], float(L["blur"]))
        s["layers"] = layers
    return cfg


class ZelvaRenderer(C.Renderer):
    def __init__(self, proj, cfg, words, W, H, fps):
        super().__init__(proj, cfg, words, W, H, fps)
        self.clips = {}

    def cam_at(self, shot, t):
        cam_cfg = shot.get("camera") or {}
        if not cam_cfg.get("path"):
            cam = super().cam_at(shot, t)
            cam["r"] = float(cam_cfg.get("roll", 0.0))
            return cam
        cam = spline(cam_cfg["path"], t - shot["_start"])
        shakes = shot.get("shake") or []
        for sh in (shakes if isinstance(shakes, list) else [shakes]):
            sh = sh if isinstance(sh, dict) else {"amp": float(sh)}
            age = t - shot["_start"] - float(sh.get("at", 0))
            if age >= 0:
                k = float(sh["amp"]) * math.exp(-age / float(sh.get("decay", 0.35)))
                q = int(t * 24)
                cam["x"] += k * (C.hash01(q, 1) - 0.5)
                cam["y"] += k * (C.hash01(q, 2) - 0.5)
        return cam

    def clip_frame(self, shot, t):
        rel = shot["clip"]
        if rel not in self.clips:
            cap = cv2.VideoCapture(str(self.proj / rel))
            fps = cap.get(cv2.CAP_PROP_FPS) or 24
            fr = []
            while True:
                ok, f = cap.read()
                if not ok:
                    break
                fr.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGBA))
            if not fr:
                raise SystemExit(f"clip has no frames: {rel}")
            self.clips[rel] = (fr, fps)
        fr, fps = self.clips[rel]
        u = t - shot["_start"]
        mp = shot.get("clip_map") or [[0, 0.0], [shot["_end"] - shot["_start"], (len(fr) - 1) / fps]]
        mp = np.array(mp, np.float64)
        c = float(np.interp(u, mp[:, 0], mp[:, 1]))
        return fr[int(min(len(fr) - 1, max(0, round(c * fps))))]

    def draw_bg(self, canvas, shot, cam):
        if not shot.get("clip"):
            return super().draw_bg(canvas, shot, cam)
        key = "__clip__"
        self.imgs.raw[str(self.proj / key)] = {"src": self.clip_frame(shot, self._t)}
        s2 = dict(shot, bg=key)
        s2.pop("bg_dim", None)
        super().draw_bg(canvas, s2, cam)
        if shot.get("bg_dim") is not None:
            canvas *= float(shot["bg_dim"])

    def frame(self, t, fi):
        self._t = t
        W, H = self.W, self.H
        shot = self.shot_at(t)
        cam = self.cam_at(shot, t)
        canvas = np.empty((H, W, 3), np.float32)
        self.draw_bg(canvas, shot, cam)
        layers = shot.get("layers") or []
        for i, L in enumerate(sorted(layers, key=lambda l: float(l.get("depth", 0.6)))):
            if float(L.get("depth", 0.6)) <= 0.95:
                self.draw_layer(canvas, shot, L, cam, t, i)
        wash = shot.get("wash")
        if wash:   # one dominant colour of light: multiply toward the colour, lift the shadows a touch into it
            col = np.array(C.hex_rgb(wash.get("color", "#ff9a3c")), np.float32) / 255.0
            a = float(wash.get("amount", 0.25))
            canvas *= (1 - a) + a * col * 1.25
            canvas += a * 18 * col
        canvas *= self.tint
        c = float(self.style.get("contrast", 1.06))
        if c != 1:
            canvas -= 128
            canvas *= c
            canvas += 128
        for i, L in enumerate(sorted(layers, key=lambda l: float(l.get("depth", 0.6)))):
            if float(L.get("depth", 0.6)) > 0.95:   # near-lens foreground (often blurred and dimmed)
                self.draw_layer(canvas, shot, L, cam, t, i)
        r = float(cam.get("r", 0.0))
        if abs(r) > 0.01:   # roll: rotate the planes, zoomed just enough that no edge shows
            th = math.radians(abs(r))
            sc = math.cos(th) + math.sin(th) * max(H / W, W / H)
            M = cv2.getRotationMatrix2D((W / 2, H / 2), r, sc)
            canvas = cv2.warpAffine(canvas, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        canvas *= self.vig
        tr = shot.get("transition_in", "cut")
        age = t - shot["_start"]
        nxt = self.next_shot(shot)
        if tr == "flash" and age < 0.25:
            canvas += (255 - canvas) * (1 - age / 0.25) ** 2
        elif tr == "dip" and age < 0.35:
            canvas *= age / 0.35
        if nxt is not None and nxt.get("transition_in") == "dip" and shot["_end"] - t < 0.3:
            canvas *= (shot["_end"] - t) / 0.3
        wt = float(self.cfg.get("whip_time", 0.18))
        whip, shift = 0.0, 0.0
        if tr == "whip" and age < wt:
            whip = 1 - age / wt
            shift = float(shot.get("whip_dir", 1)) * whip ** 2 * 0.30 * W
        if nxt is not None and nxt.get("transition_in") == "whip" and shot["_end"] - t < wt:
            whip = 1 - (shot["_end"] - t) / wt
            shift = -float(nxt.get("whip_dir", 1)) * whip ** 2 * 0.30 * W
        if whip > 0:
            canvas = cv2.warpAffine(canvas, np.float32([[1, 0, shift], [0, 1, 0]]), (W, H), borderMode=cv2.BORDER_REPLICATE)
            k = int(1 + whip * 0.20 * W) | 1
            canvas = cv2.blur(canvas, (k, 1))
        # glitch transition (added 10 Dec 2026): RGB split + torn horizontal slices for 0.35 s in, 0.12 s out
        g = 0.0
        if tr == "glitch" and age < 0.35:
            g = 1 - age / 0.35
        if nxt is not None and nxt.get("transition_in") == "glitch" and shot["_end"] - t < 0.12:
            g = max(g, 1 - (shot["_end"] - t) / 0.12)
        if g > 0:
            rg = np.random.default_rng(int(t * 30) + 17)
            out = canvas.copy()
            y = 0
            while y < H:
                hgt = int(rg.integers(H // 60, H // 12))
                if rg.uniform() < 0.55:
                    out[y:y + hgt] = np.roll(canvas[y:y + hgt], int(rg.uniform(-1, 1) * g * 0.12 * W), axis=1)
                y += hgt
            sh = int(g * 0.025 * W) + 1
            out[..., 0] = np.roll(out[..., 0], sh, axis=1)
            out[..., 2] = np.roll(out[..., 2], -sh, axis=1)
            if rg.uniform() < 0.35 * g:
                out = out * 0.35 + np.array([255, 30, 40], np.float32) * 0.25 * g
            canvas = out
        if self.grain is not None:
            canvas += self.grain[int(t * 12) % len(self.grain)]
        if self.caps is not None:
            dx, dy, _ = self.plane(cam, float((self.cfg.get("captions") or {}).get("depth", 0.15)))
            self.caps.draw(canvas, t, dx, dy)
        if self.label is not None:
            C.blit(canvas, self.label, np.array([[1, 0, 0.04 * W], [0, 1, 0.035 * H]], np.float32))
        fo = float(self.cfg.get("fade_out", 0.6))
        if t > self.cfg["_total"] - fo:
            canvas *= max(0.0, (self.cfg["_total"] - t) / fo)
        return np.clip(canvas, 0, 255).astype(np.uint8)


_orig_load = C.load_project


def load_project(proj):
    cfg, words = _orig_load(proj)
    return prepare(Path(proj), cfg), words


C.load_project = load_project
C.Renderer = ZelvaRenderer

if __name__ == "__main__":
    C.main()
