# SPDX-License-Identifier: GPL-3.0-or-later

"""Blender 4.3 sidebar entry point for the archive produced by build_addon."""

bl_info = {
    "name": "GPT-ANIMATION Expressions",
    "author": "GPT-ANIMATION",
    "version": (1, 0, 1),
    "blender": (4, 3, 0),
    "category": "Animation",
    "location": "3D View > Sidebar > Expressions",
    "description": "Capture and apply reusable expressions on a performance controller",
}

import json
from pathlib import Path

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty,
                       IntProperty, PointerProperty, StringProperty)

from .pipelines.performance import bake, blender, library

PARTS = {
    "EYES": ("upper", "lower", "squint", "resolve"),
    "BROWS": ("knit", "inside", "uneven"),
    "MOUTH": ("press", "part", "jaw", "clench"),
}


def identity(settings, scene):
    rate = scene.render.fps / scene.render.fps_base
    if not rate.is_integer():
        raise ValueError("The library requires an integer scene frame rate")
    return dict(character=settings.character, view=settings.view, fps=int(rate))


def read_library(settings, scene, create=False):
    path = settings.file
    if not path or (path.startswith("//") and not bpy.data.is_saved):
        raise ValueError("Choose a JSON file. Use an absolute path for an unsaved project")
    path = Path(bpy.path.abspath(path)).expanduser()
    if path.suffix.lower() != ".json":
        raise ValueError("Choose a .json file")
    meta = identity(settings, scene)
    if create and not path.exists():
        return path, library.empty(**meta)
    data = library.load(path)
    if any(data[key] != value for key, value in meta.items()):
        raise ValueError("Match the library character, view and scene frame rate")
    return path, data


def refresh(settings, data):
    settings.assets.clear()
    for kind in ("pose", "clip"):
        for key in data[kind + "s"]:
            item = settings.assets.add()
            item.kind, item.key = kind, key
            item.name = kind.title() + "  /  " + key
    if settings.assets and settings.selected not in settings.assets:
        settings.selected = settings.assets[0].name


def new_controls(context, demo):
    score = {"frames": 1}
    if demo:
        source = Path(__file__).parent / "examples/expressions/take.json"
        score = json.loads(source.read_text(encoding="utf-8"))
    control = blender.controller([context.scene], bake(score))
    for ob in context.selected_objects:
        ob.select_set(False)
    control.select_set(True)
    context.view_layer.objects.active = control


def capture(settings, scene, base, path, data):
    mode = settings.mode
    event = {"BLINK": ["blink"], "TREMOR": ["tremor"]}.get(mode)
    channels = event or PARTS.get(settings.part, library.POSE)
    start = scene.frame_current if mode == "POSE" else settings.first
    end = None if mode == "POSE" else settings.last
    key = settings.asset_name.strip()
    library.capture(data, key, bake(base), start, end, channels=channels,
                    hold=mode == "CLIP" and settings.hold)
    library.save(data, path, replace=path.exists())
    refresh(settings, data)
    settings.selected = ("Pose" if end is None else "Clip") + "  /  " + key
    settings.part = "ALL"


def apply(settings, scene, control, base, data):
    ref = settings.assets.get(settings.selected)
    if not ref:
        raise ValueError("Load the library and choose a pose or clip")
    cue = {ref.kind: ref.key, "at": scene.frame_current, "weight": round(settings.weight, 5),
           "fade": settings.fade, "step": settings.step}
    if settings.duration:
        cue["duration"] = settings.duration
    if settings.part != "ALL":
        cue["channels"] = list(PARTS[settings.part])
    shot = dict(identity(settings, scene), frames=scene.frame_end, base=base, cues=[cue])
    score = library.compose(data, shot)
    before = bake(base)
    changed = [key for key, values in score["raw"].items()
               if any(q[key] != v for q, v in zip(before, values))]
    if not changed:
        raise ValueError("That cue leaves the selected control unchanged")

    # Keep driver targets intact and preserve the previous Action as a separate take.
    original = control.animation_data.action
    for key in changed:
        curve = original.fcurves.find(f'["{key}"]')
        if curve is None:
            raise ValueError(f"Missing control {key}. Create a 32-channel controller")
        if curve.modifiers or curve.sampled_points or curve.mute or curve.lock:
            raise ValueError(f"Use an editable, unmodified keyframe curve for {key}")
        if any(p.co.x < 1 or p.co.x > scene.frame_end for p in curve.keyframe_points):
            raise ValueError(f"Include all keys for {key} in frames 1 through scene end")
    result = original.copy()
    result.name = f"{control.name} / {ref.key} / {scene.frame_current}"
    for key in changed:
        curve = result.fcurves.find(f'["{key}"]')
        curve.keyframe_points.clear()
        last = None
        for f, value in enumerate(score["raw"][key], 1):
            if value != last:
                point = curve.keyframe_points.insert(f, value, options={"FAST"})
                point.interpolation = "CONSTANT"
                last = value
        curve.update()
    original.use_fake_user = True
    control.animation_data.action = result
    scene.frame_set(scene.frame_current)


