"""Collect additional planar observations without refitting the accepted plane.

prepare --pack pack.json --frames 1,17,25,41,49,65,89 --outdir <empty>
measure --bundle bundle.json --regions regions.json
check --bundle bundle.json --observations observations.json --fit fit.json --job proxy-job.json
"""
import argparse
from pathlib import Path
import shutil
import uuid
import cv2
import numpy as np
from tracking_contract import sha256,write_json
from surface_workflow import read,load_pack,imwrite,HERE
from surface_geometry import plane_transfer,surface_passed
from proxy_geometry import contact_transfer,project_world


def roi_box(roi,size):
    r=np.asarray(roi,float)
    if r.shape!=(4,) or not np.isfinite(r).all() or np.any(r!=r.astype(int)):
        raise ValueError("integer ROI required")
    x0,y0,x1,y1=r.astype(int);W,H=size
    if not (0<=x0<x1<=W and 0<=y0<y1<=H):raise ValueError("ROI outside image")
    return x0,y0,x1,y1


def grid_features(image,roi,grid=(4,3),per_cell=400):
    x0,y0,x1,y1=roi_box(roi,[image.shape[1],image.shape[0]])
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY) if image.ndim==3 else image
    unique={};sift=cv2.SIFT_create(nfeatures=per_cell)
    xs=np.linspace(x0,x1,grid[0]+1).astype(int);ys=np.linspace(y0,y1,grid[1]+1).astype(int)
    for ya,yb in zip(ys[:-1],ys[1:]):
        for xa,xb in zip(xs[:-1],xs[1:]):
            keys,desc=sift.detectAndCompute(gray[ya:yb,xa:xb],None)
            if desc is None:continue
            for k,d in zip(keys,desc):
                pt=np.array(k.pt)+[xa,ya];identity=tuple(np.round(pt*4).astype(int))
                if identity not in unique or k.response>unique[identity][2]:unique[identity]=(pt,d,k.response)
    if not unique:return np.empty((0,2)),None
    rows=list(unique.values())
    return np.array([r[0] for r in rows]),np.array([r[1] for r in rows],np.float32)


def match_regions(reference,target,ref_roi,target_roi):
    a,da=grid_features(reference,ref_roi);b,db=grid_features(target,target_roi)
    if da is None or db is None or min(len(da),len(db))<2:raise ValueError("insufficient texture")
    matcher=cv2.BFMatcher()
    forward=matcher.knnMatch(da,db,k=2);backward=matcher.knnMatch(db,da,k=2)
    reverse={m.queryIdx:m.trainIdx for m,n in backward if m.distance<.7*n.distance}
    good=[m for m,n in forward if m.distance<.7*n.distance and reverse.get(m.trainIdx)==m.queryIdx]
    if len(good)<12:raise ValueError("fewer than 12 mutual unique correspondences")
    pa=np.float64([a[m.queryIdx] for m in good]);pb=np.float64([b[m.trainIdx] for m in good])
    cv2.setRNGSeed(0)
    H,mask=cv2.findHomography(pa,pb,cv2.RANSAC,3.,maxIters=3000,confidence=.995)
    if H is None or mask is None:raise ValueError("independent H failed")
    pa,pb=pa[mask.ravel().astype(bool)],pb[mask.ravel().astype(bool)]
    if len(pa)<12:raise ValueError("fewer than 12 robust correspondences")
    observed=cv2.perspectiveTransform(pa.reshape(-1,1,2),H).reshape(-1,2)
    errors=np.linalg.norm(observed-pb,axis=1)
    area=(ref_roi[2]-ref_roi[0])*(ref_roi[3]-ref_roi[1])
    spread=cv2.contourArea(cv2.convexHull(pa.astype(np.float32)))/area
    return {"n":len(pa),"spread_fraction":float(spread),
            "independent_h_median_px":float(np.median(errors)),"independent_h_p95_px":float(np.percentile(errors,95)),
            "matches":[{"a":p.tolist(),"b":q.tolist()} for p,q in zip(pa,pb)]}


