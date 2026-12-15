# SPDX-License-Identifier: GPL-3.0-or-later

"""Verify multiview scores without Blender or production artwork."""
import unittest
from copy import deepcopy

from . import library as lib, views
from .acting import bake


class ViewTests(unittest.TestCase):
    def setUp(self):
        identity = dict(character="demo", view="master", fps=24)
        self.data = lib.empty(**identity)
        base = bake(dict(frames=3, tracks={"knit": [[1, .3]], "upper": [[1, .5]]}))
        lib.capture(self.data, "lift", base, 1)
        lib.capture(self.data, "still", base, 2)
        self.shot = dict(identity, frames=8, cues=[],
                         base={"tracks": {"pitch": [[1, .4]], "gaze_x": [[1, -.3]]}})
        profile = {"revision": 1, "binding": {"eye": [1, 2]}}
        self.binding = dict(identity, format="expression-views/2", smile={"lift": .8},
                            profiles={"left": profile, "right": deepcopy(profile)})

    def test_one_score_is_preserved(self):
        self.shot["cues"] = [dict(at=2, pose="lift", weight=.5, fade=5, step=2)]
        self.shot["overrides"] = [dict(at=5, values={"blink": 1})]
        take = views.direct(self.data, self.binding, self.shot)
        self.assertEqual(take.score, lib.compose(self.data, self.shot))
        self.assertEqual([r["smile"] for r in take.rows], [0, 0, 0, .2, .2, .4, .4, .4])
        self.assertEqual(take.rows[4]["blink"], 1)
        for row, original in zip(take.rows, bake(take.score)):
            self.assertEqual(row, dict(original, smile=row["smile"]))

    def test_mask_release_and_new_pose(self):
        self.shot["cues"] = [dict(at=1, pose="lift"), dict(at=2, pose="still", channels=["knit"]),
                             dict(at=3, pose="still", duration=2), dict(at=7, pose="still")]
        take = views.direct(self.data, self.binding, self.shot)
        self.assertEqual([r["smile"] for r in take.rows], [.8, .8, 0, 0, .8, .8, 0, 0])
        self.assertEqual(take.cels["right"][0], take.cels["right"][4])
        self.assertNotEqual(take.cels["right"][1], take.cels["right"][2])

    def test_changed_drawing_is_local(self):
        old = views.direct(self.data, self.binding, self.shot)
        self.binding["profiles"]["left"]["binding"]["eye"][0] = 9
        new = views.direct(self.data, self.binding, self.shot, ["right", "left"])
        self.assertEqual(list(new.views), ["right", "left"])
        self.assertEqual(old.views["left"]["binding"]["eye"][0], 1)
        self.assertNotEqual(old.cels["left"], old.cels["right"])
        self.assertNotEqual(new.cels["left"], old.cels["left"])
        self.assertEqual(new.cels["right"], old.cels["right"])

    def test_registration_guards(self):
        for keys in ([], ["left", "left"], ["unseen"]):
            with self.assertRaises(ValueError):
                views.direct(self.data, self.binding, self.shot, keys)
        for patch in (dict(character="somebody"), dict(view="other"), dict(fps=25),
                      dict(smile={"lift": 1.1}), dict(smile={"unknown": .4}),
                      dict(smile={"lift": float('nan')}), dict(format="other"),
                      dict(profiles={"right": {"revision": 1}})):
            with self.assertRaises(ValueError):
                views.direct(self.data, dict(self.binding, **patch), self.shot)

if __name__ == "__main__":
    unittest.main()
