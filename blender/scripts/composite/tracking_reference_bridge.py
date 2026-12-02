"""Read-only export of an existing tracked/composite scene. Never saves a blend.

--outdir <capture directory>
"""
import argparse,json,math,runpy,sys
from pathlib import Path
import bpy
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tracking_contract import write_json,sha256


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--outdir',required=True)
    a=ap.parse_args(sys.argv[sys.argv.index('--')+1:]);out=Path(a.outdir)
    original_args=sys.argv[:]
    try:
        sys.argv=[str(HERE/'surface_blender_bridge.py'),'--','--mode','export','--out',str(out/'cameras.json')]
        runpy.run_path(str(HERE/'surface_blender_bridge.py'),run_name='__main__')
    finally:sys.argv=original_args
    data=json.loads((out/'cameras.json').read_text(encoding='utf-8'))
    scene=bpy.context.scene;root=bpy.data.objects.get('__TRACK_ROOT__');cam=scene.camera
    if root is None or cam is None:raise ValueError('reference requires tracked root and scene camera')
    T=root.matrix_world.copy();worst=0.;projection_worst=0.
    from mathutils import Matrix,Vector
    from bpy_extras.object_utils import world_to_camera_view
    W,H=data['size'];focal=data['camera']['f_px'];cx,cy=data['camera']['principal_bottom_left_px']
    for f,row in data['frames'].items():
        scene.frame_set(int(f));bpy.context.view_layer.update();expected=T@Matrix(row['cam2recon'])
        worst=max(worst,max(abs(cam.matrix_world[i][j]-expected[i][j]) for i in range(4) for j in range(4)))
        for x,y,z in ((-.5,-.3,-2),(.5,-.3,-2),(.5,.3,-2),(-.5,.3,-2)):
            uv=world_to_camera_view(scene,cam,expected@Vector((x,y,z)))
            got=(uv.x*W,(1-uv.y)*H);wanted=(-focal*x/z+cx,focal*y/z+H-cy)
            error=max(abs(got[i]-wanted[i]) for i in (0,1))
            if not math.isfinite(error):raise ValueError('nonfinite reference render projection')
            projection_worst=max(projection_worst,error)
    scale=root.get('__world_scale__')
    if isinstance(scale,str):scale=json.loads(scale)
    elif scale is not None:scale=scale.to_dict()
    inventory={'schema':'tracking-reference-scene-v1','blend':bpy.data.filepath,
      'objects':len(scene.objects),'meshes':sum(o.type=='MESH' for o in scene.objects),'lights':sum(o.type=='LIGHT' for o in scene.objects),
      'render':{'engine':scene.render.engine,'film_transparent':scene.render.film_transparent,
                'size':[scene.render.resolution_x,scene.render.resolution_y],'view_transform':scene.view_settings.view_transform},
      'fps_scene':scene.render.fps/scene.render.fps_base,'frame_range':[scene.frame_start,scene.frame_end],
      'camera':{'name':cam.name,'lens_mm':cam.data.lens,'sensor_width':cam.data.sensor_width,
                'constraints':[{'type':c.type,'mute':c.mute} for c in cam.constraints]},
      'recon_to_world':[list(r) for r in T],'world_scale':scale,'camera_follows_root_max_diff':worst,
      'render_projection_worst_px':projection_worst,
      'clip_video_sha256':sha256(data['clip_path']),
      'plane_source':'accepted reference world z=0; project convention, not physical ground truth'}
    if worst>1e-5:raise ValueError('reference camera does not follow root and solve')
    if projection_worst>.01:raise ValueError('reference render intrinsics differ from tracking export')
    write_json(out/'scene.json',inventory)


if __name__=='__main__':main()
