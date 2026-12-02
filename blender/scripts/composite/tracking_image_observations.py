"""Reference-seeded direct or sequential LK, independent of a fitted motion model.

--video <clip> --outdir <empty> [--reference-frame N] [--max-points 1000]
No motion model is used to accept/reject matches. Forward/backward status,
image bounds and the declared FB threshold determine measurement availability.
This does NOT prove physical feature identity or provide camera depth.
"""
import argparse, json
from pathlib import Path
import cv2
import numpy as np
from tracking_contract import sha256,write_json


def direct_pair(reference, target, points, fb_max=1.0):
    points=np.asarray(points,np.float32).reshape(-1,1,2)
    if not np.isfinite(fb_max) or fb_max<=0:raise ValueError('positive finite FB limit required')
    if reference.shape!=target.shape or reference.ndim!=2 or not np.isfinite(points).all():
        raise ValueError('same-sized grayscale frames and finite points required')
    if not len(points):return np.empty((0,2)),np.zeros(0,bool),np.empty(0)
    lk=dict(winSize=(31,31),maxLevel=5,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,40,.005))
    forward,status,_=cv2.calcOpticalFlowPyrLK(reference,target,points,None,**lk)
    if forward is None:return np.zeros((len(points),2)),np.zeros(len(points),bool),np.full(len(points),np.inf)
    backward,reverse,_=cv2.calcOpticalFlowPyrLK(target,reference,forward,None,**lk)
    if backward is None:return forward.reshape(-1,2),np.zeros(len(points),bool),np.full(len(points),np.inf)
    xy=forward.reshape(-1,2);fb=np.linalg.norm(backward.reshape(-1,2)-points.reshape(-1,2),axis=1)
    H,W=target.shape
    good=(status.ravel()>0)&(reverse.ravel()>0)&np.isfinite(xy).all(1)&np.isfinite(fb)&(fb<=fb_max)
    good&=(xy[:,0]>=0)&(xy[:,0]<W)&(xy[:,1]>=0)&(xy[:,1]<H)
    return xy,good,fb


def extract(video,reference_frame=None,max_points=1000,fb_max=1.0,mode='direct'):
    if max_points<1:raise ValueError('positive point budget required')
    if not np.isfinite(fb_max) or fb_max<=0:raise ValueError('positive finite FB threshold required')
    cap=cv2.VideoCapture(str(video));frames=[]
    try:
        if not cap.isOpened():raise ValueError('video unavailable')
        fps=float(cap.get(cv2.CAP_PROP_FPS))
        while True:
            ok,image=cap.read()
            if not ok:break
            frames.append(cv2.cvtColor(image,cv2.COLOR_BGR2GRAY))
    finally:cap.release()
    if not frames:raise ValueError('video has no decodable frames')
    N=len(frames);reference_frame=(N+1)//2 if reference_frame is None else reference_frame
    if not 1<=reference_frame<=N:raise ValueError('reference outside source')
    ref=frames[reference_frame-1];H,W=ref.shape
    points=cv2.goodFeaturesToTrack(ref,maxCorners=max_points,qualityLevel=.01,minDistance=10,blockSize=7)
    if points is None:raise ValueError('no reference corners')
    points=points.reshape(-1,2)
    tracks=[{'name':'direct_lk_ref%d_%d'%(reference_frame,i),'observations':[]} for i in range(len(points))]
    if mode not in ('direct','sequential'):raise ValueError('unknown observation mode')
    measurements=[]
    if mode=='direct':
        order=list(range(1,N+1))
    else:
        order=[reference_frame]+list(range(reference_frame+1,N+1))+list(range(reference_frame-1,0,-1))
    previous_frame=reference_frame;current=points.copy();alive=np.ones(len(points),bool)
    for f in order:
        target=frames[f-1]
        if f==reference_frame:xy=points;good=np.ones(len(points),bool);fb=np.zeros(len(points))
        elif mode=='direct':xy,good,fb=direct_pair(ref,target,points,fb_max)
        else:
            if f==reference_frame-1:
                previous_frame=reference_frame;current=points.copy();alive=np.ones(len(points),bool)
            xy,step_good,fb=direct_pair(frames[previous_frame-1],target,current,fb_max)
            alive &= step_good;good=alive.copy()
            current=np.where(step_good[:,None],xy,current);previous_frame=f
        for i in np.flatnonzero(good):tracks[i]['observations'].append([f,float(xy[i,0]),float(xy[i,1])])
        measurements.append({'frame':f,'reference_gauge':f==reference_frame,'attempted':len(points),'accepted':int(sum(good)),
                             'fb_median_px':float(np.median(fb[good])) if sum(good) else None})
    for track in tracks:track['observations'].sort(key=lambda r:r[0])
    measurements.sort(key=lambda r:r['frame'])
    return {'schema':'tracking-image-observations-v1','size':[W,H],'frame_range':[1,N],
            'reference_frame':reference_frame,'metadata_fps':fps,'tracks':tracks,'measurements':measurements,
            'source_video_sha256':sha256(video),'fb_max_px':fb_max,'observation_mode':mode,'production_ready':False,
            'limits':'Reference-seeded LK; direct uses reference-to-each-frame, sequential uses adjacent frames in both directions without resurrection and can accumulate drift. Track names retain the direct_lk prefix for shared seed identities, not as a mode assertion. Status/FB/bounds filtering precedes any model fit; no physical identity proof. Metadata fps is not PTS cadence.'}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--video',required=True);ap.add_argument('--outdir',required=True)
    ap.add_argument('--reference-frame',type=int);ap.add_argument('--max-points',type=int,default=1000);ap.add_argument('--fb-max',type=float,default=1.)
    ap.add_argument('--mode',choices=('direct','sequential'),default='direct')
    a=ap.parse_args();out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError('empty output required')
    before=sha256(a.video);data=extract(a.video,a.reference_frame,a.max_points,a.fb_max,a.mode)
    if sha256(a.video)!=before:raise ValueError('source changed')
    data['script_sha256']=sha256(__file__);out.mkdir(parents=True,exist_ok=True);write_json(out/'observations.json',data)
    print(out/'observations.json',flush=True)
if __name__=='__main__':main()
