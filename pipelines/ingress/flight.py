# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Optical path and lens timing for the five second shot. Layout space is in mm."""

from math import sqrt, sin, pi

FPS = 24
COUNT = 120
RADIUS = 0.334


def smooth(a, b, t):
    f = max(0.0, min(1.0, (t - a) / (b - a)))
    return f * f * (3.0 - 2.0 * f)


def hermite(table, x):
    # Smooth shape preserving cubic Hermite interpolation on irregular frame numbers
    if x <= table[0][0]:
        return table[0][1]
    if x >= table[-1][0]:
        return table[-1][1]

    def d(j):
        p, q = table[j], table[j + 1]
        return (q[1] - p[1]) / (q[0] - p[0])

    def deriv(j):
        if j <= 0:
            return d(0)
        if j >= len(table) - 1:
            return d(len(table) - 2)
        v, w = d(j - 1), d(j)
        return 0 if v * w <= 0 else 2 * v * w / (v + w)

    j = next(k for k in range(len(table) - 1) if x < table[k + 1][0])
    (a, ya), (b, yb) = table[j : j + 2]
    t = (x - a) / (b - a)
    return (
        ya
        + (yb - ya) * t * t * (3 - 2 * t)
        + (b - a) * t * (1 - t) * ((1 - t) * deriv(j) - t * deriv(j + 1))
    )


def mm(x, y, z):
    return ((x - 320) * 0.001, (360 - y) * 0.001, z * 0.001)


def unit(v):
    k = sqrt(sum(x * x for x in v))
    return tuple(x / k for x in v)


def plan(frame):
    # Work backwards from a desired specular contact on the actual ellipsoid.
    # A stationary orthographic camera looks down the Z axis even when trucking.
    f = frame
    progress = max(0.0, min(1.0, (f - 1) / 111.0))
    x = 510.45 - 20 * progress - 43 * progress**2.27
    y = 169 + 14.6 * sin(pi * progress * 1.13) - 1.8 * progress + 1.6 * sin(2 * pi * progress)
    d = hermite(
        [
            (1, 7.54),
            (23, 4.94),
            (43, 3.07),
            (65, 1.827),
            (84, 1.149),
            (95, 0.811),
            (102, 0.612),
            (106, 0.482),
            (110, 0.307),
            (114, 0.178),
            (120, 0.155),
        ],
        f,
    )
    z = 2 + 178 * sqrt(1 - ((x - 380) / 160) ** 2 - ((y - 168) / 149) ** 2)
    n = unit(((x - 380) / 160**2, (168 - y) / 149**2, (z - 2) / 178**2))
    R = (2 * n[2] * n[0], 2 * n[2] * n[1], 2 * n[2] ** 2 - 1)
    pos = mm(x, y, z)
    source = tuple(q + d * v for q, v in zip(pos, R))
    # First the frame creeps, then the image magnification rises towards impact.
    move = 0.26 * progress + 0.74 * progress**1.86
    zoom = 1 + 0.656 * move
    left = (1 - 1 / zoom) * 281 - 4.3 * sin(pi * progress)
    top = (1 - 1 / zoom) * 78 + 2.3 * sin(pi * progress)
    cx, cy = left + 640 / zoom, top + 360 / zoom
    screenx, screeny = (x - left) * zoom, (y - top) * zoom
    # Expose a hard centre while the rest of the frame still holds black.
    light = hermite(
        [
            (1, 0.018),
            (17, 0.039),
            (34, 0.092),
            (50, 0.172),
            (67, 0.318),
            (80, 0.536),
            (90, 0.87),
            (98, 1.37),
            (103, 2.22),
            (106, 3.46),
            (109, 6.5),
            (113, 24.0),
            (120, 40.0),
        ],
        f,
    )
    stop = hermite(
        [
            (1, 1.0),
            (21, 0.987),
            (49, 0.917),
            (67, 0.796),
            (83, 0.645),
            (95, 0.542),
            (102, 0.482),
            (108, 0.495),
            (120, 0.51),
        ],
        f,
    )
    burnout = hermite(
        [
            (1, 0.0),
            (99, 0.0),
            (103, 0.009),
            (105, 0.048),
            (107, 0.227),
            (109, 0.68),
            (111, 1.0),
            (120, 1.0),
        ],
        f,
    )
    return dict(
        position=source,
        normal=n,
        hit=pos,
        x=x,
        y=y,
        distance=d,
        zoom=zoom,
        x0=left,
        y0=top,
        cx=cx,
        cy=cy,
        u=screenx,
        v=screeny,
        light=light,
        stop=stop,
        white=burnout,
        move=move,
        frame=f,
    )
