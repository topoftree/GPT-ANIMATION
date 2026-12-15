# SPDX-License-Identifier: GPL-3.0-or-later

"""Portable stepped expression poses and timed clips. No Blender dependencies."""

import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from .acting import ALL, BODY, FACE, LIMITS, bake

FORMAT = "expression-library/1"
SHOT = ("gaze_x", "gaze_y", "pupil")
EVENT = ("blink", "tremor")
POSE = tuple(c for c in FACE if c not in SHOT + EVENT)
GROUPS = {"pose": POSE, "event": EVENT, "shot": SHOT, "body": BODY}
_DEFAULTS = {
    "values": "absolute_after_bake",
    "key_offset_origin": 0,
    "source_frame_origin": 1,
    "interpolation": "CONSTANT",
    "blend": "lerp_on_selected_channels",
    "unlisted": "inherit_shot",
    "apply_source_gain_again": False,
}


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _count(n, name):
    _check(type(n) is int and n > 0, f"{name} must be a positive integer")
    return n


def _number(x, lo, hi, name):
    _check(type(x) in (int, float) and math.isfinite(x) and lo <= x <= hi,
           f"{name} must be in [{lo}, {hi}]")
    return x


def _mask(names, allowed):
    _check(isinstance(names, (list, tuple)) and names and
           all(isinstance(n, str) and n in allowed for n in names)
           and len(set(names)) == len(names), f"Invalid or repeated channels: {names!r}")
    return tuple(names)


def _values(values, allowed):
    _check(isinstance(values, dict), "Expected a mapping of channel values")
    for k in _mask(list(values), allowed):
        _number(values[k], *LIMITS[k], k)


def _clip(clip):
    stride = _count(clip["duration_frames"], "duration_frames")
    channels = _mask(clip["channels"], POSE + EVENT)
    _check(clip["end"] in ("release", "hold_last"), "Unknown clip end mode")
    _check(clip["end"] != "hold_last" or set(channels).isdisjoint(EVENT),
           "Blink and tremor must release")
    keys = clip["keys"]
    _check(keys and keys[0]["offset"] == 0, "Clips need a key at offset 0")
    prev = -1
    for key in keys:
        i = key["offset"]
        _check(type(i) is int and prev < i < stride, "Invalid clip offsets")
        _values(key["values"], channels)
        _check(set(key["values"]) == set(channels), "Incomplete clip key")
        prev = i


def empty(character, view, fps=24):
    return validate(dict(format=FORMAT, character=character, view=view, fps=fps,
                         groups={k: list(v) for k, v in GROUPS.items()},
                         semantics=_DEFAULTS.copy(), poses={}, clips={}))


def validate(data):
    """Check the full schema before merging or capturing anything."""
    try:
        _check(data["format"] == FORMAT, "Unsupported library format")
        _count(data["fps"], "fps")
        for field in ("character", "view"):
            _check(isinstance(data[field], str) and data[field].strip(), "Missing " + field)
        _check(data["semantics"] == _DEFAULTS, "Unsupported sampling or blending semantics")
        _check(data["groups"] == {k: list(v) for k, v in GROUPS.items()}, "Channel group mismatch")
        for kind in ("poses", "clips"):
            _check(isinstance(data[kind], dict), "Expected a named " + kind + " collection")
            for name, entry in data[kind].items():
                _check(isinstance(name, str) and name.strip(), "Expected an asset name")
                if kind == "poses":
                    _values(entry["values"], POSE)
                else:
                    _clip(entry)
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError(f"Malformed expression library: {exc}") from exc
    return data


def load(path):
    return validate(json.loads(Path(path).read_text(encoding="utf-8")))


def save(data, path, *, replace=False):
    """Validate first, and never overwrite an existing library without an explicit opt-in."""
    payload = json.dumps(validate(data), ensure_ascii=False, allow_nan=False, indent=2)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace:
        with path.open("x", encoding="utf-8") as stream:
            stream.write(payload + "\n")
        return
    # A failed write must leave the previous library available to other shots.
    with TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / "library.json"
        temporary.write_text(payload + "\n", encoding="utf-8")
        temporary.replace(path)


def capture(data, name, frames, start, end=None, *, channels=None, hold=False, source=None):
    """Save a pose or inclusive clip from baked poses. Keep exact exposure changes."""
    validate(data)
    is_pose = end is None
    _check(not (hold and is_pose), "hold requires a clip end")
    stop = start if is_pose else end
    _check(_count(start, "start") <= _count(stop, "end") <= len(frames),
           "Capture range outside baked frames")
    group = data["poses" if is_pose else "clips"]
    _check(isinstance(name, str) and name.strip() and name not in group,
           f"Missing or duplicate asset name: {name}")
    allowed = POSE if is_pose else POSE + EVENT
    channels = _mask(POSE if channels is None else channels, allowed)
    keys = []
    for i in range(start, stop + 1):
        row = {k: frames[i - 1][k] for k in channels}
        _values(row, allowed)
        if not keys or row != keys[-1]["values"]:
            keys.append(dict(offset=i - start, values=row))
    if is_pose:
        item = dict(values=keys[0]["values"])
    else:
        item = dict(channels=list(channels), duration_frames=stop - start + 1, keys=keys,
                    end="hold_last" if hold else "release")
        _clip(item)
    item["source"] = dict(frames_inclusive=[start, stop])
    if source:
        item["source"]["take"] = source
    group[name] = item
    return item


