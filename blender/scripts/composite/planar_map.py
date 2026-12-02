"""Conditional fixed-plane camera resection with stable held-out feature IDs.

--comparison comparison.json --plan plan.json --outdir <empty>
The map assumes the supplied plane and intrinsics. No physical truth or blend save.
"""
import argparse,hashlib,shutil
from pathlib import Path
import cv2
import numpy as np
from surface_workflow import read,load_pack,HERE,imwrite
from surface_observations import grid_features
from surface_geometry import intrinsics,CV_FROM_BL
from tracking_reference import load_scoped_observations,safe_ids
from tracking_selection import verify_inputs,candidate_camera
from tracking_contract import sha256,write_json


def plane_frame(surface):
    n=np.asarray(surface['n_recon'],float);point=np.asarray(surface['plane_through_point_recon'],float)
    if n.shape!=(3,) or point.shape!=(3,) or not np.isfinite([n,point]).all() or abs(np.linalg.norm(n)-1)>1e-5:
        raise ValueError('finite unit plane normal required')
    axis=np.eye(3)[np.argmin(abs(n))];e1=np.cross(n,axis);e1/=np.linalg.norm(e1)
    return point,np.column_stack([e1,np.cross(n,e1),n])


def map_points(xy,pose,K,surface):
    point,E=plane_frame(surface);pose=np.asarray(pose,float);xy=np.asarray(xy,float)
    if pose.shape!=(4,4) or xy.shape!=(len(xy),2) or not np.isfinite(pose).all() or not np.isfinite(xy).all():
        raise ValueError('finite reference pose and pixels required')
    rays=np.c_[xy,np.ones(len(xy))]@np.linalg.inv(K).T@CV_FROM_BL[:3,:3]@pose[:3,:3].T
    n=E[:,2];den=rays@n
    if np.any(abs(den)<1e-8):raise ValueError('map ray parallel to plane')
    depth=(n@point-n@pose[:3,3])/den
    if np.any(depth<=0):raise ValueError('map points behind reference camera')
    local=(pose[:3,3]+depth[:,None]*rays-point)@E;local[:,2]=0
    return local


def pose_from_plane(X,xy,K,surface,reference_side,refine_pose=False):
    X=np.asarray(X,float);xy=np.asarray(xy,float)
    if X.shape!=(len(xy),3) or len(xy)<8 or not np.isfinite(X).all() or not np.isfinite(xy).all():
        raise ValueError('at least eight finite map correspondences required')
    if not np.isfinite(reference_side) or abs(reference_side)<1e-8:raise ValueError('finite nonzero camera side required')
    if np.max(abs(X[:,2]))>1e-6 or np.linalg.matrix_rank(X[:,:2]-X[:,:2].mean(axis=0))<2:
        raise ValueError('noncollinear planar map required')
    ok,rs,ts,*_=cv2.solvePnPGeneric(X,xy,K,None,flags=cv2.SOLVEPNP_IPPE)
    if not ok:raise ValueError('IPPE failed')
    choices=[];point,E=plane_frame(surface)
    for r,t in zip(rs,ts):
        if refine_pose:r,t=cv2.solvePnPRefineLM(X,xy,K,None,r.copy(),t.copy())
        R,_=cv2.Rodrigues(r);center=-R.T@t.ravel();depth=(X@R.T+t.ravel())[:,2]
        if min(depth)<=0 or center[2]*reference_side<=0:continue
        pred=cv2.projectPoints(X,r,t,K,None)[0].reshape(-1,2)
        error=float(np.mean(np.linalg.norm(pred-xy,axis=1)))
        if not np.isfinite(error):continue
        pose=np.eye(4);pose[:3,:3]=E@R.T@CV_FROM_BL[:3,:3];pose[:3,3]=point+E@center
        choices.append({'train_mean_px':error,'cam2recon':pose.tolist()})
    if not choices:raise ValueError('no same-side positive-depth pose')
    choices.sort(key=lambda r:r['train_mean_px'])
    return choices[0],choices


