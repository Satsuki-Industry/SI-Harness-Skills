"""Diagnose observation reach, held-out homographies and fixed-plane compatibility.

--comparison comparison.json --plan plan.json --outdir <empty>
Original observations/gates stay intact. Diagnostic refits never save a blend.
"""
import argparse,shutil
from pathlib import Path
import cv2
import numpy as np
from tracking_contract import sha256,write_json
from surface_workflow import read,HERE,imwrite
from surface_observations import bundle_image,grid_features,match_regions
from surface_geometry import intrinsics,plane_transfer,refine
from tracking_reference import load_scoped_observations,safe_ids,measure_plane
from tracking_selection import verify_inputs,candidate_camera


def raw_matches(a,b,ra,rb):
    pa,da=grid_features(a,ra);pb,db=grid_features(b,rb)
    if da is None or db is None or min(len(da),len(db))<2:raise ValueError('insufficient texture')
    matcher=cv2.BFMatcher();f=matcher.knnMatch(da,db,k=2);r=matcher.knnMatch(db,da,k=2)
    reverse={m.queryIdx:m.trainIdx for m,n in r if m.distance<.7*n.distance}
    good=[m for m,n in f if m.distance<.7*n.distance and reverse.get(m.trainIdx)==m.queryIdx]
    return np.array([pa[m.queryIdx] for m in good]),np.array([pb[m.trainIdx] for m in good])


def heldout_h(a,b):
    """Split before RANSAC; test matches are never selected by the fitted H."""
    a=np.asarray(a,float);b=np.asarray(b,float)
    if len(a)<24 or a.shape!=(len(a),2) or b.shape!=a.shape or not np.isfinite([a,b]).all():
        raise ValueError('need >=24 finite raw correspondences for split H diagnostic')
    order=np.lexsort((a[:,1],a[:,0]));train=order[::2];test=order[1::2]
    cv2.setRNGSeed(0);H,inliers=cv2.findHomography(a[train],b[train],cv2.RANSAC,3.,maxIters=3000,confidence=.995)
    if H is None:raise ValueError('training H failed')
    predicted=cv2.perspectiveTransform(a[test].reshape(-1,1,2),H).reshape(-1,2)
    error=np.linalg.norm(predicted-b[test],axis=1)
    if not np.isfinite(error).all():raise ValueError('nonfinite held-out H error')
    return {'train_n':len(train),'test_n':len(test),'train_inliers':int(inliers.sum()),
            'test_median_px':float(np.median(error)),'test_p95_px':float(np.percentile(error,95)),
            'test_fraction_within_3px':float(np.mean(error<=3)),'H':H.tolist(),
            'limits':'Raw reciprocal matches, split before robust estimation; feature correspondence is not physical truth.'}


def fit_plane(seed,data,K,observations):
    if len(observations)<2:raise ValueError('at least two training frame pairs required')
    for row in observations:
        if row.get('error') or row['n']<12 or row['spread_fraction']<.1:raise ValueError('insufficient plane training support')
    n=np.asarray(seed['n_recon']);point=np.asarray(seed['plane_through_point_recon']);d=float(n@point)
    if abs(d)<1e-8:raise ValueError('plane parameterization is singular at reconstruction origin')
    def residual(q):
        if np.linalg.norm(q)<1e-8:return np.full(sum(2*r['n'] for r in observations),1e5)
        try:
            return np.concatenate([(plane_transfer(np.array([m['a'] for m in row['matches']]),
                     data['frames'][str(row['reference_frame'])]['cam2recon'],data['frames'][str(row['frame'])]['cam2recon'],
                     q,q/(q@q),K)-np.array([m['b'] for m in row['matches']])).ravel() for row in observations])
        except ValueError:return np.full(sum(2*r['n'] for r in observations),1e5)
    result=refine(residual,n/d);q=result.x
    if not result.success or not np.isfinite(q).all() or np.linalg.norm(q)<1e-8:raise ValueError('plane refit failed')
    J=np.column_stack([(residual(q+np.eye(3)[j]*1e-5)-residual(q-np.eye(3)[j]*1e-5))/2e-5 for j in range(3)])
    sv=np.linalg.svd(J,compute_uv=False);condition=float(sv[0]/max(sv[-1],1e-12))
    if condition>=1e4:raise ValueError('ill-conditioned plane refit')
    return {'n_recon':(q/np.linalg.norm(q)).tolist(),'plane_through_point_recon':(q/(q@q)).tolist(),
            'training_condition':condition,'training_pair_ids':[r['id'] for r in observations],
            'production_ready':False}


