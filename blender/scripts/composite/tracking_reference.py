"""Capture an accepted project reference and compare candidates by declared scope.

capture --pack pack.json --blend reference.blend --outdir <empty> --blender <exe>
measure --bundle bundle.json --plan scope-plan.json
compare --observations observations.json --candidates candidates.json

Local failures never erase an earlier project gate. Scoped support is separate
from production acceptance, camera uniqueness, lighting and volumetric accuracy.
"""
import argparse,json,re,shutil,uuid
from pathlib import Path
import cv2
import numpy as np
from surface_workflow import read,load_pack,blender,HERE,imwrite
from surface_observations import load_bundle,bundle_image,match_regions
from surface_geometry import (intrinsics,plane_transfer,camera_projection_check,fit_surface,fit_planar_patch)
from tracking_contract import write_json,sha256,frame_gate


def safe_ids(names):
    if not names or any(not isinstance(n,str) or not re.fullmatch(r'[A-Za-z0-9_-]+',n) for n in names) or len(set(names))!=len(names):
        raise ValueError('unique safe identifiers required')


def fit_identity(fit,pack,path):
    if fit.get('pack_id')!=pack['pack_id'] or fit.get('pack_sha256')!=sha256(path):
        raise ValueError('plane fit belongs to different or changed pack')


def reference_plane(T):
    T=np.asarray(T,float)
    if T.shape!=(4,4) or not np.isfinite(T).all():raise ValueError('finite 4x4 reference transform required')
    if np.max(abs(T[3]-[0,0,0,1]))>1e-10:raise ValueError('affine reference transform required')
    scales=np.linalg.norm(T[:3,:3],axis=0)
    if min(scales)<=0 or np.max(scales)-np.min(scales)>1e-5*max(scales):raise ValueError('reference must use positive uniform scale')
    rotation=T[:3,:3]/scales
    if np.linalg.det(rotation)<0 or np.max(abs(rotation.T@rotation-np.eye(3)))>1e-5:
        raise ValueError('reference transform must be a proper similarity')
    normal=T[:3,:3].T@np.array([0.,0.,1.]);normal/=np.linalg.norm(normal)
    point=np.linalg.solve(T,np.array([0.,0.,0.,1.]))[:3]
    return {'n_recon':normal.tolist(),'plane_through_point_recon':point.tolist(),
            'source':'accepted_reference_world_z0','physical_truth':False}


def scoped_verdict(rows,required,frames):
    safe_ids(required)
    if len(frames)<2 or len(set(frames))!=len(frames) or any(type(f)!=int or f<1 for f in frames):
        raise ValueError('at least two unique positive integer check frames required')
    if rows:safe_ids(list(dict.fromkeys(r['scope'] for r in rows)))
    identities=[(r['scope'],r['frame']) for r in rows]
    if len(set(identities))!=len(identities):raise ValueError('duplicate scope/frame results')
    available={r['scope'] for r in rows}
    summaries={}
    for name in sorted(available|set(required)):
        selected=[r for r in rows if r['scope']==name]
        complete={r['frame'] for r in selected}==set(frames)
        passed=complete and all(r.get('passed') is True for r in selected)
        summaries[name]={'complete':complete,'passed':passed,'required':name in required}
    required_pass=all(summaries[n]['passed'] for n in required)
    return {'status':'scoped_observations_passed' if required_pass else 'required_scope_failed',
            'required_scopes':list(required),'scopes':summaries,'required_scopes_passed':required_pass,
            'all_measured_scopes_passed':bool(summaries and all(r['passed'] for r in summaries.values())),
            'production_ready':False,'height_validation':'needs_external_reference'}


def measure_plane(surface,data,K,row):
    matches=row['matches']
    if len(matches)<12 or not np.isfinite(row['spread_fraction']) or row['spread_fraction']<.1:
        raise ValueError('insufficient spatial observations')
    a=np.array([m['a'] for m in matches]);b=np.array([m['b'] for m in matches])
    if a.shape!=(len(matches),2) or b.shape!=a.shape or not np.isfinite([a,b]).all():
        raise ValueError('finite two-dimensional matches required')
    if str(row['frame']) not in data['frames'] or str(row['reference_frame']) not in data['frames']:
        raise ValueError('missing comparison camera')
    projected=plane_transfer(a,data['frames'][str(row['reference_frame'])]['cam2recon'],
          data['frames'][str(row['frame'])]['cam2recon'],np.array(surface['n_recon']),np.array(surface['plane_through_point_recon']),K)
    errors=np.linalg.norm(projected-b,axis=1)
    if not np.isfinite(errors).all():raise ValueError('nonfinite plane projection')
    median=float(np.median(errors));p95=float(np.percentile(errors,95))
    return {'scope':row['scope'],'frame':row['frame'],'n':len(matches),'spread_fraction':row['spread_fraction'],
            'median_px':median,'p95_px':p95,'passed':bool(len(matches)>=12 and row['spread_fraction']>=.1 and median<=3 and p95<=8),
            'predictions':projected.tolist()}