def prepare(a):
    pack,root=load_pack(a.pack);data=read(root/pack["cameras"])
    frames=[int(f) for f in a.frames.split(',')]
    if len(set(frames))!=len(frames) or not set(frames)<=set(map(int,data["frames"])):
        raise ValueError("unique solved frames required")
    out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError("empty output directory required")
    out.mkdir(parents=True,exist_ok=True)
    K=np.array(pack["K"]);dist=np.array(pack["raw_distortion"])
    W,H=pack["size"];mx,my=cv2.initUndistortRectifyMap(K,dist,np.eye(3),K,(W,H),cv2.CV_32FC1)
    cap=cv2.VideoCapture(str(root/pack["video"]));images=[]
    try:
        fps=float(cap.get(cv2.CAP_PROP_FPS))
        if not np.isfinite(fps) or fps<=0:raise ValueError("valid source video fps required")
        for f in frames:
            source=pack["source_offset"]+f-data["frame_start"]+1
            cap.set(cv2.CAP_PROP_POS_FRAMES,source-1);ok,image=cap.read()
            if not ok:raise ValueError("source frame missing")
            path=out/("frame_%04d.png"%f);imwrite(path,cv2.remap(image,mx,my,cv2.INTER_LINEAR))
            images.append({"frame":f,"source_frame":source,"path":path.name,"sha256":sha256(path)})
    finally:cap.release()
    bundle={"schema":"surface-observation-bundle-v1","pack":str(Path(a.pack).resolve()),
            "pack_id":pack["pack_id"],"pack_sha256":sha256(a.pack),"space":pack["space"],
            "fps":fps,"fps_source":"source_video_metadata","images":images}
    write_json(out/"bundle.json",bundle);print(out/"bundle.json")


def load_bundle(path):
    bundle=read(path);root=Path(path).resolve().parent;pack,packroot=load_pack(bundle["pack"])
    if bundle["pack_sha256"]!=sha256(bundle["pack"]) or bundle["pack_id"]!=pack["pack_id"] or bundle["space"]!=pack["space"]:
        raise ValueError("observation bundle identity mismatch")
    for row in bundle["images"]:
        p=(root/row["path"]).resolve()
        if Path(row["path"]).is_absolute() or not p.is_relative_to(root):raise ValueError("observation path escape")
        if sha256(p)!=row["sha256"]:raise ValueError("observation image changed")
    return bundle,root,pack,packroot


def bundle_image(bundle,root,frame):
    row=next(r for r in bundle["images"] if r["frame"]==frame)
    image=cv2.imdecode(np.frombuffer((root/row["path"]).read_bytes(),np.uint8),cv2.IMREAD_COLOR)
    if image is None:raise ValueError("image decode failed")
    return image


def measure(a):
    bundle,root,pack,_=load_bundle(a.bundle);plan=read(a.regions)
    if plan["pack_id"]!=pack["pack_id"] or plan["space"]!=pack["space"]:raise ValueError("region identity mismatch")
    reference=plan["reference_frame"];ids=[r["frame"] for r in plan["validation"]]
    if len(set(ids))!=len(ids) or reference in ids:raise ValueError("disjoint unique observation frames required")
    out=root/"observations"/uuid.uuid4().hex;out.mkdir(parents=True)
    ref=bundle_image(bundle,root,reference);rows=[]
    for row in plan["validation"]:
        target=bundle_image(bundle,root,row["frame"])
        r=match_regions(ref,target,plan["reference_roi"],row["roi"])
        r.update(frame=row["frame"],reference_frame=reference,reference_roi=plan["reference_roi"],target_roi=row["roi"])
        rows.append(r)
        image=target.copy()
        for m in r["matches"]:cv2.circle(image,tuple(np.round(m["b"]).astype(int)),3,(0,255,0),1)
        imwrite(out/("matches_%04d.png"%row["frame"]),image)
    result={"schema":"surface-observations-v1","pack_id":pack["pack_id"],"space":pack["space"],
            "bundle":str(Path(a.bundle).resolve()),"bundle_sha256":sha256(a.bundle),
            "regions_sha256":sha256(a.regions),"regions":str(out/"regions.json"),
            "script_sha256":sha256(__file__),"measurement_source":str(out/"measurement_source.py"),
            "opencv_version":cv2.__version__,
            "method":"4x3 cell SIFT400, unique reciprocal ratio .7, independent RANSAC3px; no proposed plane used",
            "rows":rows,"purpose":"additional surface checks, not fit observations"}
    shutil.copy2(a.regions,out/"regions.json");shutil.copy2(__file__,out/"measurement_source.py")
    write_json(out/"observations.json",result);print(out/"observations.json")


def load_observations(path):
    obs=read(path)
    bundle,root,pack,packroot=load_bundle(obs["bundle"])
    if obs["bundle_sha256"]!=sha256(obs["bundle"]) or obs["pack_id"]!=pack["pack_id"] or obs["space"]!=pack["space"]:
        raise ValueError("observation identity mismatch")
    if sha256(obs["regions"])!=obs["regions_sha256"] or sha256(obs["measurement_source"])!=obs["script_sha256"]:
        raise ValueError("observation provenance changed")
    return obs,bundle,root,pack,packroot


