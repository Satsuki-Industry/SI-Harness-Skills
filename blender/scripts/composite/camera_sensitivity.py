"""Controlled focal hypotheses and virtual-product projection envelopes.

solve --pack pack.json --outdir <empty> --blender <exe> --focals 24,35,40,50,60
compare --run run.json --fit fit.json --observations observations.json --job proxy-job.json

Same markers and keyframe pair; no per-focal retracking/pruning. Envelopes are
conditional on this finite hypothesis set, not confidence bounds or 3-D truth.
"""
import argparse
import itertools
import math
from pathlib import Path
import shutil
import uuid
import cv2
import numpy as np
from tracking_contract import sha256,write_json,frame_gate
from surface_workflow import load_pack,read,blender,HERE,image_at,imwrite
from surface_geometry import intrinsics,camera_projection_check,fit_surface,fit_planar_patch
from surface_observations import evaluate,load_observations
from proxy_geometry import plane_hit,box_vertices,project_world


def validate_hypothesis(row,run_id,blend_sha,video_sha,common_tracks=None):
    if not row.get("ok") or row.get("schema")!="camera-hypothesis-v1" or row.get("run_id")!=run_id:
        raise ValueError("focal report identity/status mismatch")
    if row["source_sha256"]!=blend_sha or row["video_sha256"]!=video_sha:
        raise ValueError("focal input hash mismatch")
    if row["tracks_sha256"]!=row["tracks_after_sha256"] or (common_tracks and row["tracks_sha256"]!=common_tracks):
        raise ValueError("focal comparison changed markers")
    start,end=row["frame_range"]
    gate=frame_gate([(r["frame"],r["error_px"]) for r in row["per_frame"]],start,end)
    if gate!=row["gate"]:raise ValueError("focal gate mismatch")
    if sha256(row["blend"])!=row["blend_sha256"]:raise ValueError("focal blend changed")
    return gate


def canonical_transform(surface,reference_length):
    A,B=np.array(surface["far_corners_recon"]);n=np.array(surface["n_recon"])
    width=np.linalg.norm(B-A)
    if not math.isfinite(reference_length) or reference_length<=0 or not np.isfinite(width) or width<=1e-9:
        raise ValueError("positive calibration and finite plane width required")
    x=(B-A)/width;y=np.cross(n,x);y/=np.linalg.norm(y)
    R=np.array([x,y,n]);s=reference_length/width
    if not np.isfinite(R).all() or np.max(abs(R@R.T-np.eye(3)))>1e-5:raise ValueError("non-orthonormal surface frame")
    T=np.eye(4);T[:3,:3]=s*R;T[:3,3]=-s*R@((A+B)/2)
    return T


def projection_envelope(predictions):
    if len(predictions)<2:return {"status":"insufficient_hypotheses","base_max_pair_px":None,"top_max_pair_px":None}
    arrays=[np.asarray(p,float) for p in predictions]
    if any(p.shape[-2:]!=(8,2) or p.shape!=arrays[0].shape or not np.isfinite(p).all() for p in arrays):
        raise ValueError("finite comparable projection arrays required")
    base=0.;top=0.
    for a,b in itertools.combinations(arrays,2):
        errors=np.linalg.norm(a-b,axis=-1)
        base=max(base,float(errors[...,:4].max()));top=max(top,float(errors[...,4:].max()))
    return {"status":"conditional_envelope","base_max_pair_px":base,"top_max_pair_px":top}


