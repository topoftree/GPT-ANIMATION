# SPDX-License-Identifier: GPL-3.0-or-later

"""Reopen a stage with automatic execution off, verify selectors and frame charts."""
from pathlib import Path
import sys
import json
import bpy

project = Path(bpy.data.filepath)
scene = bpy.context.scene
chart = json.loads((project.parent/'Render'/(project.stem+'-chart.json')).read_text())
n = len(chart['samples'])
keys = chart['order']
assert n == scene.frame_end
assert scene.render.resolution_x == chart['size'][0]
assert scene.render.resolution_y == chart['size'][1]
images = [im for im in bpy.data.images if im.source == 'FILE' and im.filepath]
assert len(images)==len(keys)
for im in images:
    assert im.filepath.startswith("//Originals/") and Path(bpy.path.abspath(im.filepath)).is_file()
picker = scene.objects.get("00 • Pose selector")
controller = scene.objects["Pilot • Performance"]
objects = [o for o in scene.objects if "Cel" in o]
def check(i):
    active = {o.name.split(" / ")[0]:o["Cel"] for o in objects if not o.hide_render}
    assert active=={k:chart["cels"][k][i-1] for k in keys},(i,active)
    assert sum(not o.hide_render for o in objects)==len(keys)
    assert all(o.hide_viewport==o.hide_render for o in objects)
for f in list(range(1,n+1))+[1,n,3,1]:
    scene.frame_set(f)
    check(f)
    for k,v in chart['samples'][f-1].items():
        assert abs(controller[k]-v)<1e-4, (k, controller[k],v)
if picker:
    for i in [n,3,2,5,1,4,0]:
        picker['Pose']=i
        picker.update_tag()
        bpy.context.view_layer.update()
        check(i or 1)
    for o in objects:
        assert all(d.is_valid and d.driver.is_valid for d in o.animation_data.drivers)
    for frame,choice in [(1,4),(3,7),(6,2)]:
        picker['Pose']=choice
        picker.keyframe_insert(data_path='["Pose"]',frame=frame)
    for fc in picker.animation_data.action.fcurves:
        for point in fc.keyframe_points:
            point.interpolation='CONSTANT'
    for frame,expected in [(1,4),(2,4),(3,7),(5,7),(6,2),(1,4)]:
        scene.frame_set(frame)
        check(expected)
    picker.animation_data_clear()
    picker['Pose']=0
    picker.update_tag()
    bpy.context.view_layer.update()
    check(1)
print('PASSED',project.name,n,'frames',len(objects),'ink drawings',len(keys),'views, selector',bool(picker))
if '--' in sys.argv:
    dest = sys.argv[sys.argv.index('--')+1]
    scene.frame_set(3)
    scene.render.filepath=dest
    bpy.ops.render.render(write_still=True)
