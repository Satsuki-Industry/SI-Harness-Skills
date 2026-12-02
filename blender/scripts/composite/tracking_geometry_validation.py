"""Validate a fixed camera solve with excluded feature identities.

--solve solve.json --observations observations.json --fit-frames A,B --out <new.json>
Only two declared image observations estimate EACH held-out test point. The
cameras/intrinsics remain fixed; all other observed frames are checks. No point
or observation is removed for large projection residual or failed cheirality.
This is geometric consistency, not external physical camera or scale truth.
"""
import argparse,json
from pathlib import Path
import numpy as np
from tracking_contract import heldout_feature,sha256,write_json
from tracking_model_diagnostics import validate_observations
from surface_geometry import intrinsics,triangulate,project,projection


def validate_geometry(solve,data,fit_frames):
    if solve.get('status')!='complete' or solve['config']['model']!='perspective':
        raise ValueError('complete perspective solve required; rotation-only depth is unavailable')
    if len(fit_frames)!=2 or len(set(fit_frames))!=2:
        raise ValueError('two distinct declared point-fit frames required')
    if list(solve['size'])!=list(data['size']) or list(solve['frame_range'])!=list(data['frame_range']):
        raise ValueError('solve/observation coordinate scope mismatch')
    trains=set(solve['train_ids']);heldout=set(solve['heldout_ids'])
    if trains & heldout or any(heldout_feature(i) for i in trains) or any(not heldout_feature(i) for i in heldout):
        raise ValueError('training/test identity leakage')
    points=validate_observations(data);K,dist=intrinsics(solve['camera'],data['size']);poses=solve['frames']
    if any(str(f) not in poses for f in fit_frames):raise ValueError('point-fit camera unavailable')
    if any(abs(k)>1e-10 for k in solve['camera']['k']):raise ValueError('point triangulation requires undistorted observations')
    first,last=data['frame_range'];fits=[];tests=[]
    for track in points:
        if track['name'] not in heldout:continue
        r={'id':track['name'],'point_fit_frames':fit_frames}
        obs=track['xy'];record=dict(track)
        try:
            if any(f not in obs for f in fit_frames):raise ValueError('point-fit observation missing')
            X,parallax=triangulate([(f,obs[f]) for f in fit_frames],poses,K)
            if not np.isfinite(X).all():raise ValueError('nonfinite triangulation')
            if any((projection(poses[str(f)]['cam2recon'])@np.r_[X,1])[2]<=0 for f in fit_frames):
                raise ValueError('negative depth at point-fit camera')
            r.update(point=X.tolist(),parallax_deg=float(parallax));record['point']=X
        except ValueError as exc:r['error']=str(exc);record['point']=None
        fits.append(r);tests.append(record)
    rows=[]
    for f in range(first,last+1):
        if f in fit_frames:rows.append({'frame':f,'role':'point_fit','independent':False});continue
        r={'frame':f,'role':'check','passed':False,'observations':[]}
        if str(f) not in poses:r['error']='camera missing';rows.append(r);continue
        errors=[];pixels=[];invalid=[]
        for track in tests:
            if f not in track['xy']:continue
            row={'id':track['name'],'observed':track['xy'][f]}
            try:
                if track['point'] is None:raise ValueError('test point geometry unavailable')
                xy=project([track['point']],poses[str(f)]['cam2recon'],K,dist)[0]
                error=float(np.linalg.norm(xy-track['xy'][f]));row.update(predicted=xy.tolist(),error_px=error)
                errors.append(error);pixels.append(track['xy'][f])
            except ValueError as exc:row['error']=str(exc);invalid.append(track['name'])
            r['observations'].append(row)
        r.update(checked_points=len(r['observations']),scored_points=len(errors),invalid_point_ids=invalid,
                 median_px=float(np.median(errors)) if errors else None,p95_px=float(np.percentile(errors,95)) if errors else None)
        # Geometry failures stay failures, never disappear from the error distribution.
        r['passed']=bool(len(errors)>=12 and not invalid and r['median_px']<=3 and r['p95_px']<=8)
        rows.append(r)
    checks=[r for r in rows if r['role']=='check'];passed=[r['frame'] for r in checks if r['passed']]
    return {'schema':'fixed-camera-excluded-feature-check-v1','point_fit_frames':fit_frames,'rows':rows,'point_fits':fits,
            'eligible_heldout_ids':sorted(heldout),'triangulated_points':sum('point' in r for r in fits),
            'checked_frames':len(checks),'passed_frames':passed,'failed_frames':[r['frame'] for r in checks if not r['passed']],
            'all_check_frames_passed':len(passed)==len(checks),'production_ready':False,
            'limits':'Two declared frames fit test-point geometry only. Cameras never fit held-out identities. Low triangulation parallax, missing geometry, bad depth or high residual remain failures. Point identity and static-scene semantics are not physical ground truth; no metric scale, unique camera or product height approval.'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('solve','observations','fit-frames','out'):ap.add_argument('--'+n,required=True)
    a=ap.parse_args();out=Path(a.out)
    if out.exists():raise ValueError('new output required')
    d=json.loads(Path(a.solve).read_text(encoding='utf-8'));obs=json.loads(Path(a.observations).read_text(encoding='utf-8'))
    if d['observations_sha256']!=sha256(a.observations):raise ValueError('observations changed since solve')
    result=validate_geometry(d,obs,[int(f) for f in a.fit_frames.split(',')]);result.update(solve_sha256=sha256(a.solve),observations_sha256=sha256(a.observations),script_sha256=sha256(__file__))
    write_json(out,result);print({k:result[k] for k in ('triangulated_points','checked_frames','all_check_frames_passed')},flush=True)
if __name__=='__main__':main()
