# SPDX-License-Identifier: GPL-3.0-or-later

"""Blender background check. Build and exercise the add-on in a temporary directory."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipelines.performance.build_addon import build


def run(operation):
    assert bpy.ops.gptex.expression(operation=operation) == {"FINISHED"}


def check(folder):
    archive = build(folder / "expressions.zip")
    with ZipFile(archive) as bundle:
        bundle.extractall(folder)
    sys.path.insert(0, str(folder))
    import gpt_expressions as addon

    addon.register()
    try:
        scene = bpy.context.scene
        scene.frame_end = 24
        scene.render.fps, scene.render.fps_base = 24, 1
        s = scene.gptex
        s.file = str(folder / "library.json")
        run("DEMO")
        source = bpy.context.active_object
        scene.frame_set(5)
        s.asset_name = "lift"
        run("CAPTURE")
        s.mode, s.first, s.last = "BLINK", 8, 14
        s.asset_name = "blink"
        run("CAPTURE")
        assert len(s.assets) == 2
        s.assets.clear()
        run("LOAD")
        run("NEW")
        target = bpy.context.active_object
        assert target != source
        original = target.animation_data.action
        for key, value in (("gaze_x", .25), ("pitch", -1)):
            curve = original.fcurves.find(f'["{key}"]')
            curve.keyframe_points[0].co.y = value
            curve.update()
        scene.frame_set(3)
        s.selected, s.weight, s.fade, s.step = "Pose  /  lift", .75, 5, 2
        run("APPLY")
        scene.frame_set(9)
        s.selected, s.weight, s.fade, s.step, s.duration = "Clip  /  blink", 1, 1, 1, 10
        run("APPLY")
        assert original.use_fake_user and target.animation_data.action != original
        assert original.fcurves.find('["inside"]').evaluate(7) == 0
        actual = addon.blender.export_action(target, 24)["raw"]
        assert actual["inside"][6] == .45 and actual["upper"][6] == .3
        assert actual["blink"][11] == 1 and actual["blink"][18] == 0
        assert actual["gaze_x"] == [.25] * 24 and actual["pitch"] == [-1] * 24
        assert len(json.loads(Path(s.file).read_text())["clips"]) == 1
        print("Expression sidebar passed")
    finally:
        addon.unregister()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check(Path(tmp))
