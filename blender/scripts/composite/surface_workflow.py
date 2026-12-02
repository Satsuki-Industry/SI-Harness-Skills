"""Agent-in-loop surface workflow: prepare -> fit -> apply.

prepare --search-report autopilot.json --outdir <empty directory> --blender <exe>
fit --pack pack.json --bands bands.json
apply --pack pack.json --fit fit.json --blender <exe>
      [--reference-length <m> --scale-source <declared provenance>]

See ../../references/composite/surface-workflow.md for observation/holdout contracts.
"""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

import cv2
import numpy as np
from tracking_contract import sha256,write_json,assess_report
from surface_geometry import (intrinsics,camera_projection_check,fit_surface,
                               patch_validation,predicted_lines,fit_planar_patch)
from surface_geometry import plane_transfer,surface_passed
from agent_guided_edges import detect_edges

HERE=Path(__file__).resolve().parent
FIT_SOURCES=("surface_geometry.py","agent_guided_edges.py","surface_workflow.py")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def imwrite(path,img):
    ok,buf=cv2.imencode(".png",img)
    if not ok:raise ValueError("image encoding failed")
    Path(path).write_bytes(buf.tobytes())


def blender(exe,blend,script,args,log,timeout=120):
    cmd=[exe,"--background",str(blend),"--python-exit-code","1","--python",str(HERE/script),"--"]+list(map(str,args))
    write_json(str(log)+".command.json",{"command":cmd})
    with Path(log).open("w",encoding="utf-8") as f:
        p=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,
                         env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"))
    if p.returncode:raise RuntimeError("Blender failed (%s), see %s"%(p.returncode,log))


def load_pack(path):
    p=read(path);root=Path(path).resolve().parent
    def local_path(value):
        relative=Path(value)
        resolved=(root/relative).resolve()
        if relative.is_absolute() or not resolved.is_relative_to(root):
            raise ValueError("pack path escapes its root")
        return resolved
    for key in ("blend","video","cameras"):
        if sha256(local_path(p[key]))!=p["hashes"][key]:raise ValueError("changed pack input: "+key)
    for row in p["images"]:
        if sha256(local_path(row["path"]))!=row["sha256"]:raise ValueError("changed representative image")
    if len({r["frame"] for r in p["images"]})!=len(p["images"]):raise ValueError("duplicate representative frame")
    return p,root


def select_search_candidate(search,run_id=None):
    if search.get('status')!='complete':raise ValueError('need a completed search')
    if run_id:
        matches=[r for r in search.get('runs',[]) if r.get('run_id')==run_id]
        if len(matches)!=1:raise ValueError('candidate run ID must identify exactly one attempt')
        selected=matches[0]
    else:selected=search.get('best_full')
    if not selected or not selected.get('gate',{}).get('blend'):raise ValueError('need a usable full-request candidate')
    path=Path(selected['gate']['blend']).parent/(selected['name']+'_report.json')
    gate=assess_report(path,returncode=selected.get('returncode',-1),run_id=selected['run_id'],
                       input_sha256=selected['input_sha256'],source_offset=selected['source_offset'],
                       requested_range=search['requested_range'])
    if not gate.get('valid_attempt') or gate.get('scope')!='full' or gate.get('verdict') not in ('PASS','REVIEW'):
        raise ValueError('selected attempt did not pass a full-request temporal gate')
    return dict(selected,gate=gate)


