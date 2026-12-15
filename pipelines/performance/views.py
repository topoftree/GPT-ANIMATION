# SPDX-License-Identifier: GPL-3.0-or-later

"""Share a directed performance across explicitly calibrated drawing views.

Compile the 32-channel score once. Renderer-specific expressions such as smile
travel beside that score, so v1 controllers and their channel limits stay intact.
"""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from json import dumps

from . import library


@dataclass(frozen=True)
class Take:
    score: dict
    rows: tuple
    views: dict
    cels: dict


def _hash(record):
    return sha256(dumps(record, sort_keys=True, allow_nan=False).encode()).hexdigest()[:20]


def _smile(shot, table):
    values = [0.0] * shot["frames"]
    for cue in shot["cues"]:
        # Regional edits and independent events preserve the existing mouth corners.
        if "pose" not in cue or "channels" in cue:
            continue
        amount = table.get(cue["pose"], 0.0)
        start = cue["at"] - 1
        stop = start + cue.get("duration", len(values) - start)
        fade, step = cue.get("fade", 1), cue.get("step", 1)
        for i in range(start, stop):
            offset = i - start
            ramp = 1 if offset >= fade - 1 else (offset // step * step) / (fade - 1)
            weight = ramp * cue.get("weight", 1)
            values[i] = round(values[i] + (amount - values[i]) * weight, 5)
    return values


def direct(assets, binding, shot, targets=None):
    """Return one pose stream and separate drawing IDs for the requested views.

    Shot identity always matches the source library. Each destination needs an
    explicit artist registration. Never relabel a new shot to bypass validation.
    """
    library.validate(assets)
    if binding.get("format") != "expression-views/2":
        raise ValueError("Unsupported view registration")
    if any(binding.get(k) != assets[k] for k in ("character", "view", "fps")):
        raise ValueError("Incompatible character, source view or rate")
    profiles = binding["profiles"]
    keys = list(profiles) if targets is None else list(targets)
    if not keys or len(set(keys)) != len(keys) or set(keys) - set(profiles):
        raise ValueError("Select registered views exactly once")
    views = {}
    for name in keys:
        profile = profiles[name]
        if not profile.get("revision") or not profile.get("binding"):
            raise ValueError("Incomplete calibration for " + name)
        views[name] = deepcopy(profile)
    poses = binding.get("smile", {})
    for k, v in poses.items():
        if k not in assets["poses"] or type(v) not in (int, float) or not 0 <= v <= 1:
            raise ValueError("Bad smile weight for " + k)
    score = library.compose(assets, shot)
    smile = _smile(shot, poses)
    rows = tuple(dict({k: track[i] for k, track in score["raw"].items()}, smile=s)
                 for i, s in enumerate(smile))
    cels = {}
    for view, profile in views.items():
        fingerprint = _hash(profile)
        cels[view] = tuple(_hash((view, fingerprint, p)) for p in rows)
    return Take(score, rows, views, cels)
