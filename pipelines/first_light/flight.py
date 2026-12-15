# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""A distant light expands into shot from the right. All coordinates use the V3 camera gate."""

from math import sqrt, atan

FPS = 24
COUNT = 120
WIDTH = 2560
# The V3 enamel and sunlit ground in linear light.
KEY = (1.0, 0.89, 0.668)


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


def axis():
    """Solve the fixed direction of the reflected sun on the pressure bubble."""
    x, y = 510.45, 169.0
    z = 2 + 178 * sqrt(1 - ((x - 380) / 160) ** 2 - ((y - 168) / 149) ** 2)
    n = unit(((x - 380) / 160**2, (168 - y) / 149**2, (z - 2) / 178**2))
    toward = (2 * n[2] * n[0], 2 * n[2] * n[1], 2 * n[2] ** 2 - 1)
    return (x, y), mm(x, y, z), toward


# Screen projection of the fixed emitter is beyond the right edge of the 1280 x 720 gate.
# This is not the point of specular contact on the glass.
SOURCE = (1475.0, 161.5)


def plan(f):
    glint, target, sun = axis()
    radius = hermite(
        [
            (1, 42.0),
            (12, 110.0),
            (23, 174.0),
            (30, 210.0),
            (48, 298.0),
            (62, 406.0),
            (75, 545.0),
            (85, 702.0),
            (93, 890.0),
            (98, 1032.0),
            (103, 1212.0),
            (108, 1443.0),
            (113, 1731.0),
            (120, 2173.0),
        ],
        f,
    )
    # Angular extent subtended on reflective surfaces. The centre keeps its bearing.
    theta = atan(radius / 1860.0)
    power = hermite(
        [
            (1, 0.007),
            (16, 0.034),
            (29, 0.089),
            (42, 0.152),
            (56, 0.261),
            (68, 0.387),
            (79, 0.549),
            (89, 0.787),
            (95, 1.09),
            (101, 1.58),
            (106, 2.45),
            (111, 4.62),
            (120, 7.7),
        ],
        f,
    )
    stop = hermite(
        [
            (1, 1.0),
            (20, 0.99),
            (43, 0.905),
            (60, 0.80),
            (76, 0.706),
            (89, 0.622),
            (98, 0.594),
            (109, 0.57),
            (120, 0.54),
        ],
        f,
    )
    return dict(
        u=SOURCE[0],
        v=SOURCE[1],
        hit=target,
        sun=sun,
        glint=glint,
        theta=theta,
        diameter=2 * theta,
        light=power,
        stop=stop,
        radius=radius,
        white=smooth(99, 114, f),
        frame=f,
    )