def prepare(a):
    search=read(a.search_report);best=select_search_candidate(search,getattr(a,'candidate_run_id',None))
    raw=Path(best["gate"]["blend"])
    attempt=read(raw.parent/(best["name"]+"_report.json"))
    if attempt.get("run_id")!=best["run_id"] or attempt.get("input_sha256")!=best["input_sha256"]:
        raise ValueError("candidate identity mismatch")
    source=Path(search["video"])
    if sha256(source)!=search["input_sha256"]:raise ValueError("source video changed")
    if sha256(best["video"])!=best["input_sha256"]:raise ValueError("tracked variant changed")
    root=Path(a.outdir).resolve()
    if root.exists() and any(root.iterdir()):raise ValueError("prepare requires an empty output directory")
    root.mkdir(parents=True,exist_ok=True);(root/"inputs").mkdir();(root/"frames").mkdir()
    blend=root/"inputs/tracked.blend";video=root/"inputs/plate.mp4"
    shutil.copy2(raw,blend);shutil.copy2(source,video)
    cameras=root/"cameras.json"
    blender(a.blender,blend,"surface_blender_bridge.py",["--mode","export","--out",cameras],root/"export.log")
    data=read(cameras);K,dist=intrinsics(data["camera"],data["size"])
    coord=camera_projection_check(data,K,dist)
    write_json(root/"coordinate_check.json",coord)
    if not coord["passed"]:raise ValueError("camera projection convention did not reproduce tracked observations")
    available=sorted(map(int,data["frames"]))
    selected=([int(v) for v in a.frames.split(",")] if a.frames else
              sorted({available[round((len(available)-1)*t)] for t in (0,.125,.25,.375,.5,.75,1)}))
    if not set(selected)<=set(available):raise ValueError("requested representative frame has no solved camera")
    W,H=data["size"]
    mapx,mapy=cv2.initUndistortRectifyMap(K,dist,np.eye(3),K,(W,H),cv2.CV_32FC1)
    cap=cv2.VideoCapture(str(video));images=[]
    try:
        for f in selected:
            original=best["source_offset"]+f-data["frame_start"]+1
            cap.set(cv2.CAP_PROP_POS_FRAMES,original-1);ok,img=cap.read()
            if not ok:raise ValueError("cannot extract source frame %s"%original)
            image=cv2.remap(img,mapx,mapy,cv2.INTER_LINEAR)
            path=root/"frames"/("frame_%04d.png"%f);imwrite(path,image)
            images.append({"frame":f,"source_frame":original,"path":str(path.relative_to(root)),"sha256":sha256(path)})
    finally:cap.release()
    pack={"schema":"surface-review-v1","pack_id":uuid.uuid4().hex,
          "status":"needs_agent_bands","space":"undistorted_pixel_top_left",
          "blend":"inputs/tracked.blend","video":"inputs/plate.mp4","cameras":"cameras.json",
          "hashes":{"blend":sha256(blend),"video":sha256(video),"cameras":sha256(cameras)},
          "images":images,"K":K.tolist(),"raw_distortion":dist.tolist(),"size":[W,H],
          "source_offset":best["source_offset"],"requested_range":search["requested_range"],
          "candidate_grade":best["gate"]["verdict"],"coordinate_check":coord,
          "candidate_run_id":best['run_id'],"source_search_run_id":search.get('run_id'),
          "note":"Agent reads these rectified frames; fit/holdout/patch frame IDs are explicit."}
    write_json(root/"pack.json",pack)
    print(root/"pack.json")


def image_at(pack,root,frame):
    row=next(r for r in pack["images"] if r["frame"]==frame)
    img=cv2.imdecode(np.frombuffer((root/row["path"]).read_bytes(),np.uint8),cv2.IMREAD_COLOR)
    if img is None:raise ValueError("cannot decode representative frame")
    return img


