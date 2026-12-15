# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Ink and halftone rendering. EXR input is scene-linear premultiplied RGBA.
The optical/ink stages run in display RGB, on a 0–255 working scale."""

from functools import lru_cache

import cv2 as cv
import numpy as np
import OpenEXR

cv.setNumThreads(2)


def rgb(*v):
    return np.array(v, dtype="f")


def clamp(x):
    return np.clip(x, 0.0, 1.0)


def byte(x):
    return np.clip(x + 0.5, 0, 255).astype("uint8")


def col(x):
    return x[..., None]


def mix(a, b, t):
    return a + (b - a) * col(t)


def mono(c):
    return cv.cvtColor(c, cv.COLOR_RGB2GRAY)


def blur(img, s=1.0):
    return cv.GaussianBlur(img, (0, 0), s)


def unit(x, a, b):
    return clamp((x - a) / (b - a))


def smooth(x, a=0.0, b=1.0):
    x = unit(x, a, b)
    return (3.0 - 2.0 * x) * x * x


def glow(a, w, r):
    small = cv.resize(a, (max(w // 8, 64), max(int(w * 9 / 128), 36)), interpolation=cv.INTER_AREA)
    return cv.resize(blur(small, r * w / 15360), (w, int(w * 9 / 16)), interpolation=cv.INTER_LINEAR)


@lru_cache(maxsize=6)
def grid(w):
    h = w * 9 // 16
    return np.meshgrid(np.arange(w, dtype="f") + 0.5, np.arange(h, dtype="f") + 0.5)


@lru_cache(maxsize=6)
def canvas(w, seed):
    rng = np.random.default_rng(seed)
    h = w * 9 // 16

    def tex(x, y):
        return cv.resize(rng.standard_normal((y, x), dtype="f"), (w, h), interpolation=cv.INTER_CUBIC)

    a, b = grid(w)
    # Pencil broken by paper tooth, detuned spacing. Kept registered between frames.
    paper = tex(116, 76) + tex(321, 188) * 0.67 + tex(652, 350) * 0.32
    pen = clamp(0.92 + tex(315, 178) * 0.08 + tex(611, 333) * 0.083)
    xx = (a * 0.83 + b * 0.58) * (1920 / w)
    lines = smooth(np.sin(xx * 0.924 + 0.31 * paper + 0.52 * tex(22, 34)), 0.52, 0.94) * pen
    lines += 0.59 * unit(np.sin((a * 0.91 + b * 0.55) * (0.45 * 1920 / w) + 0.23 * paper), 0.84, 1.0)
    grain = tex(1550, 789)
    return paper, pen, lines, grain


def read(path):
    image = OpenEXR.File(str(path))
    layers = image.channels()
    rgba = layers["ViewLayer.Combined"].pixels.astype("f", copy=False)
    h, w = rgba.shape[:2]
    if w * 9 != h * 16 or w < 64:
        raise ValueError("Use a 16:9 multilayer EXR at least 64 pixels wide")
    alpha = clamp(rgba[:, :, 3])
    c = rgba[:, :, :3] / col(np.maximum(alpha, 0.0001))
    c = np.power(np.maximum(c, 0), 0.454545) * 255.0
    c = np.minimum(c, 254.0 + np.maximum(c - 254.0, 0) * 0.28)
    z = layers["ViewLayer.Depth.Z"].pixels.astype("f", copy=False)
    n = [layers["ViewLayer.Normal." + k].pixels.astype("f", copy=False) for k in "XYZ"]
    return c, alpha, z, n


def cast(deck, z, ns):
    # Screen-space ray march along the Eevee sun, in metres.
    # Only visible intersections are used, with a normal-dependent bias.
    h, w = deck.shape
    x, y = grid(w)
    x0, y0, x1, y1 = cv.boundingRect(np.uint8(deck > 0.002))
    if x1 == 0:
        return deck * 0
    b = np.s_[y0 : y0 + y1, x0 : x0 + x1]
    src = np.where(deck > 0.85, z, np.float32(500))
    d = src[b]
    u, v = x[b] - w / 2, y[b] - h / 2
    o = np.zeros_like(d)
    ray = (0.385, 0.74, 0.556)
    facing = ns[0][b] * ray[0] + ns[1][b] * ray[1] + ns[2][b] * ray[2]
    fx = ray[0] * (w * 55 / 36) + u * ray[2]
    fy = -ray[1] * (w * 55 / 36) + v * ray[2]
    for length in (
        0.004,
        0.008,
        0.014,
        0.021,
        0.029,
        0.038,
        0.048,
        0.059,
        0.071,
        0.084,
        0.098,
        0.115,
        0.134,
        0.156,
        0.18,
    ):
        t = length / (d - length * ray[2])
        hit = cv.remap(
            src,
            x[b] - 0.5 + fx * t,
            y[b] - 0.5 + fy * t,
            cv.INTER_NEAREST,
            borderMode=cv.BORDER_CONSTANT,
            borderValue=500,
        )
        dist = d - ray[2] * length - hit
        np.maximum(o, unit(dist, 0.0019, 0.007) * unit(dist, 0.075, 0.041), out=o)
    out = np.zeros_like(deck)
    out[b] = o * unit(facing, 0.095, 0.39) * deck[b]
    return blur(out, 0.93)


def lines(alpha, z, n, c, close_up, far, w, cfg):
    # Three distinct line sources: distance breaks, normal turns and local value.
    # Normal is split across X,Y,Z channels in both engines.
    scale = w / 1920.0
    dep = np.minimum(z, np.float32(3000.0 if not close_up else 5.0))
    a = cv.dilate(alpha, None)
    contour = clamp(a - cv.erode(alpha, None))
    dz = (cv.dilate(dep, None) - cv.erode(dep, None)) / np.maximum(dep, 0.05)
    crease = unit(dz, 0.003 if close_up else 0.009, 0.013 if close_up else 0.042)
    dn = sum((cv.dilate(v, None) - cv.erode(v, None)) ** 2 for v in n)
    crease = np.maximum(crease, smooth(dn, 0.21, 1.33))
    luma = mono(c)
    local = cv.dilate(luma, None) - cv.erode(luma, None)
    k = unit(local, 26, 108)
    paper, pen, _, _ = canvas(w, cfg["seed"])
    if close_up:
        inking = np.maximum(0.84 * crease, 0.49 * k)
        wt = max(0.65, scale)
        outline = contour * 0.99
    else:
        inking = np.maximum(0.49 * crease, 0.34 * k)
        wt = 0.54 if far else 0.77
        outline = contour * (0.37 if far else 0.67)
    line = blur(np.maximum(inking * wt, outline), 0.55)
    return clamp(line * pen * cfg["ink"]), a


def draw_asset(path, close_up, far, cfg):
    c, a, z, n = read(path)
    w = a.shape[1]
    paper, pen, hatch, tooth = canvas(w, cfg["seed"])
    lum = mono(c)
    ink, outer = lines(a, z, n, c, close_up, far, w, cfg)
    if close_up:
        shadow = cast(a, z, n)
        c *= 1.0 - col(shadow) * rgb(0.51, 0.44, 0.31)
        c += col(shadow) * rgb(-2.0, 1.0, 8.0)
        c = (c - 67.0) * 1.07 + 65.0
        t = mono(c)
        # A stepped response on hardware keeps semitones in the painted deck
        value = (
            12
            + 26 * smooth(t, 15, 38)
            + 41 * smooth(t, 45, 72)
            + 45 * smooth(t, 88, 119)
            + 47 * smooth(t, 136, 169)
            + 47 * smooth(t, 184, 206)
            + 31 * smooth(t, 228, 249)
        )
        c += col((value - t) * cfg["shade_steps"] * 0.52)
        hmask = clamp(shadow * 0.88 + unit(t, 162, 65) * unit(t, 17, 83) * 0.42)
        c -= col(hmask * hatch * cfg["hatching"]) * rgb(26, 24, 21)
        # Light bevel at the silhouette
        c += col(unit(outer - cv.erode(a, None), 0.1, 0.9) * unit(t, 89, 30)) * rgb(29.0, 36.0, 49.0)
        c += col(paper * 1.1 + tooth * 1.5) * cfg["paper"]
        alpha = clamp(a + (outer - a) * ink * 0.99)
        c = mix(c, rgb(14, 17, 28), ink)
    else:
        # Blue steel in shade, aged bone lacquer in the sun
        c = (c - 67.0) * 1.13 + 57.0
        c *= rgb(1.02, 1.048, 1.108)
        q = mono(c)
        # quantized value with a continuous shoulder for sunlit ceramic
        target = (
            11
            + 22 * smooth(q, 16, 29)
            + 25 * smooth(q, 38, 58)
            + 39 * smooth(q, 68, 91)
            + 43 * smooth(q, 107, 140)
            + 44 * smooth(q, 149, 173)
            + 39 * smooth(q, 189, 206)
            + 29 * smooth(q, 221, 248)
        )
        strength = cfg["shade_steps"] * (0.83 if not far else 0.61)
        c += col((target - q) * strength)
        c += col(smooth(q, 94, 230)) * rgb(9, 1, -16)
        c += col(unit(q, 90, 28)) * rgb(-2, 1, 5)
        # keep narrow red lights and stencils separate from the contour ink
        red = unit(c[:, :, 0] - c[:, :, 1], 4, 50) * unit(lum, 9, 37)
        c += col(red) * rgb(34, 2, 1)
        ink *= 1.0 - red * 0.85
        graphite = (unit(q, 38, 85) * unit(q, 165, 99)) * (0.33 + 0.67 * unit(paper, -0.9, 1.2))
        c -= col(hatch * graphite * cfg["hatching"] * (0.42 if far else 1.0)) * rgb(21, 20, 19)
        c += col(paper * 1.82 + tooth * 1.4) * cfg["paper"]
        alpha = a
        c = mix(c, rgb(9.0, 15.0, 25.0), ink)
        # small, warm lamp halation from actual luminous materials
        lamp = clamp((np.max(c, axis=2) - 262) / 54) * a
        c += col(blur(lamp, 2.8)) * rgb(39, 26, 14)
    return np.maximum(c, 0), alpha, ink


def finish(c, f, cfg):
    h, w = c.shape[:2]
    x, y = grid(w)
    # optical diffusion, then modest registration drift and fine-grained stock
    lum = mono(c)
    a = unit(lum, 175, 253)
    c += col(glow(a, w, 22)) * rgb(22.0, 17.0, 11.0) * cfg["glow"]
    c += col(glow(a, w, 79)) * rgb(6.0, 9.0, 13.0) * cfg["glow"]
    c *= col(1.0 - 0.125 * ((x / w - 0.5) ** 2 * 1.9 + (y / h - 0.5) ** 2))
    paper, _, _, _ = canvas(w, cfg["seed"])
    rng = np.random.default_rng(f // 2 + cfg["seed"])
    dx, dy = cv.split(rng.standard_normal((h // 14, w // 14, 2), dtype="f"))
    jitter = 0.33 * w / 1920 * cfg["paper"]
    u = x - 0.5 + jitter * (cv.resize(dx, (w, h), interpolation=cv.INTER_CUBIC) + paper * 0.33)
    v = y - 0.5 + jitter * (cv.resize(dy, (w, h), interpolation=cv.INTER_CUBIC) + paper * 0.23)
    channels = cv.split(c)
    c = cv.merge(
        [
            cv.remap(
                channel,
                u + (j - 1) * 0.35 * (x / w - 0.5) * 2,
                v,
                cv.INTER_LINEAR,
                borderMode=cv.BORDER_REPLICATE,
            )
            for j, channel in enumerate(channels)
        ]
    )
    noise = np.random.default_rng(cfg["seed"] * 17 + f).standard_normal((h, w), dtype="f") * 2.3
    c += col((noise + paper * 0.62) * cfg["grain"] * (0.5 + 0.55 * unit(lum, 10, 100)))
    return byte(c)


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Ink one multilayer EXR and write an RGBA PNG.")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile", choices=("near", "medium", "far"), default="medium")
    parser.add_argument("--seed", type=int, default=37531)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".png":
        parser.error("The output must be a PNG file")
    cfg = dict(seed=args.seed, ink=1.0, shade_steps=0.72, hatching=0.85,
               paper=0.8, glow=1.0, grain=0.85)
    color, alpha, _ = draw_asset(args.input, args.profile == "near", args.profile == "far", cfg)
    rgba = np.dstack((finish(color, 1, cfg), byte(alpha * 255)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not cv.imwrite(str(args.output), cv.cvtColor(rgba, cv.COLOR_RGBA2BGRA)):
        raise OSError(f"Cannot write {args.output}")
