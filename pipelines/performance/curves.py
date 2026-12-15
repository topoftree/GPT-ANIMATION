# SPDX-License-Identifier: GPL-3.0-or-later

"""Interpolation and reference light levels for the performance controller.

The original project's sampling rule and pupil reference keys are provided here
under the GPL. The controller requires neither the optical path nor a compositor.
"""

from bisect import bisect_right
from operator import itemgetter


# Keep the original 120-frame pupil response for takes without a light callback.
_LIGHT_KEYS = (
    (1, 0.007), (16, 0.034), (29, 0.089), (42, 0.152), (56, 0.261),
    (68, 0.387), (79, 0.549), (89, 0.787), (95, 1.09), (101, 1.58),
    (106, 2.45), (111, 4.62), (120, 7.7),
)


def hermite(keys, frame):
    """Shape-preserving cubic interpolation between irregularly timed keys."""
    if frame <= keys[0][0]:
        return keys[0][1]
    if frame >= keys[-1][0]:
        return keys[-1][1]

    def slope(i):
        x0, y0 = keys[i]
        x1, y1 = keys[i + 1]
        return (y1 - y0) / (x1 - x0)

    def tangent(i):
        if i == 0:
            return slope(0)
        if i == len(keys) - 1:
            return slope(i - 1)
        left, right = slope(i - 1), slope(i)
        if left * right <= 0:
            return 0.0
        return 2 * left * right / (left + right)

    i = bisect_right(keys, frame, key=itemgetter(0)) - 1
    start, a = keys[i]
    end, b = keys[i + 1]
    t = (frame - start) / (end - start)
    return (
        a
        + (b - a) * t * t * (3 - 2 * t)
        + (end - start) * t * (1 - t) * ((1 - t) * tangent(i) - t * tangent(i + 1))
    )


def pupil_light(frame):
    return hermite(_LIGHT_KEYS, frame)