def fit(a):
    pack,root=load_pack(a.pack);bands=read(a.bands)
    if bands.get("pack_id")!=pack["pack_id"] or bands.get("space")!=pack["space"]:
        raise ValueError("bands belong to another pack or image coordinate space")
    if bands.get("surface_model") not in ("rectangular_plane","planar_patch"):
        raise ValueError("unsupported surface model")
    out=root/"fits"/uuid.uuid4().hex;out.mkdir(parents=True)
    write_json(root/"latest_fit.json",{"pack_id":pack["pack_id"],"fit_id":out.name,"passed":False,"status":"fitting"})
    shutil.copy2(a.bands,out/"bands.json")
    data=read(root/pack["cameras"]);K=np.array(pack["K"])
    measurements=[];roles={}
    for row in bands["frames"]:
        f=row["frame"]
        if f in roles or row["role"] not in ("fit","holdout","patch"):
            raise ValueError("duplicate frame or unknown observation role")
        roles[f]=row["role"]
        if row["role"]=="patch":continue
        img=image_at(pack,root,f);found=detect_edges(img,row["bands"],canny=tuple(row.get("edge_thresholds",[40,120])))
        vis=img.copy()
        for name,v in found.items():
            xy=np.round(np.array(v["line"]).reshape(2,2)).astype(int)
            cv2.line(vis,tuple(xy[0]),tuple(xy[1]),(0,255,0),3)
        imwrite(out/("measured_%04d.png"%f),vis)
        if set(found)!={"far","left","right"}:raise ValueError("frame %s: missing semantic edge; revise coarse bands"%f)
        if any(v["rms_px"]>3 or v["len"]<.035*pack["size"][0] for v in found.values()):
            raise ValueError("frame %s: edge support too weak"%f)
        measurements.append({"frame":f,"role":row["role"],"found":found})
    write_json(out/"measurements.json",measurements)
    result=fit_surface(measurements,data,K)
    ref=next(r for r in bands["frames"] if r["role"]=="fit")
    patch_fits=[]
    if "patch_roi" in ref:
        for row in bands["frames"]:
            if row["role"]!="fit" or row["frame"]==ref["frame"] or "patch_roi" not in row:continue
            correspondences=patch_validation(image_at(pack,root,ref["frame"]),image_at(pack,root,row["frame"]),
                ref["patch_roi"],row["patch_roi"],data["frames"][str(ref["frame"])]["cam2recon"],
                data["frames"][str(row["frame"])]["cam2recon"],result,K)
            matches=correspondences.get("matches",[])
            if len(matches)>=12:
                selected=[matches[i] for i in np.linspace(0,len(matches)-1,min(40,len(matches))).astype(int)]
                patch_fits.append({"frame":row["frame"],"reference_frame":ref["frame"],
                                   "a":[m["a"] for m in selected],"b":[m["b"] for m in selected]})
        if bands["surface_model"]=="planar_patch":
            result=fit_planar_patch(result,patch_fits,measurements,data,K)
        elif patch_fits:result=fit_surface(measurements,data,K,patch_fits)
    write_json(out/"fit_patch_observations.json",patch_fits)
    result.update(schema="surface-geometry-v1",fit_id=out.name,pack_id=pack["pack_id"],pack_sha256=sha256(a.pack),
                  bands_sha256=sha256(a.bands),source="agent_vision_multiframe_edges",
                  coordinate_space=pack["space"],measurements=str(out/"measurements.json"))
    result["script_sha256"]={name:sha256(HERE/name) for name in FIT_SOURCES}
    # Draw predicted edges on the original held-out images for agent review.
    for m in measurements:
        img=image_at(pack,root,m["frame"])
        predicted=predicted_lines(np.array(result["far_corners_recon"][0]),np.array(result["far_corners_recon"][1]),
                                  np.array(result["n_recon"]),data["frames"][str(m["frame"])]["cam2recon"],K)
        for l in predicted.values():
            if abs(l[1])>abs(l[0]):
                pts=[(0,int(-l[2]/l[1])),(img.shape[1]-1,int(-(l[0]*(img.shape[1]-1)+l[2])/l[1]))]
            else:
                pts=[(int(-l[2]/l[0]),0),(int(-(l[1]*(img.shape[0]-1)+l[2])/l[0]),img.shape[0]-1)]
            cv2.line(img,*pts,(0,0,255),2)
        imwrite(out/("predicted_%04d.png"%m["frame"]),img)
    patch_rows=[]
    ref=next(r for r in bands["frames"] if r["role"]=="fit")
    for row in bands["frames"]:
        if row["role"]!="patch" and not (bands["surface_model"]=="planar_patch" and row["role"]=="holdout"):continue
        reference=next(r for r in bands["frames"] if r["frame"]==row.get("reference_frame",ref["frame"]))
        if reference["role"]!="fit" or reference["frame"]==row["frame"]:
            raise ValueError("held-out patch must reference a different fit frame")
        r=patch_validation(image_at(pack,root,reference["frame"]),image_at(pack,root,row["frame"]),
                           reference["patch_roi"],row["patch_roi"],data["frames"][str(reference["frame"])]["cam2recon"],
                           data["frames"][str(row["frame"])]["cam2recon"],result,K)
        r.update(frame=row["frame"],reference_frame=reference["frame"]);patch_rows.append(r)
        vis=image_at(pack,root,row["frame"])
        for match in r.get("matches",[]):
            observed=tuple(np.round(match["b"]).astype(int));predicted=tuple(np.round(match["prediction"]).astype(int))
            cv2.circle(vis,observed,4,(0,255,0),1);cv2.drawMarker(vis,predicted,(0,0,255),cv2.MARKER_CROSS,8,1)
            cv2.line(vis,observed,predicted,(0,255,255),1)
        roi=reference["patch_roi"];grid=[]
        for x in np.linspace(roi[0],roi[2],6):grid.append([[x,roi[1]],[x,roi[3]]])
        for y in np.linspace(roi[1],roi[3],5):grid.append([[roi[0],y],[roi[2],y]])
        for endpoints in grid:
            xy=plane_transfer(np.array(endpoints),data["frames"][str(reference["frame"])]["cam2recon"],
                              data["frames"][str(row["frame"])]["cam2recon"],np.array(result["n_recon"]),
                              np.array(result["plane_through_point_recon"]),K)
            cv2.line(vis,tuple(np.round(xy[0]).astype(int)),tuple(np.round(xy[1]).astype(int)),(255,220,0),1)
        cv2.putText(vis,"green: observed; red: plane projection; grid: planar patch",(25,35),cv2.FONT_HERSHEY_SIMPLEX,.7,(0,255,255),2)
        preview=out/("patch_%04d.png"%row["frame"]);imwrite(preview,vis);r["preview"]=str(preview)
    result["patch_validation"]=patch_rows
    result["geometry_method"]=bands["surface_model"]
    fit_passed=result.get("patch_fit_passed",False) if bands["surface_model"]=="planar_patch" else result["edges_passed"]
    if bands["surface_model"]=="planar_patch" and len(patch_rows)<2:
        raise ValueError("planar patch requires >=2 held-out patch frames")
    result["passed"]=fit_passed and all(r["passed"] for r in patch_rows)
    result["passed"]=result["passed"] and surface_passed(result)
    result["validated_frames"]=sorted([m["frame"] for m in measurements if next(r for r in result["edge_validation"] if r["frame"]==m["frame"])["p95_px"]<=8]
                                       +[r["frame"] for r in patch_rows if r["passed"]])
    if bands["surface_model"]=="planar_patch":
        result["validated_frames"]=sorted((result["fit_frames"] if result["patch_fit_passed"] else [])
                                           +[r["frame"] for r in patch_rows if r["passed"]])
    result["status"]="surface_observations_passed" if result["passed"] else "needs_revision"
    result["limits"]="Held-out surface evidence on listed frames; camera solve and real-world scale are not independently established."
    write_json(out/"fit.json",result);write_json(root/"latest_fit.json",result)
    print(out/"fit.json");print(json.dumps({k:result[k] for k in ("status","edge_validation","validated_frames")},indent=2))


