"""Blender: fresh one-pass solve from externally measured 2D observations.

--video <frame-identical CFR proxy> --observations observations.json --outdir <empty>
[--roi x0,y0,x1,y1] [--focal-mm 35] [--model perspective|tripod]
Stable held-out identities are NEVER imported into the solver. No retry, no
error-based cleaning, no test-guided point selection, no interpolation.
"""
import argparse,json,math,sys,time,uuid
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clip_context
from tracking_contract import heldout_feature,sha256,write_json,fresh_solve,frame_gate


def select_training(data,roi,max_tracks,min_coverage):
    reference=data['reference_frame'];first,last=data['frame_range'];W,H=data['size']
    if not 0<min_coverage<=1 or max_tracks<8:raise ValueError('coverage in (0,1] and >=8 training cap required')
    x0,y0,x1,y1=roi
    if not 0<=x0<x1<=W or not 0<=y0<y1<=H:raise ValueError('invalid ROI')
    candidates=[];seen=set();test_ids=[]
    for track in data['tracks']:
        name=track['name'];obs={}
        if not isinstance(name,str) or not name or name in seen:raise ValueError('unique track identity required')
        seen.add(name)
        for frame,x,y in track['observations']:
            if int(frame)!=frame or not first<=frame<=last or frame in obs or not all(math.isfinite(v) for v in (x,y)):
                raise ValueError('invalid/duplicate observation')
            obs[int(frame)]=[float(x),float(y)]
        xy=obs.get(reference)
        if xy is None or not(x0<=xy[0]<=x1 and y0<=xy[1]<=y1):continue
        if heldout_feature(name):test_ids.append(name);continue
        if len(obs)<max(2,math.ceil((last-first+1)*min_coverage)):continue
        candidates.append((name,obs,xy))
    # Round-robin 6x4 image cells; deterministic reference coordinates, NOT fit error.
    cells={}
    for item in sorted(candidates,key=lambda r:r[0]):
        x,y=item[2];cell=(min(5,int((x-x0)/(x1-x0)*6)),min(3,int((y-y0)/(y1-y0)*4)))
        cells.setdefault(cell,[]).append(item)
    selected=[]
    while cells and len(selected)<max_tracks:
        for cell in sorted(list(cells)):
            selected.append(cells[cell].pop(0))
            if not cells[cell]:del cells[cell]
            if len(selected)==max_tracks:break
    return selected,test_ids


