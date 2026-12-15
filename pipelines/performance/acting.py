# SPDX-License-Identifier: GPL-3.0-or-later

"""Rig-independent facial and secondary motion scores, with one-based timing."""

import hashlib
import json
import statistics
from math import atan2, cos, isfinite, radians, sin

from .curves import hermite, pupil_light

EYES = ("gaze_x", "gaze_y", "pupil", "blink", "upper", "lower", "squint", "resolve")
BROWS = ("knit", "inside", "uneven")
LIPS = ("press", "part", "tremor", "jaw", "clench", "strain")
BODY = (
    "breath",
    "pitch",
    "yaw",
    "retreat",
    "shoulder",
    "lean",
    "brace",
    "hold",
    "swallow",
    "hair",
    "cloth",
    "hose",
    "gear",
    "arm",
    "elbow",
)
FACE = EYES + BROWS + LIPS
ALL = FACE + BODY
EXTENDED = frozenset(("resolve", "clench", "strain", "arm", "elbow"))
LIMITS = {k: [0, 1] for k in ALL}
LIMITS.update(
    {
        k: [-1, 1]
        for k in (
            "gaze_x",
            "gaze_y",
            "upper",
            "lower",
            "inside",
            "uneven",
            "tremor",
            "jaw",
            "breath",
            "hold",
            "hair",
            "cloth",
            "hose",
            "gear",
        )
    }
)
LIMITS.update(pitch=[-3, 3], yaw=[-2.5, 2.5], lean=[-2.5, 2.5])
FACS = {
    "orient": {"upper": 0.62, "inside": 0.18},  # AU5 + trace AU1
    "concern": {"knit": 0.59, "inside": 0.64, "uneven": 0.32},  # AU4 + AU1
    "arrest": {"press": 0.31, "jaw": 0.28},  # AU23
    "release": {"part": 0.71, "jaw": -0.45},  # AU25/26
    "guard": {"squint": 0.73, "lower": 0.55},  # AU7
    "blink": {"blink": 1},
}  # AU45


def fixed_gaze(eye, target, *, rotation=0, radius=1, offset=(0, 0), scale=(1, 1)):
    """Resolve a projected target into local gaze controls before the score limits.

    Use consistent screen units. Rotation is the counter-rotation in degrees.
    Offset includes the neutral pupil displacement and any yaw correction.
    """
    dx, dy = target[0] - eye[0], target[1] - eye[1]
    if (dx == 0 and dy == 0) or radius <= 0 or not all(scale):
        raise ValueError("Expected a distinct target, positive radius and nonzero gaze scales")
    angle = atan2(dy, dx) + radians(rotation)
    return (
        (radius * cos(angle) - offset[0]) / scale[0],
        (radius * sin(angle) - offset[1]) / scale[1],
    )


# Importer for optional raw data: protect keyed beats from the median filter,
# suppress changes below the threshold, never extrapolate into frozen exposures.
def denoise(samples, protected, threshold, window=1):
    x = list(samples)
    if not x:
        return []
    out = []
    for i, v in enumerate(x):
        if i + 1 not in protected:
            v = statistics.median(x[max(0, i - window) : i + window + 1])
            if out and abs(v - out[-1]) < threshold:
                v = out[-1]
        out.append(v)
    return out


def validate(score):
    cfg = dict(
        tracks={}, cadence={}, intensity=1.0, amplitude=1.0, asymmetry=1.0, frames=120, noise_floor=0.0
    )
    cfg.update(score)
    frames = cfg["frames"]
    if not isinstance(frames, int) or frames < 1:
        raise ValueError("Expected a positive integer duration in frames")
    if not set(cfg.get("phrases", {})) <= set(FACS):
        raise ValueError("Unknown expression combination")
    for key in ("exposures", "pupil_frames"):
        if key in cfg:
            times = cfg[key]
            if not times or times[0] != 1 or sorted(set(times)) != times or times[-1] > frames:
                raise ValueError(f"{key} must increase from frame 1 within the shot")
    if not 1 <= cfg.get("freeze", frames) <= frames:
        raise ValueError("Freeze frame is outside the shot")
    if any(not isinstance(step, int) or step < 1 for step in cfg["cadence"].values()):
        raise ValueError("Cadence must be a positive frame count")
    if cfg.get("median_radius", 1) < 0 or cfg["noise_floor"] < 0:
        raise ValueError("Invalid filter range")
    if "iris_response" in cfg:
        iris = cfg["iris_response"]
        if iris["step"] < 1 or iris["range"] <= 0 or iris["latency"] < 0:
            raise ValueError("Invalid pupil response settings")
    for name in ("tracks", "raw", "mute", "cadence", "gain", "limits", "singles"):
        unknown = set(cfg.get(name, [])) - set(ALL)
        if unknown:
            raise ValueError(f"Unknown controls in {name}: {unknown}")
    for key, ks in {**cfg.get("tracks", {}), **cfg.get("phrases", {})}.items():
        knots = [s[0] for s in ks]
        if not knots or sorted(set(knots)) != knots or min(knots) < 1 or max(knots) > frames:
            raise ValueError(f"Invalid time keys for {key}")
    for key, samples in cfg.get("raw", {}).items():
        if len(samples) != frames:
            raise ValueError(f"{key} needs {frames} samples")
    for k, v in cfg.get("limits", {}).items():
        lo, hi = LIMITS[k]
        if not (lo <= v[0] <= v[1] <= hi):
            raise ValueError(k + " exceeds the suit range")
    return cfg