def validate_recipe(recipe,pairs):
    train=recipe['fit_pair_ids'];checks=recipe['check_pair_ids']
    if len(set(train))!=len(train) or len(set(checks))!=len(checks) or set(train)&set(checks):raise ValueError('unique disjoint fit/check pairs required')
    if len(train)<2 or len(checks)<2 or not set(train+checks)<=set(pairs):raise ValueError('insufficient or unknown recipe pairs')
    used={f for i in train for f in (pairs[i]['reference_frame'],pairs[i]['frame'])}
    if any(pairs[i]['frame'] in used for i in checks):raise ValueError('check target frame leaked into fitting')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('comparison','plan','outdir'):ap.add_argument('--'+key,required=True)
    a=ap.parse_args();plan=read(a.plan);comparison=read(a.comparison);out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('empty diagnostic output required')
    if sha256(a.comparison)!=plan['comparison_sha256']:raise ValueError('diagnostic comparison identity mismatch')
    verify_inputs(comparison);obs,bundle,root,pack,_=load_scoped_observations(comparison['observations'])
    if plan['video_sha256']!=obs['video_sha256']:raise ValueError('diagnostic video mismatch')
    safe_ids([p['id'] for p in plan['pairs']]);safe_ids([p['id'] for p in plan['refits']])
    available={r['frame'] for r in bundle['images']};declared={p['id']:p for p in plan['pairs']}
    for pair in plan['pairs']:
        if pair['reference_frame']==pair['frame'] or not {pair['reference_frame'],pair['frame']}<=available:
            raise ValueError('diagnostic pair needs two available distinct frames')
    for recipe in plan['refits']:validate_recipe(recipe,declared)
    out.mkdir(parents=True,exist_ok=True);rows={}
    for pair in plan['pairs']:
        ra=pair['reference_roi'];rb=pair['target_roi'];ref=bundle_image(bundle,root,pair['reference_frame']);target=bundle_image(bundle,root,pair['frame'])
        try:
            row=match_regions(ref,target,ra,rb);row.update(pair)
        except ValueError as error:row=dict(pair,error=str(error),matches=[],n=0,spread_fraction=0.)
        try:row['heldout_h']=heldout_h(*raw_matches(ref,target,ra,rb))
        except ValueError as error:row['heldout_h']={'error':str(error)}
        rows[pair['id']]=row
    results=[]
    for entry in comparison['results']:
        if entry['mode']!='common_inner_plane' or 'surface' not in entry:continue
        data=candidate_camera(entry,obs);K,dist=intrinsics(data['camera'],data['size'])
        if any(abs(k)>1e-10 for k in dist):raise ValueError('zero-distortion diagnostic space required')
        models=[('frozen',entry['surface'],list(rows),[])]
        for recipe in plan['refits']:
            try:
                surface=fit_plane(entry['surface'],data,K,[rows[i] for i in recipe['fit_pair_ids']])
                models.append((recipe['id'],surface,recipe['check_pair_ids'],recipe['fit_pair_ids']))
            except ValueError as error:results.append({'candidate':entry['candidate'],'model':recipe['id'],'error':str(error)})
        for label,surface,check_ids,training_ids in models:
            measured=[]
            for i in training_ids+check_ids:
                observation=rows[i]
                try:
                    if observation.get('error'):raise ValueError(observation['error'])
                    value=measure_plane(surface,data,K,observation)
                except ValueError as error:value={'error':str(error),'passed':False}
                value.update(pair_id=i,role='fit' if i in training_ids else 'check');measured.append(value)
            results.append({'candidate':entry['candidate'],'model':label,'surface':surface,'rows':measured,
                            'production_ready':False})
    verify_inputs(comparison)
    shutil.copy2(a.plan,out/'plan.json')
    sources=('plane_diagnostics.py','surface_geometry.py','surface_observations.py','tracking_reference.py','tracking_selection.py')
    for name in sources:shutil.copy2(HERE/name,out/name)
    result={'schema':'plane-diagnostics-v1','comparison':str(Path(a.comparison).resolve()),'comparison_sha256':sha256(a.comparison),
            'plan':str(out/'plan.json'),'plan_sha256':sha256(out/'plan.json'),'observations':rows,'results':results,
            'script_sha256':{n:sha256(HERE/n) for n in sources},'production_ready':False,
            'limits':'Local reanchoring changes observation coverage; refits have explicit held-out targets; no physical or continuous-time truth.'}
    write_json(out/'diagnostics.json',result);print(out/'diagnostics.json')


if __name__=='__main__':main()