def main():
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('video','observations','outdir'):ap.add_argument('--'+name,required=True)
    ap.add_argument('--roi');ap.add_argument('--focal-mm',type=float,default=35.)
    ap.add_argument('--model',choices=('perspective','tripod'),default='perspective')
    ap.add_argument('--max-tracks',type=int,default=144);ap.add_argument('--min-coverage',type=float,default=.8)
    ap.add_argument('--refine',action='store_true');a=ap.parse_args(argv)
    out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('empty attempt directory required')
    if not math.isfinite(a.focal_mm) or a.focal_mm<=0:raise ValueError('positive finite focal required')
    obs_path=Path(a.observations).resolve();data=json.loads(obs_path.read_text(encoding='utf-8'))
    W,H=data['size'];first,last=data['frame_range'];roi=[float(x) for x in a.roi.split(',')] if a.roi else [0,0,W,H]
    selected,test_ids=select_training(data,roi,a.max_tracks,a.min_coverage)
    if len(selected)<8:
        out.mkdir(parents=True,exist_ok=True)
        write_json(out/'solve.json',{'schema':'external-observation-solve-v1','status':'insufficient_training_observations',
                  'error':'fewer than 8 eligible training tracks','eligible_train_ids':[t[0] for t in selected],
                  'heldout_ids':test_ids,'config':vars(a),'observations_sha256':sha256(obs_path),'video_sha256':sha256(a.video),
                  'production_ready':False,'limits':'No solve attempted; source scope remains unresolved.'})
        print('INSUFFICIENT_TRAINING_OBSERVATIONS',len(selected),flush=True)
        return
    out.mkdir(parents=True);began=time.monotonic();run_id=uuid.uuid4().hex
    result={'schema':'external-observation-solve-v1','run_id':run_id,'status':'running','config':vars(a),
            'observations_sha256':sha256(obs_path),'video_sha256':sha256(a.video),
            'train_ids':[t[0] for t in selected],'heldout_ids':test_ids,'production_ready':False,
            'world_orientation':'UNORIENTED','world_scale':'UNSCALED',
            'limits':'ROI is declared, not a certified static mask. Held-out features never enter solve. Rotation-only depth is not recovered. No product/physical camera acceptance.'}
    write_json(out/'solve.json',result)
    bpy.ops.wm.read_homefile(use_empty=True)
    scene=bpy.context.scene;clip=bpy.data.movieclips.load(str(Path(a.video).resolve()))
    reload_ctx=clip_context.acquire(clip)
    if reload_ctx is None:raise RuntimeError('no context to initialize movie metadata')
    try:
        with bpy.context.temp_override(**reload_ctx):
            if 'FINISHED' not in bpy.ops.clip.reload():raise RuntimeError('movie reload cancelled')
    finally:clip_context.release(reload_ctx)
    if list(clip.size)!=[W,H] or clip.frame_duration!=last-first+1 or first!=1:
        raise ValueError('proxy dimensions/frame count differ from observations')
    scene.frame_start=first;scene.frame_end=last;scene.render.fps=24;scene.render.fps_base=1.
    scene.render.resolution_x=W;scene.render.resolution_y=H;scene.render.resolution_percentage=100
    scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1.
    obj=clip.tracking.objects.active;settings=clip.tracking.settings
    settings.use_keyframe_selection=True;settings.use_tripod_solver=a.model=='tripod'
    settings.refine_intrinsics_focal_length=a.refine;settings.refine_intrinsics_principal_point=False
    settings.refine_intrinsics_radial_distortion=False;settings.refine_intrinsics_tangential_distortion=False
    tc=clip.tracking.camera;tc.focal_length=a.focal_mm;tc.k1=tc.k2=tc.k3=0.
    for name,observations,_ in selected:
        frames=sorted(observations);track=obj.tracks.new(name=name,frame=frames[0])
        for f in frames:
            marker=track.markers.find_frame(frame=f,exact=True) or track.markers.insert_frame(frame=f)
            marker.co=(observations[f][0]/W,1.-observations[f][1]/H);marker.mute=False
        # Missing source frames stay disabled; Blender must not interpolate gaps as measurements.
        for f in range(frames[0],frames[-1]+1):
            if f not in observations:
                marker=track.markers.find_frame(frame=f,exact=True) or track.markers.insert_frame(frame=f)
                marker.mute=True
        track.select=True
    ctx=clip_context.acquire(clip)
    if ctx is None:raise RuntimeError('no CLIP_EDITOR context')
    try:
        with bpy.context.temp_override(**ctx):recon=fresh_solve(bpy.ops.clip,obj)
        per_frame=[(int(c.frame),float(c.average_error)) for c in recon.cameras]
        result['gate']=frame_gate(per_frame,first,last,recon.is_valid)
        result['frames']={str(c.frame):{'cam2recon':[[float(v) for v in row] for row in c.matrix], 'error_px':float(c.average_error)} for c in recon.cameras}
        result['tracks']=[{'name':t.name,'has_bundle':bool(t.has_bundle),'point':list(t.bundle) if t.has_bundle else None,
                          'error_px':float(t.average_error)} for t in obj.tracks]
        result['camera']={'f_px':float(tc.focal_length_pixels),'f_mm':float(tc.focal_length),'sensor_width':float(tc.sensor_width),
                          'principal_bottom_left_px':list(tc.principal_point_pixels),'k':[float(tc.k1),float(tc.k2),float(tc.k3)],
                          'model':tc.distortion_model,'pixel_aspect':float(tc.pixel_aspect)}
        cam_data=bpy.data.cameras.new('DiagnosticCamera');cam=bpy.data.objects.new('DiagnosticCamera',cam_data);scene.collection.objects.link(cam)
        cam_data.sensor_width=float(tc.sensor_width);cam_data.lens=float(tc.focal_length);cam_data.sensor_fit='HORIZONTAL'
        con=cam.constraints.new(type='CAMERA_SOLVER');con.use_active_clip=False;con.clip=clip;scene.camera=cam
        scene['tracking_scope']='DIAGNOSTIC_UNORIENTED_UNSCALED';scene['production_ready']=False
        clip_context.release(ctx);ctx=None
        result['size']=[W,H];result['frame_range']=[first,last]
        result['blend']=str(out/'diagnostic.blend');bpy.ops.wm.save_as_mainfile(filepath=result['blend'])
        result['status']='complete'
    except Exception as exc:
        result.update(status='solver_failure',error=f'{type(exc).__name__}: {exc}');raise
    finally:
        clip_context.release(ctx);result['elapsed_s']=time.monotonic()-began;write_json(out/'solve.json',result)
    print('SOLVE',a.model,result['gate'],flush=True)

if __name__=='__main__':main()