def _time_keys(clip, length):
    """Map every exposure change to an integer frame, including the endpoints."""
    last = clip["duration_frames"] - 1
    keys = {}
    for key in clip["keys"]:
        t = round(key["offset"] * (length - 1) / max(1, last))
        _check(t not in keys, "Retime collapses a key. Increase duration to preserve accents")
        keys[t] = key["values"]
    return keys


def compose(data, shot, *, light=None):
    """Resolve an ordered cue list onto a shot's own gaze, body and existing animation.

    Each cue replaces only its selected channels. A persistent pose becomes the
    underlay for later cues. A temporary clip relinquishes its channels on exit.
    The returned score is already directed, so it can pass through bake() unchanged.
    """
    validate(data)
    _check(not set(shot) - {"name", "character", "view", "fps", "frames", "base", "cues", "overrides"},
           "Unknown shot field. Put control tracks in base")
    for key in ("character", "view", "fps"):
        _check(shot.get(key) == data[key], "Mismatched or missing " + key)
    n = _count(shot.get("frames"), "frames")
    _check(type(shot["fps"]) is int, "Expected integer fps")
    _check(isinstance(shot.get("base", {}), dict), "Expected a base score")
    base = dict(shot.get("base", {}))
    _check(base.get("frames", n) == n, "Base and shot durations differ")
    seq = bake(dict(base, frames=n), light=light)
    previous = 0
    busy = {}
    cues = shot.get("cues")
    _check(isinstance(cues, list), "Expected a cue list")
    for cue in cues:
        _check(isinstance(cue, dict) and not set(cue) - {
            "pose", "clip", "channels", "weight", "at", "duration", "fade", "step"
        }, f"Unknown cue field: {cue}")
        start = _count(cue.get("at"), "at")
        _check(previous <= start <= n, "Cues must be ordered and within the shot")
        previous = start
        weight = _number(cue.get("weight", 1), 0, 1, "weight")
        _check(("pose" in cue) != ("clip" in cue), "Specify one pose or clip")
        kind = "pose" if "pose" in cue else "clip"
        name = cue[kind]
        _check(isinstance(name, str) and name in data[kind + "s"], f"Unknown {kind}: {name}")
        item = data[kind + "s"][name]
        if kind == "clip":
            length = _count(cue.get("duration", item["duration_frames"]), "duration")
            keys = _time_keys(item, length)
            release = item["end"] == "release"
        else:
            length = _count(cue.get("duration", n - start + 1), "duration")
            keys = {0: item["values"]}
            release = "duration" in cue
        _check(start + length - 1 <= n, f"{name} extends past the end of the shot")
        mask = _mask(cue.get("channels", list(keys[0])), keys[0])
        fade = _count(cue.get("fade", 1), "fade")
        step = _count(cue.get("step", 1), "step")
        _check(fade <= length, "Fade exceeds cue duration")
        if weight == 0:
            continue
        for k in mask:
            _check(busy.get(k, 0) < start, f"Overlapping temporary cues on {k} at {start}")
            if release:
                busy[k] = start + length - 1
        target = keys[0]
        for offset in range(length if release else n - start + 1):
            target = keys.get(offset, target)
            row = seq[start - 1 + offset]
            # A zero first exposure and a full last one, even on uneven holds.
            alpha = 1 if offset >= fade - 1 else (offset // step * step) / (fade - 1)
            for k in mask:
                row[k] = round(row[k] + weight * alpha * (target[k] - row[k]), 5)
    # Hand corrections affect individual exposures, with no interpolation across a hold.
    overrides = shot.get("overrides", [])
    _check(isinstance(overrides, list), "Expected an override list")
    touched = set()
    for edit in overrides:
        _check(isinstance(edit, dict) and set(edit) == {"at", "values"}, "Invalid override")
        f = _count(edit["at"], "at")
        _check(f <= n, "Override after end of shot")
        _values(edit["values"], POSE + EVENT)
        for k, v in edit["values"].items():
            _check((f, k) not in touched, f"Duplicate override on {k} at {f}")
            touched.add((f, k))
            seq[f - 1][k] = round(v, 5)
    return dict(name=shot.get("name", "Performance"), frames=n, freeze=n, tracks={},
                raw={k: [p[k] for p in seq] for k in ALL}, cadence={},
                median_radius=0, noise_floor=0, intensity=1, amplitude=1, asymmetry=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    init = modes.add_parser("init", help="Start an empty library for one character and view")
    init.add_argument("output", type=Path)
    init.add_argument("--character", required=True)
    init.add_argument("--view", required=True)
    init.add_argument("--fps", type=int, default=24)
    for name in ("compose", "capture"):
        p = modes.add_parser(name)
        p.add_argument("library", type=Path)
        p.add_argument("input", type=Path, help="Cue file for compose, ordinary score for capture")
        p.add_argument("output", type=Path)
        if name == "capture":
            p.add_argument("--name", required=True)
            p.add_argument("--start", type=int, required=True)
            p.add_argument("--end", type=int, help="Inclusive clip end. Omit for a pose")
            p.add_argument("--channels", nargs="+")
            p.add_argument("--hold", action="store_true")
    a = parser.parse_args()
    if a.mode == "init":
        save(empty(a.character, a.view, a.fps), a.output)
        return
    data = load(a.library)
    source = json.loads(a.input.read_text(encoding="utf-8"))
    if a.mode == "compose":
        score = compose(data, source)
        a.output.parent.mkdir(parents=True, exist_ok=True)
        with a.output.open("x", encoding="utf-8") as stream:
            json.dump(score, stream, ensure_ascii=False, indent=2)
    else:
        capture(data, a.name, bake(source), a.start, a.end, channels=a.channels,
                hold=a.hold, source=a.input.stem)
        save(data, a.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
