# SPDX-License-Identifier: GPL-3.0-or-later

"""Bake an animation score without launching Blender."""

import argparse
import json
from pathlib import Path

from . import sheet


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("score", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument(
        "--edition", required=True, help="Cache key namespace for this scene and rig revision"
    )
    p.add_argument("--samples", type=int, default=4)
    args = p.parse_args()
    chart = sheet(json.loads(args.score.read_text()), args.edition, args.samples)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(chart, indent=2) + "\n")
    frames = chart["frames"]
    print(len(frames), "frames,", len({row["cel"] for row in frames.values()}), "distinct poses")


if __name__ == "__main__":
    main()