def evaluate(surface,data,K,observations,proxies,T):
    fit=set(surface["fit_frames"])
    ids=[r["frame"] for r in observations]
    if len(ids)<2 or len(ids)!=len(set(ids)):raise ValueError("at least two distinct observation frames required")
    if any(r["frame"] in fit or r["reference_frame"] not in fit for r in observations):
        raise ValueError("observation frame leaked into plane fit")
    rows=[];contacts=[]
    for row in observations:
        pa=np.array([m["a"] for m in row["matches"]]);pb=np.array([m["b"] for m in row["matches"]])
        predicted=plane_transfer(pa,data["frames"][str(row["reference_frame"])]['cam2recon'],
                                 data["frames"][str(row["frame"])] ['cam2recon'],
                                 np.array(surface['n_recon']),np.array(surface['plane_through_point_recon']),K)
        errors=np.linalg.norm(predicted-pb,axis=1)
        passed=len(pa)>=12 and row["spread_fraction"]>=.1 and np.median(errors)<=3 and np.percentile(errors,95)<=8
        rows.append({"frame":row["frame"],"n":len(pa),"median_px":float(np.median(errors)),
                     "p95_px":float(np.percentile(errors,95)),"passed":bool(passed)})
        for proxy in proxies:
            v=np.array(proxy["vertices"])
            a=project_world(v,T,data["frames"][str(row["reference_frame"])] ['cam2recon'],K)
            b=project_world(v,T,data["frames"][str(row["frame"])] ['cam2recon'],K)
            contact=contact_transfer(a[:4],b[:4],row);contact["proxy"]=proxy["name"]
            contacts.append(contact)
    return {"surface_observations":rows,"contacts":contacts,
            "surface_passed":bool(rows and all(r["passed"] for r in rows)),
            "contact_passed":bool(contacts and all(r["passed"] for r in contacts))}


def check(a):
    bundle,root,pack,packroot=load_bundle(a.bundle);obs,*_=load_observations(a.observations);surface=read(a.fit);job=read(a.job)
    if obs["bundle_sha256"]!=sha256(a.bundle) or obs["pack_id"]!=pack["pack_id"] or obs["space"]!=pack["space"]:
        raise ValueError("observation identity mismatch")
    if surface["pack_id"]!=pack["pack_id"] or not surface_passed(surface) or job["pack_id"]!=pack["pack_id"]:
        raise ValueError("surface/job identity mismatch")
    audit=read(Path(job["outdir"])/"reopened_audit.json")
    if audit["blend_sha256"]!=sha256(Path(job["outdir"])/"proxy.blend"):raise ValueError("proxy audit stale")
    result=evaluate(surface,read(packroot/pack["cameras"]),np.array(pack["K"]),obs["rows"],audit["proxies"],np.array(audit["recon_to_world"]))
    result.update(schema="surface-support-check-v1",fit_sha256=sha256(a.fit),observations_sha256=sha256(a.observations),
                  check_script_sha256=sha256(__file__),job_sha256=sha256(a.job),
                  scope="new sampled surface observations; no refit, no physical height truth",production_ready=False)
    data=read(packroot/pack["cameras"]);T=np.array(audit["recon_to_world"]);K=np.array(pack["K"])
    for row in obs["rows"]:
        canvas=bundle_image(bundle,root,row["frame"])
        hull=cv2.convexHull(np.float32([m["b"] for m in row["matches"]]))
        cv2.polylines(canvas,[np.round(hull).astype(int)],True,(0,220,255),2)
        for proxy in audit["proxies"]:
            contact=next(c for c in result["contacts"] if c["frame"]==row["frame"] and c["proxy"]==proxy["name"])
            xy=project_world(np.array(proxy["vertices"]),T,data["frames"][str(row["frame"])] ['cam2recon'],K)[:4]
            color=(0,255,0) if contact["passed"] else (0,100,255)
            cv2.polylines(canvas,[np.round(xy).astype(int)],True,color,3)
            cv2.putText(canvas,proxy["name"].replace("__PROXY_","")+" %d/4"%contact["supported_corner_count"],
                        tuple(np.round(xy[0]).astype(int)),cv2.FONT_HERSHEY_SIMPLEX,.7,color,2)
        cv2.putText(canvas,"Observed planar contact support; height not verified",(25,35),cv2.FONT_HERSHEY_SIMPLEX,.8,(255,255,255),2)
        imwrite(Path(a.observations).parent/("support_%04d.png"%row["frame"]),canvas)
    path=Path(a.observations).parent/"support_check.json";write_json(path,result)
    print(json_summary(result));print(path)


def json_summary(result):
    import json
    return json.dumps({k:v for k,v in result.items() if k not in ("contacts",)},indent=2)


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("prepare")
    for key in ("pack","frames","outdir"):q.add_argument("--"+key,required=True)
    q=sub.add_parser("measure")
    for key in ("bundle","regions"):q.add_argument("--"+key,required=True)
    q=sub.add_parser("check")
    for key in ("bundle","observations","fit","job"):q.add_argument("--"+key,required=True)
    a=p.parse_args();{"prepare":prepare,"measure":measure,"check":check}[a.command](a)


if __name__=="__main__":main()