def capture(a):
    pack,root=load_pack(a.pack);source=Path(a.blend).resolve();out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('empty reference capture directory required')
    before=sha256(source);out.mkdir(parents=True,exist_ok=True)
    status={'schema':'tracking-reference-v1','status':'capturing','source_blend':str(source),'source_sha256':before,
            'pack':str(Path(a.pack).resolve()),'pack_sha256':sha256(a.pack),'video_sha256':pack['hashes']['video'],
            'source_role':'existing composite scene; read only','production_ready':False}
    write_json(out/'reference.json',status)
    blender(a.blender,source,'tracking_reference_bridge.py',['--outdir',out],out/'capture.log')
    if sha256(source)!=before:raise ValueError('source reference changed during read-only capture')
    scene=read(out/'scene.json');data=read(out/'cameras.json')
    if scene['clip_video_sha256']!=pack['hashes']['video']:raise ValueError('reference uses different media')
    if data['size']!=pack['size'] or data['frame_start']!=1 or pack['source_offset']!=0:
        raise ValueError('reference comparison currently requires common full-clip frame mapping')
    K,dist=intrinsics(data['camera'],data['size'])
    if any(abs(k)>1e-10 for k in dist):raise ValueError('reference requires zero distortion in shared pixel space')
    check=camera_projection_check(data,K,dist)
    if not check['passed']:raise ValueError('reference projection convention failed')
    plane=reference_plane(scene['recon_to_world'])
    frames=sorted((int(f),r['error_px']) for f,r in data['frames'].items())
    gate=frame_gate(frames,data['frame_start'],data['frame_start']+data['frame_count']-1)
    status.update(status='captured',source_unchanged=True,pack_id=pack['pack_id'],cameras=str(out/'cameras.json'),
      cameras_sha256=sha256(out/'cameras.json'),scene=str(out/'scene.json'),scene_sha256=sha256(out/'scene.json'),
      plane=plane,gate=gate,coordinate_check=check,
      script_sha256={n:sha256(HERE/n) for n in ('tracking_reference.py','tracking_reference_bridge.py','surface_blender_bridge.py','tracking_contract.py')})
    write_json(out/'reference.json',status);print(out/'reference.json')


def measure(a):
    bundle,root,pack,_=load_bundle(a.bundle);plan=read(a.plan)
    if plan['pack_id']!=pack['pack_id'] or plan['space']!=pack['space']:raise ValueError('scope plan identity mismatch')
    frames=plan['frames'];reference=plan['reference_frame'];scopes=plan['scopes']
    names=[s['id'] for s in scopes]
    safe_ids(names)
    if not set(plan['required_scopes'])<=set(names):raise ValueError('invalid required scope names')
    scoped_verdict([],plan['required_scopes'],frames)
    if reference in frames:raise ValueError('self-match is not validation')
    out=root/'scoped-observations'/uuid.uuid4().hex;out.mkdir(parents=True)
    shutil.copy2(a.plan,out/'scope_plan.json');shutil.copy2(__file__,out/'measurement_source.py')
    shutil.copy2(HERE/'surface_observations.py',out/'matcher_source.py')
    rows=[];ref=bundle_image(bundle,root,reference)
    for scope in scopes:
        for f in frames:
            target=bundle_image(bundle,root,f)
            try:
                row=match_regions(ref,target,scope['reference_roi'],scope['target_roi'])
                row.update(scope=scope['id'],frame=f,reference_frame=reference,reference_roi=scope['reference_roi'])
            except ValueError as error:
                row={'scope':scope['id'],'frame':f,'reference_frame':reference,'error':str(error),'matches':[],'n':0,'spread_fraction':0.}
            rows.append(row)
    obs={'schema':'scoped-observations-v1','bundle':str(Path(a.bundle).resolve()),'bundle_sha256':sha256(a.bundle),
         'pack_id':pack['pack_id'],'space':pack['space'],'video_sha256':pack['hashes']['video'],
         'plan':str(out/'scope_plan.json'),'plan_sha256':sha256(out/'scope_plan.json'),
         'measurement_source':str(out/'measurement_source.py'),'measurement_sha256':sha256(out/'measurement_source.py'),
         'matcher_source':str(out/'matcher_source.py'),'matcher_sha256':sha256(out/'matcher_source.py'),
         'frames':frames,'required_scopes':plan['required_scopes'],
         'rows':rows,'limits':'Same matched pixels for each candidate; not independent camera truth or a product-footprint gate.'}
    write_json(out/'observations.json',obs);print(out/'observations.json')


