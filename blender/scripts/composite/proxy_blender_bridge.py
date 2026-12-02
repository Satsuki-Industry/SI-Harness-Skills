"""Build/audit/render an isolated proxy review scene. Run inside Blender.

--job job.json --mode build|audit|render [--lift 0.01]
Existing source scenes are read only; build always saves a new job-local file.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tracking_contract import sha256,write_json


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def vectors(obj):
    return [list(obj.matrix_world @ v.co) for v in obj.data.vertices]


def check_scene(job, lift=0., camera_shift_px=0.):
    scene = bpy.context.scene
    root = bpy.data.objects.get("__TRACK_ROOT__")
    cam = scene.camera
    if root is None or cam is None:
        raise ValueError("missing tracked root or camera")
    stamp = root.get("__surface__")
    if not stamp or stamp.get("fit_sha256") != job["surface_sha256"] or stamp.get("pack_id") != job["pack_id"]:
        raise ValueError("surface provenance does not match review job")
    T = root.matrix_world.copy()
    data = read(job["cameras"])
    K = job["K"];W,H = job["size"]
    if not math.isfinite(lift) or not math.isfinite(camera_shift_px):
        raise ValueError("finite fault injection required")
    if camera_shift_px:
        cam.data.shift_x += camera_shift_px/W
    proxies = []
    for row in job["proxies"]:
        obj = bpy.data.objects.get(row["name"])
        if obj is None:
            raise ValueError("missing review proxy")
        if lift:
            obj.location.z += lift
    bpy.context.view_layer.update()
    for row in job["proxies"]:
        obj = bpy.data.objects[row["name"]]
        v = vectors(obj)
        low = min(x[2] for x in v);high = max(x[2] for x in v)
        size = [max(x[j] for x in v)-min(x[j] for x in v) for j in range(3)]
        center=T @ Vector(row["center_recon"])
        placement_error=max(abs((min(x[j] for x in v)+max(x[j] for x in v))/2-center[j]) for j in (0,1))
        proxies.append({"name": row["name"], "vertices": v, "min_z":low,"max_z":high,
                        "dimensions":size,"contact_passed":abs(low)<1e-5,
                        "placement_error_m":placement_error,"placement_passed":placement_error<1e-5,
                        "dimensions_passed":max(abs(size[j]-row["dimensions_m"][j]) for j in range(3))<1e-5})
    worst_pose=0.;worst_projection=0.;frames={}
    for f in job["all_frames"]:
        scene.frame_set(f);bpy.context.view_layer.update()
        M=Matrix(data["frames"][str(f)]["cam2recon"])
        expected=T@M
        worst_pose=max(worst_pose,max(abs(cam.matrix_world[i][j]-expected[i][j]) for i in range(4) for j in range(4)))
        rows=[]
        for row in proxies:
            pixels=[];expected_pixels=[]
            for v in row["vertices"]:
                local=M.inverted() @ T.inverted() @ Vector(v)
                if local.z>=-1e-6:
                    raise ValueError("proxy behind camera")
                xy=(-K[0][0]*local.x/local.z+K[0][2],K[1][1]*local.y/local.z+K[1][2])
                uv=world_to_camera_view(scene,cam,Vector(v));actual=(uv.x*W,(1-uv.y)*H)
                worst_projection=max(worst_projection,max(abs(actual[j]-xy[j]) for j in range(2)))
                pixels.append(list(actual));expected_pixels.append(list(xy))
            visible=all(0<=p[0]<W and 0<=p[1]<H for p in pixels)
            rows.append({"name":row["name"],"pixels":pixels,"expected_pixels":expected_pixels,"fully_in_frame":visible})
        frames[str(f)]=rows
    checks={"camera_follows_root_and_solve":worst_pose<1e-5,
            "render_projection_matches":worst_projection<.01,
            "bases_on_z0":all(p["contact_passed"] for p in proxies),
            "dimensions_match":all(p["dimensions_passed"] for p in proxies),
            "placement_matches_job":all(p["placement_passed"] for p in proxies),
            "all_proxies_in_sampled_frames":all(r["fully_in_frame"] for rows in frames.values() for r in rows)}
    return {"schema":"proxy-scene-audit-v1","passed":all(checks.values()),"checks":checks,
            "recon_to_world":[list(r) for r in T],"proxies":proxies,"frames":frames,
            "max_pose_diff":worst_pose,"max_projection_diff_px":worst_projection,
            "blend_sha256":sha256(bpy.data.filepath),
            "injected_lift_m":lift,"injected_camera_shift_px":camera_shift_px,
            "scope":"internal consistency, not external 3-D truth"}


def build(job):
    scene=bpy.context.scene
    for obj in scene.objects:
        if obj.type in {"MESH","LIGHT","CURVE","VOLUME","FONT","SURFACE","META"}:
            obj.hide_render=True
    root=bpy.data.objects["__TRACK_ROOT__"]
    T=root.matrix_world.copy()
    scale=T.to_scale()
    if max(scale)-min(scale)>1e-5 or min(scale)<=0:
        raise ValueError("surface transform must have positive uniform scale")
    for row in job["proxies"]:
        center=T @ Vector(row["center_recon"])
        dims=row["dimensions_m"]
        x,y=dims[0]/2,dims[1]/2
        verts=[(center.x+dx,center.y+dy,z) for z in (0,dims[2]) for dx,dy in ((-x,-y),(x,-y),(x,y),(-x,y))]
        mesh=bpy.data.meshes.new(row["name"])
        mesh.from_pydata(verts,[],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        obj=bpy.data.objects.new(row["name"],mesh);scene.collection.objects.link(obj)
        material=bpy.data.materials.new(row["name"]+"_mat");material.diffuse_color=tuple(row["color"])+ (1,)
        material.use_nodes=True
        bsdf=material.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value=tuple(row["color"])+(1,)
        bsdf.inputs["Roughness"].default_value=.65
        mesh.materials.append(material)
    # This is a declared diagnostic light rig in a new output file, not an
    # inferred scene-lighting solution or a change to the input World.
    world=bpy.data.worlds.new("__PROXY_DIAGNOSTIC_WORLD__");world.use_nodes=True
    world.node_tree.nodes["Background"].inputs["Color"].default_value=(.22,.22,.22,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.35
    scene.world=world
    light=bpy.data.lights.new("__PROXY_SUN__","SUN");light.energy=2.5;light.angle=.08
    obj=bpy.data.objects.new(light.name,light);scene.collection.objects.link(obj)
    obj.rotation_euler=Vector((-.6,.2,-1)).to_track_quat('-Z','Y').to_euler()
    floor=bpy.data.meshes.new("__PROXY_FLOOR__")
    centers=[T @ Vector(p["center_recon"]) for p in job["proxies"]]
    cx=sum(c.x for c in centers)/len(centers);cy=sum(c.y for c in centers)/len(centers)
    floor.from_pydata([(cx+x,cy+y,0) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))],[],[(0,1,2,3)])
    obj=bpy.data.objects.new(floor.name,floor);scene.collection.objects.link(obj);obj.is_shadow_catcher=True
    mat=bpy.data.materials.new("__PROXY_FLOOR_MAT__");mat.diffuse_color=(.5,.5,.5,1);floor.materials.append(mat)
    r=scene.render;r.engine="CYCLES";r.film_transparent=True
    r.resolution_x,r.resolution_y=job["size"];r.resolution_percentage=job["resolution_percentage"]
    r.image_settings.file_format="PNG";r.image_settings.color_mode="RGBA";r.image_settings.color_depth="8"
    scene.cycles.samples=job["samples"];scene.cycles.use_denoising=True;scene.cycles.seed=0
    scene.cycles.use_animated_seed=False
    # Explicit direct Render Layers output avoids any inherited plate compositor.
    tree=bpy.data.node_groups.new("__PROXY_RENDER__","CompositorNodeTree")
    tree.interface.new_socket(name="Image",in_out="OUTPUT",socket_type="NodeSocketColor")
    render=tree.nodes.new("CompositorNodeRLayers");output=tree.nodes.new("NodeGroupOutput")
    tree.links.new(render.outputs["Image"],output.inputs["Image"])
    if hasattr(scene,"compositing_node_group"):
        scene.compositing_node_group=tree
    else:
        scene.use_nodes=True;nt=scene.node_tree;nt.nodes.clear()
        rl=nt.nodes.new("CompositorNodeRLayers");out=nt.nodes.new("CompositorNodeComposite")
        nt.links.new(rl.outputs["Image"],out.inputs["Image"])
    audit=check_scene(job)
    write_json(Path(job["outdir"])/"built_audit.json",audit)
    if not audit["passed"]:
        raise ValueError("proxy scene checks failed")
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(job["outdir"])/"proxy.blend"))


def render(job):
    scene=bpy.context.scene
    if not check_scene(job)["passed"]:
        raise ValueError("refuse rendering failed proxy scene")
    # Keep the configured backend; do not save preferences or enable addons persistently.
    prefs=bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp=prefs.preferences;cp.get_devices()
        gpus=[d for d in cp.devices if d.type!="CPU" and d.use]
        scene.cycles.device="GPU" if gpus else "CPU"
    else:gpus=[];scene.cycles.device="CPU"
    outputs=[]
    for f in job["render_frames"]:
        scene.frame_set(f)
        for shadows in (True,False):
            for row in job["proxies"]:
                bpy.data.objects[row["name"]].visible_shadow=shadows
            path=Path(job["outdir"])/"renders"/("f%04d_%s.png"%(f,"shadow" if shadows else "no_shadow"))
            path.parent.mkdir(exist_ok=True)
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            if not path.is_file():raise ValueError("render missing")
            outputs.append({"frame":f,"shadows":shadows,"path":str(path),"sha256":sha256(path)})
    write_json(Path(job["outdir"])/"render_report.json",{"outputs":outputs,"device":scene.cycles.device,
               "gpu_names":[d.name for d in gpus],"engine":scene.render.engine,
               "view_transform":scene.view_settings.view_transform,"samples":scene.cycles.samples,
               "lighting":"declared diagnostic sun/world; not matched to plate"})


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--job",required=True);ap.add_argument("--mode",choices=("build","audit","render"),required=True)
    ap.add_argument("--lift",type=float,default=0.)
    ap.add_argument("--camera-shift-px",type=float,default=0.)
    a=ap.parse_args(sys.argv[sys.argv.index("--")+1:]);job=read(a.job)
    if a.mode=="build":build(job)
    elif a.mode=="render":render(job)
    else:
        audit=check_scene(job,a.lift,a.camera_shift_px)
        filename="negative_camera_audit.json" if a.camera_shift_px else ("negative_audit.json" if a.lift else "reopened_audit.json")
        write_json(Path(job["outdir"])/filename,audit)
        if not audit["passed"]:raise ValueError("proxy audit failed")


if __name__=="__main__":main()