def bake(score, light=None):
    """Sample a sparse score on discrete exposure times, leaving light on ones."""
    cfg = validate(score)
    if light is None:
        light = pupil_light
    tracks = cfg["tracks"]
    groups = cfg.get("phrases", {})
    take = []
    clean = {
        k: denoise(v, cfg.get("protect", []), cfg["noise_floor"], cfg.get("median_radius", 1))
        for k, v in cfg.get("raw", {}).items()
    }
    for f in range(1, cfg.get("frames", 120) + 1):
        t = min(f, cfg.get("freeze", cfg["frames"]))
        if cfg.get("exposures"):
            t = max(d for d in cfg["exposures"] if d <= t)
        pose = {}
        for key in ALL:

            def read(ks, k):
                if not ks:
                    return 0
                if t < ks[0][0]:
                    return 0
                index = max(j for j, p in enumerate(ks) if p[0] <= t)
                left = ks[index]
                if index + 1 == len(ks) or t == left[0] or ks[index + 1][1] == left[1]:
                    return left[1]
                gap = ks[index + 1][0] - left[0]
                step = cfg["cadence"].get(k, 3 if k in BODY else 2)
                if gap <= 3 or any(a <= t <= b for a, b in cfg.get("singles", {}).get(k, [])):
                    step = 1
                return hermite(ks, left[0] + (t - left[0]) // step * step)

            v = read(tracks.get(key), key)
            if key in clean:
                v += clean[key][min(len(clean[key]), t) - 1]
            for name, ks in groups.items():
                if key in FACS[name]:
                    v += FACS[name][key] * read(ks, key)
            if key == "pupil" and "iris_response" in cfg:
                p = cfg["iris_response"]
                # Slow light adaptation in discrete exposures. Positive values mean contraction.
                accepted = max(d for d in cfg.get("pupil_frames", [t]) if d <= t)
                tm = 1 + max(0, accepted - p["latency"] - 1) // p["step"] * p["step"]
                v += p["gain"] * max(0, min(1, (light(tm) - p["toe"]) / p["range"])) ** 0.73
            if key in cfg.get("mute", []):
                pose[key] = 0.0
                continue
            if key in FACE and key not in ("blink", "pupil"):
                v *= cfg["intensity"]
            if key in BODY:
                v *= cfg["amplitude"]
            v *= cfg.get("gain", {}).get(key, 1)
            if key == "uneven":
                v *= cfg["asymmetry"]
            if (
                abs(v) < cfg["noise_floor"]
                and t not in cfg.get("protect", [])
                and t not in [p[0] for p in tracks.get(key, [])]
            ):
                v = 0
            lo, hi = cfg.get("limits", {}).get(key, LIMITS[key])
            pose[key] = round(float(max(lo, min(hi, v))), 5)
        take.append(pose)
    return take


def sheet(score, version, samples=4, light=None):
    """Identify held cels separately from the light return at each frame."""
    if not version or samples < 1:
        raise ValueError("Supply a shot edition and a positive sample count")
    data = {"version": version, "samples": samples, "frames": {}}
    for frame, pose in enumerate(bake(score, light), 1):
        if not all(map(isfinite, pose.values())):
            raise ValueError(f"Non-finite control at frame {frame}")
        # Reuse old drawing IDs when the five extra controls are all at rest.
        geometry = pose
        if not any(pose[k] for k in EXTENDED):
            geometry = {k: v for k, v in pose.items() if k not in EXTENDED}
        key = {"geometry": geometry, "stage": [version, samples]}
        signature = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:20]
        data["frames"][str(frame)] = {"cel": signature, "pose": pose}
    return data
