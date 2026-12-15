# SPDX-License-Identifier: GPL-3.0-or-later

"""Run in Blender 4.3 on Studio.blend or Motion.blend with -P. Does not save."""
import sys
from pathlib import Path
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
import orbital_multiview as panel

s=bpy.context.scene
panel.register()
try:
    size=s.render.resolution_x//3
    assert panel.stage(s)
    for i in [1,3,4,5,6,2,0]:
        assert bpy.ops.orbital_mv.view(index=i)=={'FINISHED'}
        assert s.camera.name==panel.CAMERAS[i]
        assert (s.render.resolution_x,s.render.resolution_y)==((size,size) if i else (3*size,2*size))
    obj=panel.selector(s)
    if obj:
        def check(value):
            assert obj["Pose"]==value,(obj["Pose"],value)
            expected=value or s.frame_current
            cels=[o for o in s.objects if "Cel" in o and not o.hide_render]
            assert len(cels)==6 and all(f"F{expected:03d}" in o.name for o in cels)
        for i in range(9):
            assert bpy.ops.orbital_mv.pose(index=i)=={'FINISHED'}
            check(i)
        for f,i in [(1,1),(4,7),(8,4)]:
            s.frame_set(f)
            assert bpy.ops.orbital_mv.pose(index=i)=={'FINISHED'}
            check(i)
            assert bpy.ops.orbital_mv.key()=={'FINISHED'}
        for f,i in [(8,4),(6,7),(3,1),(4,7),(1,1)]:
            s.frame_set(f)
            check(i)
    else:
        assert not bpy.ops.orbital_mv.pose.poll()
    print("PANEL OK",Path(bpy.data.filepath).name,"pose pick",bool(obj),"tile",size)
finally:
    panel.unregister()