def apply(a):
    pack,root=load_pack(a.pack);surface=read(a.fit)
    if surface.get("pack_id")!=pack["pack_id"] or surface.get("pack_sha256")!=sha256(a.pack) or not surface.get("passed"):
        raise ValueError("need a passing fit bound to this immutable pack")
    if not surface_passed(surface):raise ValueError("stored surface measurements do not pass")
    fingerprints=surface.get("script_sha256",{})
    if set(fingerprints)!=set(FIT_SOURCES) or any(sha256(HERE/name)!=fingerprints[name] for name in FIT_SOURCES):
        raise ValueError("geometry implementation changed; refit before packaging")
    if any(abs(k)>1e-10 for k in pack["raw_distortion"]):
        raise ValueError("nonzero distortion is supported for geometry review; scene packaging awaits a rectified render/composite contract")
    if a.reference_length is not None and (not math.isfinite(a.reference_length) or a.reference_length<=0 or not a.scale_source):
        raise ValueError("positive reference length and explicit scale source required")
    out=root/"deliveries"/uuid.uuid4().hex;out.mkdir(parents=True)
    write_json(root/"latest_delivery.json",{"pack_id":pack["pack_id"],"passed":False,"status":"packaging"})
    surface["calibration"]={"length_m":a.reference_length,"source":a.scale_source} if a.reference_length else None
    write_json(out/"surface.json",surface)
    write_json(out/"normal.json",{"n_recon":surface["n_recon"],"source":surface["source"]})
    write_json(out/"point.json",{"plane_through_point_recon":surface["plane_through_point_recon"]})
    def step(input_blend,script,args,label):
        blender(a.blender,input_blend,script,args,out/(label+".log"))
    step(root/pack["blend"],"relink_and_save.py",["--video",root/pack["video"],"--out",out/"linked.blend","--report",out/"relink.json"],"relink")
    step(out/"linked.blend","setup_solver_camera.py",["--out",out/"camera.blend","--report",out/"camera.json"],"camera")
    step(out/"camera.blend","orient_world_axis.py",["--normal-file",out/"normal.json","--floor-point-from",out/"point.json","--out",out/"oriented.blend","--report",out/"orient.json"],"orient")
    target=out/"oriented.blend"
    if a.reference_length:
        step(target,"scale_world.py",["--floor-from","z0","--units",surface["width_recon"],"--ref-length",a.reference_length,
                                      "--ref-label",a.scale_source,"--out",out/"surface.blend","--report",out/"scale.json"],"scale")
        target=out/"surface.blend"
    step(target,"surface_blender_bridge.py",["--mode","audit","--surface",out/"surface.json","--out",out/"audit.json","--stamp"],"audit")
    step(target,"surface_blender_bridge.py",["--mode","audit","--surface",out/"surface.json","--out",out/"reopened_audit.json"],"reopened")
    result={"schema":"surface-delivery-v1","pack_id":pack["pack_id"],"blend":str(target),
            "fit":str(Path(a.fit).resolve()),"audit":read(out/"reopened_audit.json"),
            "calibration":surface["calibration"],"surface_observation_frames":surface["validated_frames"],
            "distortion_render_note":"Use the rectified plate for pinhole rendering; reapply distortion to final output if required.",
            "scope":"surface geometry and scene packaging; not product lighting/shadow/final composition acceptance"}
    write_json(out/"delivery.json",result);write_json(root/"latest_delivery.json",result)
    print(target)


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("prepare");q.add_argument("--search-report",required=True);q.add_argument("--outdir",required=True)
    q.add_argument('--candidate-run-id',help='export a specific usable full-request attempt instead of cached best_full')
    q.add_argument("--blender",required=True);q.add_argument("--frames")
    q=sub.add_parser("fit");q.add_argument("--pack",required=True);q.add_argument("--bands",required=True)
    q=sub.add_parser("apply");q.add_argument("--pack",required=True);q.add_argument("--fit",required=True)
    q.add_argument("--blender",required=True);q.add_argument("--reference-length",type=float);q.add_argument("--scale-source")
    a=p.parse_args();{"prepare":prepare,"fit":fit,"apply":apply}[a.command](a)


if __name__=="__main__":main()
