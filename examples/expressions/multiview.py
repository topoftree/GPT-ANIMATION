# SPDX-License-Identifier: GPL-3.0-or-later

"""Run a two-view expression score with no artwork or Blender installation."""
import json
from pathlib import Path

from pipelines.performance import bake, library, views


def main():
    folder = Path(__file__).resolve().parent
    source = bake(json.loads((folder / "take.json").read_text(encoding="utf-8")))
    shot = json.loads((folder / "shot.json").read_text(encoding="utf-8"))
    identity = dict(character="demo", view="front", fps=24)
    data = library.empty(**identity)
    library.capture(data, "lift", source, 5, channels=["inside", "upper"])
    library.capture(data, "blink", source, 8, 14, channels=["blink"])
    registration = dict(identity, format="expression-views/2", smile={"lift": 0.8},
                        profiles={
                            "front": {"revision": 1, "binding": {"visible_eyes": 2}},
                            "side": {"revision": 1, "binding": {"visible_eyes": 1}},
                        })
    take = views.direct(data, registration, shot)
    assert take.score == library.compose(data, shot)
    assert take.rows[6]["smile"] == 0.6
    assert take.rows[11]["blink"] == 1
    assert take.cels["front"] != take.cels["side"]
    for frame in (1, 7, 12, 20):
        i = frame - 1
        row = take.rows[i]
        print(f"F{frame:02}   blink={row['blink']:.2f}   smile={row['smile']:.2f}",
              *(f"{view}={cels[i]}" for view, cels in take.cels.items()))


if __name__ == "__main__":
    main()