def solve(a):
    pack,root=load_pack(a.pack)
    if any(abs(k)>1e-10 for k in pack["raw_distortion"]):raise ValueError("zero-distortion comparison required")
    focals=[float(f) for f in a.focals.split(',')]
    if len(focals)<2 or len(set(focals))!=len(focals) or any(not math.isfinite(f) or f<=0 for f in focals):
        raise ValueError("at least two unique positive focal hypotheses required")
    out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError("empty sensitivity directory required")
    out.mkdir(parents=True,exist_ok=True);(out/"inputs").mkdir()
    original=out/"inputs/tracked.blend";video=out/"inputs/plate.mp4"
    shutil.copy2(root/pack["blend"],original);shutil.copy2(root/pack["video"],video)
    sources=("camera_sensitivity.py","focal_solve_bridge.py","clip_context.py","tracking_contract.py","surface_blender_bridge.py")
    snapshot=out/"scripts";snapshot.mkdir()
    for name in sources:shutil.copy2(HERE/name,snapshot/name)
    run={"schema":"camera-sensitivity-run-v1","status":"running","pack":str(Path(a.pack).resolve()),
         "pack_sha256":sha256(a.pack),"source_sha256":sha256(original),"video_sha256":sha256(video),
         "focals_mm":focals,"script_sha256":{n:sha256(HERE/n) for n in sources},"rows":[],
         "controls":"frozen markers, weights, original keyframe pair; no pruning or retracking; fixed intrinsics except focal"}
    write_json(out/"run.json",run);common=None;keyframes=None
    for focal in focals:
        label="f%g"%focal;case=out/label;run_id=uuid.uuid4().hex
        rec={"focal_mm":focal,"run_id":run_id,"ok":False}
        try:
            # Execute the frozen scripts, not files that could change mid-run.
            import subprocess,os
            command=[a.blender,"--background",str(original),"--python-exit-code","1","--python",str(snapshot/"focal_solve_bridge.py"),"--",
                     "--video",str(video),"--outdir",str(case),"--focal-mm",str(focal),"--run-id",run_id]
            write_json(out/(label+".command.json"),command)
            with (out/(label+".log")).open("w",encoding="utf-8") as log:
                process=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=120,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
            if process.returncode:raise ValueError("focal process exited %s"%process.returncode)
            row=read(case/"solve.json");gate=validate_hypothesis(row,run_id,run["source_sha256"],run["video_sha256"],common)
            if keyframes is not None and row["keyframes"]!=keyframes:raise ValueError("keyframe pair changed")
            common=row["tracks_sha256"];keyframes=row["keyframes"]
            # Export uses the same read-only bridge as surface preparation.
            command=[a.blender,"--background",row["blend"],"--python-exit-code","1","--python",str(snapshot/"surface_blender_bridge.py"),"--","--mode","export","--out",str(case/"cameras.json")]
            write_json(out/(label+".export.command.json"),command)
            with (out/(label+".export.log")).open("w",encoding="utf-8") as log:
                process=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=120,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
            if process.returncode:raise ValueError("camera export process failed")
            rec.update(ok=True,gate=gate,solve=str(case/"solve.json"),solve_sha256=sha256(case/"solve.json"),
                       cameras=str(case/"cameras.json"),cameras_sha256=sha256(case/"cameras.json"),tracks_sha256=common,keyframes=keyframes)
        except Exception as error:rec["error"]=str(error)
        run["rows"].append(rec);write_json(out/"run.json",run)
        print(label,rec.get("gate",{}).get("verdict",rec.get("error")),flush=True)
    load_pack(a.pack)
    run["status"]="complete";write_json(out/"run.json",run);print(out/"run.json")


