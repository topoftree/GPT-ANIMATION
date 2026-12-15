# SPDX-License-Identifier: GPL-3.0-or-later

"""Synthetic, rig-independent expression regressions. Run with unittest."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from . import library as lib
from .acting import bake


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.data = lib.empty("demo", "front")
        self.source = bake(dict(frames=5, intensity=1.5, gain={"knit": .8},
                                tracks={"knit": [[1, .5]], "press": [[1, .7]],
                                        "blink": [[1, 0], [2, 1], [3, 1], [4, 0]]}))
        lib.capture(self.data, "focus", self.source, 1)
        lib.capture(self.data, "blink", self.source, 1, 5, channels=["blink"])
        self.shot = dict(character="demo", view="front", fps=24, frames=12,
                         base={"tracks": {"press": [[1, .1]], "gaze_x": [[1, -.25]],
                                          "pitch": [[1, 1.2]], "pupil": [[4, .75]]}},
                         cues=[])

    def render(self, *cues):
        return bake(lib.compose(self.data, dict(self.shot, cues=list(cues))))

    def test_mask_weight_and_exposures(self):
        underlay = self.render()
        after = self.render(dict(at=2, pose="focus", channels=["knit"], weight=.5, fade=5, step=2))
        self.assertEqual([q["knit"] for q in after], [0] * 3 + [.15] * 2 + [.3] * 7)
        for a, b in zip(underlay, after):
            self.assertEqual(a, dict(b, knit=0))

    def test_retime_and_release(self):
        self.assertEqual([p["offset"] for p in self.data["clips"]["blink"]["keys"]], [0, 1, 3])
        self.shot["base"]["tracks"]["blink"] = [[1, .125]]
        seq = self.render(dict(at=2, clip="blink", duration=9))
        self.assertEqual([q["blink"] for q in seq], [.125, 0, 0, 1, 1, 1, 1, 0, 0, 0, .125, .125])
        with self.assertRaisesRegex(ValueError, "collapses"):
            self.render(dict(at=1, clip="blink", duration=2))
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.render(dict(at=1, clip="blink"), dict(at=4, clip="blink"))

    def test_pose_event_and_override(self):
        self.shot["overrides"] = [dict(at=4, values={"blink": .8})]
        seq = self.render(dict(at=2, pose="focus", duration=4), dict(at=2, clip="blink"))
        self.assertEqual([p["blink"] for p in seq[2:5]], [1, .8, 0])
        self.assertEqual(seq[3]["knit"], .6)
        self.assertEqual([seq[i]["press"] for i in (0, 3, 5)], [.1, 1, .1])

    def test_recalled_clip_holds_end(self):
        lib.capture(self.data, "tighten", self.source, 1, 4, channels=["press"], hold=True)
        result = self.render(dict(at=4, clip="tighten"))
        self.assertEqual(result[-1]["press"], 1)
        self.assertEqual(result[-1]["knit"], 0)

    def test_bad_inputs(self):
        for field, value in (("character", "other"), ("view", "side"), ("fps", 30)):
            with self.assertRaises(ValueError):
                lib.compose(self.data, dict(self.shot, **{field: value}))
        for bad in ({"weight": float("nan")}, {"at": 0}, {"weight": 1.1}, {"duration": 13},
                    {"channels": ["pitch"]}, {"channels": ["knit"] * 2}, {"channels": ["blink"]}):
            with self.assertRaises(ValueError):
                self.render(dict({"at": 1, "pose": "focus"}, **bad))
        for key in ("blink", "pupil", "gaze_x", "breath"):
            with self.assertRaises(ValueError):
                lib.capture(self.data, "other", self.source, 2, channels=[key])
        with self.assertRaises(ValueError):
            lib.capture(self.data, "other", self.source, 1, 2, channels=["blink"], hold=True)

    def test_files_and_no_mutation(self):
        with TemporaryDirectory() as d:
            f = Path(d) / "test.json"
            lib.save(self.data, f)
            copy = deepcopy(lib.load(f))
            self.render(dict(at=1, pose="focus"))
            self.assertEqual(copy, self.data)
            with self.assertRaises(FileExistsError):
                lib.save(self.data, f)
            with self.assertRaises(ValueError):
                lib.capture(copy, "focus", self.source, 1)
            lib.capture(copy, "new", self.source, 2)
            lib.save(copy, f, replace=True)
            self.assertEqual(lib.load(f), copy)

    def test_example_from_the_command_line(self):
        root = Path(__file__).resolve().parents[2]
        example = root / "examples/expressions"
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)

            def run(*args):
                subprocess.run([sys.executable, "-m", "pipelines.performance.library", *args],
                               cwd=root, check=True)

            run("init", folder / "empty.json", "--character", "demo", "--view", "front")
            run("capture", folder / "empty.json", example / "take.json", folder / "lift.json",
                "--name", "lift", "--start", "5", "--channels", "inside", "upper")
            run("capture", folder / "lift.json", example / "take.json", folder / "library.json",
                "--name", "blink", "--start", "8", "--end", "14", "--channels", "blink")
            run("compose", folder / "library.json", example / "shot.json", folder / "score.json")
            frames = bake(json.loads((folder / "score.json").read_text()))
            self.assertEqual(len(frames), 24)
            self.assertEqual([frames[i]["inside"] for i in (6, 19, 20)], [.45, .2, .45])
            self.assertEqual(frames[11]["blink"], 1)
            self.assertTrue(all(p["gaze_x"] == .25 and p["pitch"] == -1 for p in frames))


if __name__ == "__main__":
    unittest.main()