def stable_test(scope,xy):
    key='%s:%d:%d'%(scope,round(xy[0]*4),round(xy[1]*4))
    return bool(hashlib.sha256(key.encode('utf-8')).digest()[0]&1)


def reciprocal(da,db,ratio=.7):
    if not 0<ratio<1:raise ValueError('ratio must be between zero and one')
    if da is None or db is None or min(len(da),len(db))<2:return []
    matcher=cv2.BFMatcher();f=matcher.knnMatch(da,db,k=2);b=matcher.knnMatch(db,da,k=2)
    reverse={m.queryIdx:m.trainIdx for m,n in b if m.distance<ratio*n.distance}
    return [m for m,n in f if m.distance<ratio*n.distance and reverse.get(m.trainIdx)==m.queryIdx]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('comparison','plan','outdir'):ap.add_argument('--'+name,required=True)
    a=ap.parse_args();plan=read(a.plan);comparison=read(a.comparison);out=Path(a.outdir).resolve()
    initial={str(Path(p).resolve()):sha256(p) for p in (a.plan,a.comparison)}
    if out.exists() and any(out.iterdir()):raise ValueError('empty map experiment directory required')
    if sha256(a.comparison)!=plan['comparison_sha256']:raise ValueError('map comparison identity mismatch')
    verify_inputs(comparison);obs,_,_,pack,_=load_scoped_observations(comparison['observations'])
    safe_ids([s['id'] for s in plan['scopes']]);reference=plan['reference_frame'];ratio=plan.get('match_ratio',.7)
    if not 0<ratio<1:raise ValueError('ratio must be between zero and one')
    entries=[r for r in comparison['results'] if r['candidate']==plan['candidate'] and r['mode']=='common_inner_plane']
    if len(entries)!=1:raise ValueError('need exactly one common-plane seed')
    entry=entries[0];data=candidate_camera(entry,obs);source_pack,root=load_pack(entry['candidate_input']['pack'])
    K,dist=intrinsics(data['camera'],data['size']);surface=entry['surface'];W,H=data['size']
    if any(abs(k)>1e-10 for k in dist):raise ValueError('zero-distortion map experiment only')
    pose=np.array(data['frames'][str(reference)]['cam2recon']);point,E=plane_frame(surface)
    side=float((pose[:3,3]-point)@E[:,2])
    if abs(side)<1e-6:raise ValueError('reference camera lies on map plane')
    cap=cv2.VideoCapture(str(root/source_pack['video']));cap.set(cv2.CAP_PROP_POS_FRAMES,reference-1);ok,image=cap.read()
    if not ok:raise ValueError('map reference image unavailable')
    fps=cap.get(cv2.CAP_PROP_FPS);features=[]
    for scope in plan['scopes']:
        xy,desc=grid_features(image,scope['reference_roi'])
        features.append({'id':scope['id'],'xy':xy,'desc':desc,'object':map_points(xy,pose,K,surface),
                         'test':np.array([stable_test(scope['id'],p) for p in xy]),'roi':scope['reference_roi']})
    out.mkdir(parents=True,exist_ok=True);imwrite(out/'reference.png',image);cap.set(cv2.CAP_PROP_POS_FRAMES,0)
    rows=[];frames={}
    try:
        for f in range(1,data['frame_count']+1):
            ok,image=cap.read()
            if not ok:raise ValueError('source video truncated')
            if f==reference:
                frames[str(f)]={'cam2recon':pose.tolist(),'source':'fixed_reference_gauge'}
                rows.append({'frame':f,'anchor':True,'independently_validated':False});continue
            target,db=grid_features(image,[0,0,W,H]);groups=[]
            for feature in features:
                matches=reciprocal(feature['desc'],db,ratio);idx=np.array([m.queryIdx for m in matches],int)
                groups.append({'id':feature['id'],'a':feature['xy'][idx],'X':feature['object'][idx],
                               'b':np.array([target[m.trainIdx] for m in matches]).reshape(-1,2),
                               'test':feature['test'][idx],'roi':feature['roi']})
            try:
                train=[(g,i) for g in groups for i in np.where(~g['test'])[0]]
                if len(train)<12:raise ValueError('insufficient training matches')
                pa=np.array([g['a'][i] for g,i in train]);pb=np.array([g['b'][i] for g,i in train])
                cv2.setRNGSeed(0);_,mask=cv2.findHomography(pa,pb,cv2.RANSAC,3.,maxIters=3000,confidence=.995)
                if mask is None:raise ValueError('training-only H filter failed')
                kept=[r for r,k in zip(train,mask.ravel()) if k]
                counts={g['id']:sum(r[0]['id']==g['id'] for r in kept) for g in groups}
                if any(n<6 for n in counts.values()):raise ValueError('training lacks support in every scope')
                chosen,choices=pose_from_plane(np.array([g['X'][i] for g,i in kept]),np.array([g['b'][i] for g,i in kept]),K,surface,side,plan.get('refine_pose',False))
                current=np.array(chosen['cam2recon']);frames[str(f)]={'cam2recon':chosen['cam2recon'],'source':'planar_ippe'}
                checks=[]
                for group in groups:
                    indices=np.where(group['test'])[0];X=group['X'][indices]
                    world=point+X@E.T;cam=(world-current[:3,3])@current[:3,:3]@CV_FROM_BL[:3,:3]
                    if len(X):
                        projected=cam@K.T;projected=projected[:,:2]/projected[:,2:]
                        error=np.linalg.norm(projected-group['b'][indices],axis=1)
                        if not np.isfinite(error).all():raise ValueError('nonfinite held-out projection')
                        median=float(np.median(error));p95=float(np.percentile(error,95))
                        area=(group['roi'][2]-group['roi'][0])*(group['roi'][3]-group['roi'][1])
                        spread=float(cv2.contourArea(cv2.convexHull(group['a'][indices].astype(np.float32)))/area) if len(X)>=3 else 0.
                    else:median=p95=None;spread=0.
                    passed=bool(len(X)>=12 and spread>=.1 and np.isfinite([median,p95]).all() and median<=3 and p95<=8 and np.all(cam[:,2]>0))
                    checks.append({'scope':group['id'],'n':len(X),'spread_fraction':spread,'median_px':median,'p95_px':p95,'passed':passed})
                rows.append({'frame':f,'train_counts':counts,'train_mean_px':chosen['train_mean_px'],
                             'branches':choices,'checks':checks,'passed':all(c['passed'] for c in checks)})
            except ValueError as error:rows.append({'frame':f,'error':str(error),'passed':False})
            rows[-1]['observations']=[{'scope':g['id'],'a':g['a'].tolist(),'b':g['b'].tolist(),'is_test':g['test'].tolist()} for g in groups]
    finally:cap.release()
    verify_inputs(comparison)
    for p,digest in initial.items():
        if sha256(p)!=digest:raise ValueError('map input changed during run')
    shutil.copy2(a.plan,out/'plan.json')
    names=('planar_map.py','plane_diagnostics.py','surface_observations.py','surface_geometry.py','tracking_contract.py')
    for name in names:shutil.copy2(HERE/name,out/name)
    result={'schema':'conditional-planar-map-v1','reference_frame':reference,'source_video_sha256':source_pack['hashes']['video'],
            'comparison':str(Path(a.comparison).resolve()),'comparison_sha256':sha256(a.comparison),'plan_sha256':sha256(a.plan),
            'camera':data['camera'],'size':data['size'],'fps':fps,'surface':surface,'frames':frames,'rows':rows,
            'pose_count':len(frames),'checked_pass_count':sum(r.get('passed',False) for r in rows),
            'script_sha256':{n:sha256(HERE/n) for n in names},'production_ready':False,
            'limits':'Plane/K/map geometry are assumptions; reference anchor is a gauge, raw held-out matches are never H-filtered or used to fit pose. No height truth or Blender export.'}
    write_json(out/'map.json',result);print({'pose_count':len(frames),'checked_pass_count':result['checked_pass_count'],'report':str(out/'map.json')})


if __name__=='__main__':main()
