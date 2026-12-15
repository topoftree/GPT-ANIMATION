# SPDX-License-Identifier: GPL-3.0-or-later

"""Optional Blender 4.3 adapter. Create independent controls without changing existing animation."""

from .acting import ALL, BODY, EXTENDED, LIMITS


def controller(scenes, poses, name="Performance"):
    """Link a fresh Empty to each scene. Only the control action uses stepped interpolation."""
    import bpy

    if not scenes or not poses:
        raise ValueError("Expected at least one scene and one pose")
    control = bpy.data.objects.new(name, None)
    for scene in scenes:
        scene.collection.objects.link(control)
    for key in ALL:
        control[key] = 0.0
        lo, hi = LIMITS[key]
        control.id_properties_ui(key).update(min=float(lo), max=float(hi))
        last = None
        for f, pose in enumerate(poses, 1):
            value = float(pose.get(key, 0.0) if key in EXTENDED else pose[key])
            if value == last:
                continue
            control[key] = value
            control.keyframe_insert(
                data_path=f'["{key}"]', frame=f, group="Body" if key in BODY else "Face"
            )
            last = value
    for fc in control.animation_data.action.fcurves:
        for point in fc.keyframe_points:
            point.interpolation = "CONSTANT"
    for scene in scenes:
        scene.frame_set(scene.frame_current)
    return control


def connect(shape, control, channel):
    """Bind an unused shape key to one control. Negative weights need a signed slider."""
    if channel not in ALL:
        raise ValueError(channel)
    anim = shape.id_data.animation_data
    path = shape.path_from_id("value")
    if anim and (anim.drivers.find(path) or (anim.action and anim.action.fcurves.find(path))):
        raise ValueError("This shape already has animation")
    d = shape.driver_add("value").driver
    d.type = "AVERAGE"
    var = d.variables.new()
    var.type = "SINGLE_PROP"
    var.targets[0].id = control
    var.targets[0].data_path = f'["{channel}"]'
    return d


def export_action(control, frames):
    """Sample a control action as a directed score, with no second smoothing pass."""
    channels = control.animation_data.action.fcurves
    raw = {}
    for key in ALL:
        curve = channels.find(f'["{key}"]')
        if curve is None and key in EXTENDED and key not in control:
            continue  # Projects built with the original 27-channel controller.
        if curve is None:
            raise ValueError(f"Missing animation curve for {key}")
        raw[key] = [round(float(curve.evaluate(t)), 5) for t in range(1, frames + 1)]
    return dict(frames=frames, raw=raw, protect=list(range(1, frames + 1)), median_radius=0)


def exposures(scene, control, chart, *, paint=False):
    """Seek the scene and check all control values before yielding a render job.

    Pass paint=True only for a locked camera with static ink and base shading.
    The response pass always visits every exposure, including repeated poses.
    """
    if scene.objects.get(control.name) != control:
        raise ValueError("Control is missing from the render scene")
    import bpy

    if bpy.context.scene != scene:
        bpy.context.window.scene = scene
    graph = bpy.context.evaluated_depsgraph_get()
    seen = {}
    for i in range(1, len(chart["frames"]) + 1):
        row = chart["frames"][str(i)]
        cel = row["cel"]
        if paint and cel in seen:
            if seen[cel] != row["pose"]:
                raise ValueError(f"Conflicting drawing ID at frame {i}")
            continue
        scene.frame_set(i)
        evaluated = control.evaluated_get(graph)
        for k in ALL:
            actual = evaluated.get(k, 0.0) if k in EXTENDED else evaluated[k]
            wanted = row["pose"].get(k, 0.0) if k in EXTENDED else row["pose"][k]
            if round(float(actual), 5) != wanted:
                raise ValueError(f"Stale exposure sheet at frame {i}, channel {k}")
        seen[cel] = row["pose"]
        yield i, cel