class GPTEX_Asset(bpy.types.PropertyGroup):
    kind: StringProperty()
    key: StringProperty()


class GPTEX_Settings(bpy.types.PropertyGroup):
    file: StringProperty(name="Library", subtype="FILE_PATH")
    character: StringProperty(name="Character", default="demo")
    view: StringProperty(name="View", default="front")
    assets: CollectionProperty(type=GPTEX_Asset)
    selected: StringProperty(name="Asset")
    asset_name: StringProperty(name="Save as")
    mode: EnumProperty(name="Capture", items=[
        ("POSE", "Current pose", ""), ("CLIP", "Timed expression", ""),
        ("BLINK", "Blink", ""), ("TREMOR", "Lip tremor", "")])
    first: IntProperty(name="First", min=1, default=8)
    last: IntProperty(name="Last", min=1, default=14)
    hold: BoolProperty(name="Hold last pose")
    part: EnumProperty(name="Channels", items=[
        ("ALL", "Full selection", "Capture the face or apply all stored channels"),
        ("EYES", "Lids", ""), ("BROWS", "Brows", ""), ("MOUTH", "Mouth", "")])
    weight: FloatProperty(name="Weight", min=0, max=1, default=1)
    duration: IntProperty(name="Duration", min=0, description="0 keeps the original length or holds a pose")
    fade: IntProperty(name="Fade", min=1, default=1)
    step: IntProperty(name="Step", min=1, default=1)


class GPTEX_OT_expression(bpy.types.Operator):
    bl_idname = "gptex.expression"
    bl_label = "Expression Library"
    bl_options = {"UNDO"}
    operation: StringProperty()

    def execute(self, context):
        scene = context.scene
        settings = scene.gptex
        try:
            if self.operation in {"NEW", "DEMO"}:
                new_controls(context, self.operation == "DEMO")
                return {"FINISHED"}
            path, data = read_library(settings, scene, self.operation == "CAPTURE")
            if self.operation == "LOAD":
                refresh(settings, data)
                return {"FINISHED"}
            control = context.active_object
            if not control or not control.animation_data or not control.animation_data.action:
                raise ValueError("Select a performance controller with a keyed action")
            if scene.frame_end < 1:
                raise ValueError("The last frame must be positive")
            base = blender.export_action(control, scene.frame_end)
            if self.operation == "CAPTURE":
                capture(settings, scene, base, path, data)
                self.report({"INFO"}, f"Saved to {path}")
            elif self.operation == "APPLY":
                apply(settings, scene, control, base, data)
            else:
                raise ValueError("Unknown operation")
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class GPTEX_PT_library(bpy.types.Panel):
    bl_label = "Expression Library"
    bl_idname = "GPTEX_PT_library"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Expressions"

    def draw(self, context):
        ui = self.layout
        s = context.scene.gptex
        row = ui.row(align=True)
        row.operator("gptex.expression", text="Demo Control").operation = "DEMO"
        row.operator("gptex.expression", text="New Control").operation = "NEW"
        ui.prop(s, "character")
        ui.prop(s, "view")
        ui.prop(s, "file")
        ui.operator("gptex.expression", text="Load Library").operation = "LOAD"
        ui.prop(s, "part")
        box = ui.box()
        box.prop(s, "mode")
        if s.mode != "POSE":
            row = box.row(align=True)
            row.prop(s, "first")
            row.prop(s, "last")
        if s.mode == "CLIP":
            box.prop(s, "hold")
        box.prop(s, "asset_name")
        box.operator("gptex.expression", text="Save to Library").operation = "CAPTURE"
        if s.assets:
            box = ui.box()
            box.prop_search(s, "selected", s, "assets")
            box.prop(s, "weight", slider=True)
            box.prop(s, "duration")
            row = box.row(align=True)
            row.prop(s, "fade")
            row.prop(s, "step")
            box.operator("gptex.expression", text="Apply at Current Frame").operation = "APPLY"


CLASSES = GPTEX_Asset, GPTEX_Settings, GPTEX_OT_expression, GPTEX_PT_library


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.gptex = PointerProperty(type=GPTEX_Settings)


def unregister():
    del bpy.types.Scene.gptex
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
