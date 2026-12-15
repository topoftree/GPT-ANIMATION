# SPDX-License-Identifier: GPL-3.0-or-later

"""Build and render a multiview cel stage with native Blender meshes and exposure keys."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
args = argparse.ArgumentParser()
args.add_argument("--engine", required=True, type=Path)
args.add_argument("--root", required=True, type=Path)
args.add_argument("--assets", type=Path, default=HERE,
                  help="Directory containing the production library and view registrations")
args.add_argument("--shot", type=Path, help="Shot JSON, default ASSETS/proof.json")
args.add_argument("--size", type=int, default=960)
args.add_argument("--samples", type=int, default=4)
args.add_argument("--frames", nargs="+", type=int)
args.add_argument("--save", action="store_true")
args.add_argument("--only", nargs="+")
args.add_argument("--picker", action="store_true", help="Add a native, keyable pose selector")
args.add_argument("--overlay", action="store_true",
                  help="Render a registered face layer at source resolution, one view only")
args.add_argument("--no-render", action="store_true")
args.add_argument("--name", default="Studio")
a=args.parse_args(sys.argv[sys.argv.index("--")+1:])
sys.path[:0]=[str(a.engine.resolve()),str(HERE)]
from pipelines.performance import library,views,blender
from drawing import Art

ROOT=a.root.resolve()
ASSETS=ROOT/"Originals"
OUTPUT=ROOT/"Render"
OUTPUT.mkdir(parents=True,exist_ok=True)
lib=library.load(a.assets/"pilot-v2.json")
binding=json.loads((a.assets/"views.json").read_text(encoding="utf-8"))
shot=json.loads((a.shot or a.assets/"proof.json").read_text(encoding="utf-8"))
take=views.direct(lib,binding,shot,a.only)
order=list(take.views)
if a.overlay and len(order)!=1:
    args.error("--overlay requires --only and one registered view")
if a.picker and len(take.rows)>16:
    args.error("Use --picker with a short pose sheet, not a long shot")
if a.frames and any(f<1 or f>len(take.rows) for f in a.frames):
    args.error("Requested frame outside the shot")
COLS=min(len(order),3)
ROWS=(len(order)+COLS-1)//COLS
UNIT=3
cache={}


def linear(value):
    if value not in cache:
        rgb=[x/255 for x in bytes.fromhex(value)]
        cache[value]=tuple(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb)+(1.,)
    return cache[value]


def surface(label):
    mat=bpy.data.materials.new(label)
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    def node(kind,x,y):
        n=tree.nodes.new("ShaderNode"+kind)
        n.location=(x,y)
        return n
    out=node("OutputMaterial",770,90)
    light=node("Emission",540,90)
    tree.links.new(light.outputs[0],out.inputs[0])
    return mat,tree,node,light


def material():
    mat,tree,node,light=surface("Ink • pressure, pigment and paper")
    ink=node("VertexColor",-200,140)
    ink.layer_name="Pigment"
    noise=node("TexNoise",-420,-100)
    noise.inputs["Scale"].default_value=165
    noise.inputs["Detail"].default_value=1.3
    coord=node("NewGeometry",-640,-100)
    tree.links.new(coord.outputs["Position"],noise.inputs["Vector"])
    level=node("Math",-115,-90)
    level.operation="MULTIPLY_ADD"
    level.inputs[1].default_value=.34
    level.inputs[2].default_value=.83
    tree.links.new(noise.outputs[0],level.inputs[0])
    tint=node("MixRGB",210,90)
    tint.blend_type="MULTIPLY"
    tint.inputs[0].default_value=1
    tree.links.new(ink.outputs[0],tint.inputs[1])
    tree.links.new(level.outputs[0],tint.inputs[2])
    tree.links.new(tint.outputs[0],light.inputs[0])
    return mat


def mesh(group,name,vertices,faces,mat,loc):
    data=bpy.data.meshes.new(name)
    data.from_pydata(vertices,[],faces)
    data.materials.append(mat)
    data.update()
    ob=bpy.data.objects.new(name,data)
    group.objects.link(ob)
    ob.location=loc
    return ob


def background(group,key,v,loc):
    src=ASSETS/v["file"]
    if hashlib.sha256(src.read_bytes()).hexdigest()!=v["sha256"]:
        raise ValueError("Source drawing does not match calibration for "+key)
    img=bpy.data.images.load(str(src))
    w,h=img.size
    mat,tree,node,light=surface(key+" / locked exposure")
    uv=node("TexCoord",-60,90)
    tex=node("TexImage",170,90)
    tex.image=img
    tex.extension="EXTEND"
    tree.links.new(uv.outputs["UV"],tex.inputs[0])
    tree.links.new(tex.outputs[0],light.inputs[0])
    corners=[(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]
    ob=mesh(group,key+" • Source",[(x*UNIT,y*UNIT,0) for x,y in corners],[(0,1,2,3)],mat,loc)
    ob.hide_render=a.overlay
    ob.hide_viewport=a.overlay
    l=ob.data.uv_layers.new(name="Source gate")
    x,y,span=v["camera"]
    x+=v["origin"][0]
    y+=v["origin"][1]
    for i,(u,vv) in enumerate(corners):
        l.data[i].uv=((x+span*u)/w,1-(y-span*vv)/h)
    if "front_mask" in v:
        # A second gate puts the helmet buckle in front of the brows.
        ox,oy=v["origin"]
        shape=v["front_mask"]
        points=[((u+ox-x)*UNIT/span,(y-oy-vv)*UNIT/span,.21) for u,vv in shape]
        mask=mesh(group,key+" • Visor",points,[tuple(range(len(shape)))],mat,loc)
        uv=mask.data.uv_layers.new(name="Helmet")
        for i,(u,vv) in enumerate(shape):
            uv.data[i].uv=((u+ox)/w,1-(vv+oy)/h)
    return img


def ink_object(group,name,art,mat,loc,z):
    vertices,faces,colors=[],[],[]
    cx,cy,span=art.v["camera"]
    k=UNIT/span
    for j,(tone,points) in enumerate(art.pieces):
        indices=[]
        last=None
        for pi,(x,y) in enumerate(points):
            if last and (x-last[0])**2+(y-last[1])**2<.00001:
                continue
            last=(x,y)
            indices.append(len(vertices))
            vertices.append(((x-cx)*k,(cy-y)*k,z+.00065*j))
            colors.append(linear(tone[pi] if isinstance(tone,list) else tone))
        if len(indices)>=3:
            faces.append(indices)
    ob=mesh(group,name,vertices,faces,mat,loc)
    color=ob.data.color_attributes.new(name="Pigment",type="FLOAT_COLOR",domain="POINT")
    color.data.foreach_set("color",np.asarray(colors,dtype="f").ravel())
    ob.data.update()
    return ob


def expose(ob,ids,cel,picker):
    if picker:
        # Simple drivers work even when loading a file with script execution disabled.
        selection=f"(pose if pose else min(max(floor(frame),1),{len(ids)}))"
        visible=" or ".join(f"{selection}=={i}" for i,k in enumerate(ids,1) if k==cel)
        for prop in ("hide_render","hide_viewport"):
            drv=ob.driver_add(prop).driver
            var=drv.variables.new()
            var.name="pose"
            var.type="SINGLE_PROP"
            var.targets[0].id=picker
            var.targets[0].data_path='["Pose"]'
            drv.expression=f"not ({visible})"
        return
    old=None
    for i,now in enumerate(ids,1):
        hidden=now!=cel
        if old==hidden:
            continue
        old=hidden
        for name in ("hide_viewport","hide_render"):
            setattr(ob,name,hidden)
            ob.keyframe_insert(data_path=name,frame=i,group="Exposure")
    for curve in ob.animation_data.action.fcurves:
        for p in curve.keyframe_points:
            p.interpolation="CONSTANT"


def camera(group,name,position,span):
    cam=bpy.data.cameras.new(name)
    cam.type="ORTHO"
    cam.ortho_scale=span
    cam.clip_start=.1
    cam.clip_end=40
    cam.passepartout_alpha=1
    ob=bpy.data.objects.new(name,cam)
    group.objects.link(ob)
    ob.location=(*position,8.)
    return ob


def save_text(name,content):
    text=bpy.data.texts.new(name)
    text.write(content)
    text.cursor_set(0)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name="Pilot / Six Views"
    scene.frame_start=1
    scene.frame_end=len(take.rows)
    scene.render.fps=shot["fps"]
    scene.render.engine="CYCLES"
    scene.cycles.samples=a.samples
    scene.cycles.use_denoising=False
    scene.cycles.max_bounces=0
    scene.cycles.pixel_filter_type="BOX"
    scene.view_settings.view_transform="Standard"
    rr=scene.render
    rr.resolution_x,rr.resolution_y=COLS*a.size,ROWS*a.size
    rr.resolution_percentage=100
    rr.image_settings.file_format="PNG"
    rr.image_settings.color_mode="RGB"
    rr.image_settings.color_depth="8"
    rr.image_settings.compression=16
    rr.dither_intensity=.42
    rr.use_persistent_data=True
    rr.filepath="//Render/"+a.name+"-"
    scene.camera=camera(scene.collection,"00 • Proof / All views",(0,0),COLS*UNIT)
    picker=None
    if a.picker:
        picker=bpy.data.objects.new("00 • Pose selector",None)
        scene.collection.objects.link(picker)
        picker["Pose"]=0
        picker.id_properties_ui("Pose").update(min=0,max=len(take.rows),
            description="0 follows the proof frames. Choose a shot frame to hold all views.")
    mat=material()
    images=[]
    poses=[{k:r[k] for k in library.ALL} for r in take.rows]
    control=blender.controller([scene],poses,"Pilot • Performance")
    control["smile"]=0.
    control.id_properties_ui("smile").update(min=0.,max=1.)
    for f,row in enumerate(take.rows,1):
        if f==1 or row["smile"]!=take.rows[f-2]["smile"]:
            control["smile"]=float(row["smile"])
            control.keyframe_insert(data_path='["smile"]',frame=f,group="Face")
    for fc in control.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation="CONSTANT"
    for i,key in enumerate(order):
        group=bpy.data.collections.new(f"{i+1:02d} / "+key)
        scene.collection.children.link(group)
        v=take.views[key]["binding"]
        x=(i%COLS-.5*(COLS-1))*UNIT
        y=(.5*(ROWS-1)-i//COLS)*UNIT
        loc=(x,y,0.)
        camera(group,f"{i+1:02d} • "+key,(x,y),UNIT)
        images.append(background(group,key,v,loc))
        if a.overlay:
            w,h=images[-1].size
            cx,cy,span=v["camera"]
            ox,oy=v["origin"]
            scene.camera.location=((w/2-ox-cx)*UNIT/span,(oy+cy-h/2)*UNIT/span,8.)
            scene.camera.data.ortho_scale=max(w,h)*UNIT/span
            rr.resolution_x,rr.resolution_y=w,h
            rr.film_transparent=True
            rr.image_settings.color_mode="RGBA"
            # Keep the full source canvas. Only trace rays inside the calibrated gate.
            rr.use_border=True
            rr.use_crop_to_border=False
            rr.border_min_x=max(0.,(ox+cx-.5*span)/w)
            rr.border_max_x=min(1.,(ox+cx+.5*span)/w)
            rr.border_min_y=max(0.,1-(oy+cy+.5*span)/h)
            rr.border_max_y=min(1.,1-(oy+cy-.5*span)/h)
        hold=Art(v)
        hold.plates()
        ink_object(group,key+" / Holdout",hold,mat,loc,.006)
        ids=take.cels[key]
        for f,cel in enumerate(ids):
            if ids.index(cel)!=f:
                continue
            art=Art(v).face(take.rows[f])
            obj=ink_object(group,f"{key} / F{f+1:03d} / Ink",art,mat,loc,.025)
            obj["Cel"]=cel
            expose(obj,ids,cel,picker)
        print("Bound",key,len(set(ids)),flush=True)
    for cue in shot["cues"]:
        f=cue["at"]
        name=cue.get("pose",cue.get("clip"))
        if take.rows[f-1]["blink"]==1 and name=="rest":
            name="blink"
        scene.timeline_markers.new(name,frame=f)
    manifest={"shot":shot,"order":order,"cels":take.cels,"samples":take.rows,
              "grid":[COLS,ROWS],"tile":None if a.overlay else a.size,
              "overlay":a.overlay,"size":[rr.resolution_x,rr.resolution_y]}
    (OUTPUT/(a.name+"-chart.json")).write_text(json.dumps(manifest,indent=1))
    for filename in ("pilot-v2.json","views.json"):
        save_text(filename,(a.assets/filename).read_text(encoding="utf-8"))
    save_text("Current shot.json",json.dumps(shot,indent=2))
    save_text("Read me",("Set Pose on 00 • Pose selector to 0 for the timeline, or 1–8 to choose a cel on all views. Key Pose to reuse the drawings.\n" if a.picker else "")+
        "F12 renders the stage. For one camera, set the resolution to square. The Performance action records the original input. Edit the external shot JSON and rebuild to generate new drawings.")
    scene.frame_set(1)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                space=area.spaces.active
                space.region_3d.view_perspective="CAMERA"
                space.overlay.show_overlays=False
                space.shading.type="MATERIAL"
                space.shading.use_scene_world=True
            if area.type=="PROPERTIES":
                area.spaces.active.context="OBJECT"
    active=picker or control
    bpy.context.view_layer.objects.active=active
    active.select_set(True)
    if a.save:
        bpy.context.preferences.filepaths.save_version=0
        for i in images:
            i.filepath="//Originals/"+Path(i.filepath).name
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/(a.name+".blend")),compress=True,
                                   relative_remap=False)
    return scene


scene=build()
if not a.no_render:
    for f in a.frames or range(1,scene.frame_end+1):
        scene.frame_set(f)
        scene.render.filepath=str(OUTPUT/f"{a.name}-{f:03d}.png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED",f,flush=True)
