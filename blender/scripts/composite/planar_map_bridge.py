"""Blender-only diagnostic camera export; never overwrite its opened input.

--map map.json --out diagnostic.blend --report audit.json
Map assumptions and failed observations remain attached; no production acceptance.
"""
import argparse,json,sys
from pathlib import Path
import bpy
from mathutils import Matrix,Vector
from bpy_extras.object_utils import world_to_camera_view
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tracking_contract import sha256,write_json


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('map','out','report'):ap.add_argument('--'+key,required=True)
    a=ap.parse_args(sys.argv[sys.argv.index('--')+1:]);target=Path(a.out).resolve()
    source=Path(bpy.data.filepath).resolve()
    if source==target or target.exists():raise ValueError('new diagnostic output required; never overwrite opened source')
    initial=sha256(source);data=json.loads(Path(a.map).read_text(encoding='utf-8'))
    if data['schema']!='conditional-planar-map-v1' or not data['frames']:raise ValueError('need a nonempty conditional map')
    scene=bpy.context.scene;W,H=data['size'];camdata=bpy.data.cameras.new('__PLANAR_MAP_DIAGNOSTIC_CAMERA__')
    cam=bpy.data.objects.new(camdata.name,camdata);scene.collection.objects.link(cam);scene.camera=cam
    camdata.sensor_fit='HORIZONTAL';camdata.sensor_width=35.;camdata.lens=data['camera']['f_px']*35/W
    cx,cy=data['camera']['principal_bottom_left_px'];camdata.shift_x=(W/2-cx)/W;camdata.shift_y=(H/2-cy)/W
    # Deliberately keep reconstruction units. This is a camera diagnostic, not a
    # metric/Z-up production delivery. No invented real-world scale is attached.
    scene.render.resolution_x=W;scene.render.resolution_y=H;scene.render.resolution_percentage=100
    scene.frame_start=1;scene.frame_end=max(map(int,data['frames']));scene.render.fps=round(data['fps']);scene.render.fps_base=scene.render.fps/data['fps']
    cam.rotation_mode='QUATERNION';previous=None
    for f,row in sorted(data['frames'].items(),key=lambda r:int(r[0])):
        M=Matrix(row['cam2recon']);q=M.to_quaternion()
        if previous is not None and previous.dot(q)<0:q.negate()
        previous=q.copy();cam.location=M.translation;cam.rotation_quaternion=q
        cam.keyframe_insert('location',frame=int(f));cam.keyframe_insert('rotation_quaternion',frame=int(f))
    surface=data['surface'];A=Vector(surface['far_corners_recon'][0]);B=Vector(surface['far_corners_recon'][1]);n=Vector(surface['n_recon']).normalized()
    sideways=(B-A).normalized();towards=n.cross(sideways).normalized();mid=(A+B)/2;half=(B-A).length/2
    points=[mid+sideways*(half*s)+towards*(half*t) for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))]
    mesh=bpy.data.meshes.new('__MAP_ASSUMED_PLANE__');mesh.from_pydata(points,[(0,1),(1,2),(2,3),(3,0)],[])
    grid=bpy.data.objects.new(mesh.name,mesh);scene.collection.objects.link(grid)
    worst=0.;pose_worst=0.;focal=data['camera']['f_px']
    for f,row in data['frames'].items():
        scene.frame_set(int(f));bpy.context.view_layer.update();M=Matrix(row['cam2recon'])
        pose_worst=max(pose_worst,max(abs(cam.matrix_world[i][j]-M[i][j]) for i in range(4) for j in range(4)))
        for point in points:
            local=M.inverted()@point
            if local.z>=-1e-6:raise ValueError('diagnostic plane point behind camera')
            expected=(-focal*local.x/local.z+cx,focal*local.y/local.z+H-cy)
            uv=world_to_camera_view(scene,cam,point);got=(uv.x*W,(1-uv.y)*H)
            worst=max(worst,max(abs(got[i]-expected[i]) for i in (0,1)))
    if worst>.01 or pose_worst>1e-5:raise ValueError('diagnostic Blender camera disagrees with map matrices/intrinsics')
    scene['__conditional_planar_map__']=json.dumps({'map_sha256':sha256(a.map),'production_ready':False,
        'scale':'unscaled reconstruction units','orientation':'source reconstruction frame','map_assumption':True,
        'observed_pass_count':data['checked_pass_count'],'pose_count':data['pose_count']})
    scene.frame_set(data['reference_frame']);target.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target))
    if sha256(source)!=initial:raise ValueError('opened input changed')
    write_json(a.report,{'passed':True,'diagnostic_only':True,'production_ready':False,'pose_count':len(data['frames']),
                        'pose_max_diff':pose_worst,'render_projection_max_px':worst,'source_unchanged':True,
                        'map_sha256':sha256(a.map),'blend':str(target),'blend_sha256':sha256(target),
                        'limits':'Unscaled/unoriented conditional map camera; failed input observations preserved; no physical height acceptance.'})


if __name__=='__main__':main()