def compare(a):
    run=read(a.run);pack,root=load_pack(run["pack"]);fit=read(a.fit);obs,*_=load_observations(a.observations);job=read(a.job)
    if run["status"]!="complete" or run["pack_sha256"]!=sha256(run["pack"]):raise ValueError("incomplete or stale sensitivity run")
    if fit["pack_id"]!=pack["pack_id"] or obs["pack_id"]!=pack["pack_id"] or job["pack_id"]!=pack["pack_id"]:
        raise ValueError("comparison inputs belong to different packs")
    if not job.get("calibration") or not job["calibration"].get("source"):raise ValueError("explicit metric reference required")
    measure=read(fit["measurements"])
    fixed_pairs=read(Path(a.fit).parent/"fit_patch_observations.json")
    out=Path(a.run).resolve().parent/"comparisons"/uuid.uuid4().hex;out.mkdir(parents=True)
    result={"schema":"camera-sensitivity-comparison-v1","status":"comparing","rows":[],
            "run_sha256":sha256(a.run),"fit_sha256":sha256(a.fit),"observations_sha256":sha256(a.observations),
            "job_sha256":sha256(a.job),"calibration":job["calibration"],"production_ready":False,
            "limits":"finite focal grid and shared tracks/plane assumptions; conditional scenario envelope, not statistical confidence or physical truth"}
    predictions={};common=None;keyframes=None;frames=None
    for row in run["rows"]:
        r={"focal_mm":row["focal_mm"],"admissible":False}
        try:
            if not row["ok"]:raise ValueError(row.get("error","solve failed"))
            if sha256(row["solve"])!=row["solve_sha256"] or sha256(row["cameras"])!=row["cameras_sha256"]:raise ValueError("candidate evidence changed")
            solved=read(row["solve"])
            gate=validate_hypothesis(solved,row["run_id"],run["source_sha256"],run["video_sha256"],common)
            if keyframes is not None and solved["keyframes"]!=keyframes:raise ValueError("keyframes differ across candidates")
            common=solved["tracks_sha256"];keyframes=solved["keyframes"]
            r["gate"]=gate
            if gate["verdict"] not in ("PASS","REVIEW"):raise ValueError("full-request tracking gate failed")
            data=read(row["cameras"]);K,dist=intrinsics(data["camera"],data["size"])
            if np.any(abs(dist)>1e-10):raise ValueError("nonzero distortion not comparable in common pixel space")
            r["coordinate_check"]=camera_projection_check(data,K,dist)
            if not r["coordinate_check"]["passed"]:raise ValueError("projection convention failed")
            surface=fit_planar_patch(fit_surface(measure,data,K),fixed_pairs,measure,data,K)
            r["patch_fit_residual"]=surface["patch_fit_residual"]
            if not surface["patch_fit_passed"]:raise ValueError("common fit-frame plane objective failed")
            T=canonical_transform(surface,job["calibration"]["length_m"])
            proxies=[]
            for p in job["proxies"]:
                center=plane_hit(p["anchor_pixel"],data["frames"][str(job["reference_frame"])]['cam2recon'],K,
                                 np.array(surface['n_recon']),np.array(surface['plane_through_point_recon']))
                xy=(T@np.r_[center,1])[:2]
                proxies.append({"name":p["name"],"vertices":box_vertices(xy,p["dimensions_m"]).tolist()})
            evaluation=evaluate(surface,data,K,obs["rows"],proxies,T)
            r["new_observations"]=evaluation
            if not evaluation["surface_passed"]:raise ValueError("new surface observations failed; excluded from envelope")
            current_frames=sorted(map(int,data["frames"]))
            if frames is not None and current_frames!=frames:raise ValueError("candidate solved frame set differs")
            frames=current_frames
            arrays=[];pitches=[]
            for f in frames:
                pose=np.array(data["frames"][str(f)]['cam2recon'])
                pitches.append(math.degrees(math.asin(float(np.clip(pose[:3,2]@np.array(surface['n_recon']),-1,1)))))
                arrays.append([project_world(np.array(p["vertices"]),T,pose,K) for p in proxies])
            predictions[row["focal_mm"]]=np.array(arrays)
            r.update(admissible=True,pitch_down_first_deg=pitches[0],pitch_down_last_deg=pitches[-1],
                     surface=surface,recon_to_world=T.tolist(),proxies=proxies)
        except Exception as error:r["exclusion_reason"]=str(error)
        result["rows"].append(r)
    result["admissible_focals_mm"]=list(predictions)
    result["envelope"]=projection_envelope(list(predictions.values()))
    admitted=[r for r in result["rows"] if r["admissible"]]
    supported=[i for i,p in enumerate(job["proxies"]) if admitted and all(
        all(c["passed"] for c in r["new_observations"]["contacts"] if c["proxy"]==p["name"]) for r in admitted)]
    result["supported_proxies"]=[job["proxies"][i]["name"] for i in supported]
    result["supported_region_envelope"]=(projection_envelope([v[:,supported] for v in predictions.values()]) if supported else
                                           {"status":"no_supported_region","base_max_pair_px":None,"top_max_pair_px":None})
    result["per_frame_envelopes"]=[]
    if len(predictions)>=2:
        for i,f in enumerate(frames):
            for j,p in enumerate(job["proxies"]):
                r=projection_envelope([v[i,j] for v in predictions.values()]);r.update(frame=f,proxy=p["name"])
                result["per_frame_envelopes"].append(r)
        # Inspect early/middle/late top projections in the common zero-distortion pixel space.
        for f in (frames[0],frames[len(frames)//2],frames[-1]):
            if f not in [r["frame"] for r in pack["images"]]:continue
            canvas=image_at(pack,root,f);index=frames.index(f)
            colors=[(0,255,255),(255,150,0),(100,255,100),(220,80,220),(0,80,255)]
            for k,(focal,values) in enumerate(predictions.items()):
                color=colors[k%len(colors)]
                for v in values[index]:cv2.polylines(canvas,[np.round(v[4:]).astype(int)],True,color,2)
                cv2.putText(canvas,"%g mm"%focal,(25,70+k*30),cv2.FONT_HERSHEY_SIMPLEX,.8,color,2)
            cv2.putText(canvas,"Conditional top envelope; virtual height, not physical truth",(25,32),cv2.FONT_HERSHEY_SIMPLEX,.8,(255,255,255),2)
            imwrite(out/("top_envelope_%04d.png"%f),canvas)
    result["status"]="compared" if len(predictions)>=2 else "insufficient_admissible_hypotheses"
    result["script_sha256"]={n:sha256(HERE/n) for n in ("camera_sensitivity.py","surface_geometry.py","surface_observations.py","proxy_geometry.py")}
    write_json(out/"comparison.json",result)
    print({"status":result["status"],"focals":list(predictions),"envelope":result["envelope"]});print(out/"comparison.json")


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("solve")
    for key in ("pack","outdir","blender"):q.add_argument("--"+key,required=True)
    q.add_argument("--focals",default="24,35,40,50,60")
    q=sub.add_parser("compare")
    for key in ("run","fit","observations","job"):q.add_argument("--"+key,required=True)
    a=p.parse_args();{"solve":solve,"compare":compare}[a.command](a)


if __name__=="__main__":main()