def load_scoped_observations(path):
    obs=read(path);bundle,root,pack,packroot=load_bundle(obs['bundle'])
    for value,digest in ((obs['bundle'],obs['bundle_sha256']),(obs['plan'],obs['plan_sha256']),
                         (obs['measurement_source'],obs['measurement_sha256'])):
        if sha256(value)!=digest:raise ValueError('scoped observation evidence changed')
    if 'matcher_source' in obs and sha256(obs['matcher_source'])!=obs['matcher_sha256']:
        raise ValueError('scoped matcher evidence changed')
    if obs['pack_id']!=pack['pack_id'] or obs['space']!=pack['space'] or obs['video_sha256']!=pack['hashes']['video']:
        raise ValueError('scoped observations belong to different media/space')
    scoped_verdict(obs['rows'],obs['required_scopes'],obs['frames'])
    return obs,bundle,root,pack,packroot


def compare(a):
    obs,bundle,root,pack,packroot=load_scoped_observations(a.observations);manifest=read(a.candidates)
    baseline=read(packroot/pack['cameras'])
    out=Path(a.observations).parent/'comparisons'/uuid.uuid4().hex;out.mkdir(parents=True)
    if not manifest.get('candidates'):raise ValueError('candidate list cannot be empty')
    names=[c['id'] for c in manifest['candidates']]
    safe_ids(names)
    results=[];files={str(Path(a.candidates).resolve()):sha256(a.candidates),
                      str(Path(a.observations).resolve()):sha256(a.observations)}
    for source in ('tracking_reference.py','surface_geometry.py','surface_observations.py','tracking_contract.py'):
        shutil.copy2(HERE/source,out/source)
    training=manifest.get('common_plane_training')
    if training:
        fit=read(training);measurements=read(fit['measurements']);pairs_path=Path(training).parent/'fit_patch_observations.json'
        pairs=read(pairs_path)
        used_frames=set(fit['fit_frames'])|{f for p in pairs for f in (p['frame'],p['reference_frame'])}
        if set(obs['frames'])&used_frames:raise ValueError('comparison frames overlap common plane training')
        fit_identity(fit,pack,bundle['pack'])
        for p in (training,fit['measurements'],pairs_path):files[str(Path(p).resolve())]=sha256(p)
    for candidate in manifest['candidates']:
        name=candidate['id'];reference=None
        if 'reference' in candidate:
            reference=read(candidate['reference'])
            if reference['status']!='captured' or reference['video_sha256']!=obs['video_sha256']:
                raise ValueError('unusable or different-media reference')
            if sha256(reference['source_blend'])!=reference['source_sha256']:raise ValueError('reference source changed')
            data_path=reference['cameras'];plane=reference['plane']
            for key in ('cameras','scene'):
                if sha256(reference[key])!=reference[key+'_sha256']:raise ValueError('reference capture changed')
            files[str(Path(candidate['reference']).resolve())]=sha256(candidate['reference'])
        else:
            candidate_pack,cr=load_pack(candidate['pack'])
            if candidate_pack['hashes']['video']!=obs['video_sha256'] or candidate_pack['space']!=obs['space']:
                raise ValueError('candidate media or coordinate space mismatch')
            if candidate_pack['source_offset']!=0:raise ValueError('candidate clip offset unsupported')
            data_path=cr/candidate_pack['cameras'];plane=read(candidate['fit']) if candidate.get('fit') else None
            if plane:fit_identity(plane,candidate_pack,candidate['pack'])
            elif not training:raise ValueError('candidate requires configured plane or common training')
            files[str(Path(candidate['pack']).resolve())]=sha256(candidate['pack'])
            if plane:files[str(Path(candidate['fit']).resolve())]=sha256(candidate['fit'])
        data=read(data_path);files[str(Path(data_path).resolve())]=sha256(data_path)
        if data['size']!=pack['size'] or data['frame_start']!=1 or data['frame_count']!=baseline['frame_count']:
            raise ValueError('candidate size or full-clip frame mapping mismatch')
        K,dist=intrinsics(data['camera'],data['size'])
        if any(abs(k)>1e-10 for k in dist):raise ValueError('shared pixels require zero-distortion candidates')
        gate=frame_gate([(int(f),r['error_px']) for f,r in data['frames'].items()],1,data['frame_count'])
        coordinate=camera_projection_check(data,K,dist)
        modes=[('as_configured',plane)] if plane else []
        common_error=None
        if training:
            try:
                common=fit_planar_patch(fit_surface(measurements,data,K),pairs,measurements,data,K)
                if not common['patch_fit_passed']:raise ValueError('common plane fitting did not pass')
                modes.append(('common_inner_plane',common))
            except (ValueError,KeyError) as error:common_error=str(error)
        if not modes:
            results.append({'candidate':name,'mode':'common_inner_plane','error':common_error,
                            'scope_result':scoped_verdict([],obs['required_scopes'],obs['frames'])})
        for mode,surface in modes:
            rows=[]
            for observation in obs['rows']:
                try:
                    if observation.get('error'):raise ValueError(observation['error'])
                    row=measure_plane(surface,data,K,observation)
                    if gate['verdict'] not in ('PASS','REVIEW') or not coordinate['passed']:row['passed']=False
                except ValueError as error:
                    row={'scope':observation['scope'],'frame':observation['frame'],'passed':False,'error':str(error)}
                rows.append(row)
            verdict=scoped_verdict(rows,obs['required_scopes'],obs['frames'])
            result={'candidate':name,'mode':mode,'origin':candidate.get('origin','declared candidate'),
                    'candidate_input':candidate,'camera_file':str(Path(data_path).resolve()),'camera_sha256':sha256(data_path),
                    'tracks':len(data['tracks']),'gate':gate,'coordinate_check':coordinate,'scope_result':verdict,
                    'rows':rows,'surface':surface,'common_fit_error':common_error,'historical_gate_replaced':False}
            results.append(result)
            for observation,row in zip(obs['rows'],rows):
                if 'predictions' not in row:continue
                image=bundle_image(bundle,root,observation['frame'])
                for m,p in zip(observation['matches'],row['predictions']):
                    if np.max(np.abs(p))>1e7:continue
                    q=tuple(np.round(m['b']).astype(int));p=tuple(np.round(p).astype(int))
                    cv2.circle(image,q,3,(0,255,0),1);cv2.drawMarker(image,p,(0,0,255),cv2.MARKER_CROSS,7,1)
                label='%s / %s / %s'%(name,mode,observation['scope'])
                cv2.putText(image,label,(20,30),cv2.FONT_HERSHEY_SIMPLEX,.65,(0,220,255),2)
                imwrite(out/('%s_%s_%s_%04d.png'%(name,mode,observation['scope'],row['frame'])),image)
    for path,digest in files.items():
        if sha256(path)!=digest:raise ValueError('comparison input changed during evaluation')
    result={'schema':'tracking-reference-comparison-v1','observations':str(Path(a.observations).resolve()),
      'candidate_ids':names,'source_range':[1,baseline['frame_count']],
      'observations_sha256':sha256(a.observations),'input_sha256':files,'results':results,
      'script_sha256':{n:sha256(HERE/n) for n in ('tracking_reference.py','surface_geometry.py','surface_observations.py','tracking_contract.py')},
      'runtime':{'opencv':cv2.__version__,'numpy':np.__version__},
      'production_ready':False,'limits':'Regional planar observation support; original project gates preserved; no physical height/lighting/occlusion acceptance'}
    write_json(out/'comparison.json',result)
    print(json.dumps([{'candidate':r['candidate'],'mode':r['mode'],'scopes':r['scope_result']['scopes']} for r in results],indent=2))
    print(out/'comparison.json')


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('capture')
    for n in ('pack','blend','outdir','blender'):q.add_argument('--'+n,required=True)
    q=sub.add_parser('measure')
    for n in ('bundle','plan'):q.add_argument('--'+n,required=True)
    q=sub.add_parser('compare')
    for n in ('observations','candidates'):q.add_argument('--'+n,required=True)
    a=p.parse_args();{'capture':capture,'measure':measure,'compare':compare}[a.command](a)


if __name__=='__main__':main()
