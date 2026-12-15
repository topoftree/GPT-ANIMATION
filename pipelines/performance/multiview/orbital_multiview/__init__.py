# SPDX-License-Identifier: GPL-3.0-or-later

"""Small optional stage controls for Blender 4.3. No startup handlers or file writes."""
bl_info = {
    "name": "Orbital Expressions · 六视角",
    "author": "OrbitalEra",
    "description": "在六视角工程中切换表情与相机，给表情选择器打阶梯关键帧",
    "version": (2, 0, 1),
    "blender": (4, 3, 0),
    "location": "3D 视图 → N → 表情库",
    "category": "Animation",
}

import bpy
from bpy.props import IntProperty

PICKER = "00 • Pose selector"
GRID = "00 • Proof / All views"
CAMERAS = [GRID] + [f"{i:02d} • {key}" for i,key in
                    enumerate(("left", "front", "right", "above", "below", "side"), 1)]
ANGLES = ["六视角", "朝左", "正面", "朝右", "俯视", "仰视", "侧面"]
POSES = ["跟随时间轴", "自然", "惊觉", "咬紧", "释然", "闭眼", "屏息", "开怀", "避光"]


def stage(scene):
    return all(scene.objects.get(k) and scene.objects[k].type=="CAMERA" for k in CAMERAS)


def selector(scene):
    obj = scene.objects.get(PICKER)
    if obj is not None and "Pose" in obj and obj.id_properties_ui("Pose").as_dict()["max"] == 8:
        return obj
    return None


class OMV_OT_pose(bpy.types.Operator):
    bl_idname = "orbital_mv.pose"
    bl_label = "同步切换表情"
    bl_description = "所有角度同步更新。点下方按钮可记录为关键帧"
    bl_options = {'UNDO'}
    index: IntProperty(min=0,max=8)

    @classmethod
    def poll(cls, context):
        return stage(context.scene) and selector(context.scene) is not None

    def execute(self, context):
        obj = selector(context.scene)
        obj["Pose"] = self.index
        obj.update_tag()
        context.view_layer.update()
        return {'FINISHED'}


class OMV_OT_key(bpy.types.Operator):
    bl_idname = "orbital_mv.key"
    bl_label = "记录当前表情"
    bl_description = "仅给表情选择器打阶梯关键帧。若在同一帧再次记录，将更新该帧"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        return stage(context.scene) and selector(context.scene) is not None

    def execute(self, context):
        obj = selector(context.scene)
        data_path = '["Pose"]'
        if not obj.keyframe_insert(data_path=data_path,frame=context.scene.frame_current,group="Pose"):
            self.report({'ERROR'}, "无法写入表情选择器")
            return {'CANCELLED'}
        curve = obj.animation_data.action.fcurves.find(data_path)
        for point in curve.keyframe_points:
            point.interpolation = 'CONSTANT'
        self.report({'INFO'}, f"第 {context.scene.frame_current} 帧 · {POSES[obj['Pose']]}")
        return {'FINISHED'}


class OMV_OT_view(bpy.types.Operator):
    bl_idname = "orbital_mv.view"
    bl_label = "切换机位"
    bl_description = "切换场景相机和渲染尺寸。单角度使用正方形，六视角使用三列两行"
    bl_options = {'UNDO'}
    index: IntProperty(min=0,max=6)

    @classmethod
    def poll(cls, context):
        return stage(context.scene)

    def execute(self, context):
        sc = context.scene
        cam = sc.objects[CAMERAS[self.index]]
        rr = sc.render
        tile = int(rr.resolution_x/3) if sc.camera == sc.objects[GRID] else rr.resolution_x
        sc.camera = cam
        rr.resolution_x = tile if self.index else 3*tile
        rr.resolution_y = tile if self.index else 2*tile
        space = context.space_data
        if space and space.type=='VIEW_3D':
            if space.use_local_camera:
                space.camera = cam
            space.region_3d.view_perspective = 'CAMERA'
        return {'FINISHED'}


class OMV_PT_panel(bpy.types.Panel):
    bl_idname = "OMV_PT_panel"
    bl_label = "主角 · 六视角"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "表情库"

    def draw(self, context):
        sc = context.scene
        layout = self.layout
        if not stage(sc):
            layout.label(text="请打开 Studio 或 Motion 工程")
            return
        obj = selector(sc)
        if obj is not None:
            layout.label(text="表情")
            pick = obj["Pose"]
            layout.operator("orbital_mv.pose", text=POSES[0], depress=pick==0).index = 0
            grid = layout.grid_flow(columns=2,row_major=True,even_columns=True,align=True)
            for i,name in enumerate(POSES[1:],1):
                grid.operator("orbital_mv.pose", text=f"{i:02d}  {name}", depress=pick==i).index=i
            layout.operator("orbital_mv.key", icon='KEY_HLT')
            layout.separator()
        else:
            layout.label(text=f"随时间轴播放 · 第 {sc.frame_current} 帧")
        layout.label(text="渲染机位")
        layout.operator("orbital_mv.view",text=ANGLES[0],depress=sc.camera==sc.objects[GRID]).index=0
        grid = layout.grid_flow(columns=3,row_major=True,even_columns=True,align=True)
        for i,name in enumerate(ANGLES[1:],1):
            grid.operator("orbital_mv.view",text=name,depress=sc.camera==sc.objects[CAMERAS[i]]).index=i


CLASSES = (OMV_OT_pose, OMV_OT_key, OMV_OT_view, OMV_PT_panel)

def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
