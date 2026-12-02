"""Prepare and inspect a known-size virtual proxy review.

prepare --pack pack.json --delivery delivery.json --placement placement.json
        --outdir <empty> --blender <exe>
finish --job job.json --blender <exe> [--render]

A review-ready result is never a physical height, lighting or occlusion PASS.
"""
import argparse
import json
import math
from pathlib import Path
import shutil
import sys
import cv2
import numpy as np
from tracking_contract import sha256,write_json
from surface_workflow import load_pack,read,blender,image_at,imwrite,FIT_SOURCES,HERE
from surface_geometry import surface_passed
from proxy_geometry import (plane_hit,contact_transfer,project_world,geometry_checks,
                            BOX_EDGES,review_status)

SOURCES=("proxy_review.py","proxy_geometry.py","proxy_blender_bridge.py")


def prepare(a):
    pack,root=load_pack(a.pack);delivery=read(a.delivery)
    surface=read(delivery["fit"]);placement=read(a.placement)
    if delivery.get("pack_id")!=pack["pack_id"] or surface.get("pack_sha256")!=sha256(a.pack):
        raise ValueError("delivery/fit do not belong to pack")
    if not surface.get("passed") or not surface_passed(surface):
        raise ValueError("surface observations did not pass")
    fingerprints=surface.get("script_sha256",{})
    if set(fingerprints)!=set(FIT_SOURCES) or any(fingerprints[n]!=sha256(HERE/n) for n in FIT_SOURCES):
        raise ValueError("refit with current surface implementation")
    if not delivery.get("audit",{}).get("passed") or not all(delivery["audit"]["checks"].values()):
        raise ValueError("packaged surface audit did not pass")
    calibration=delivery.get("calibration")
    if not calibration or not calibration.get("source") or not math.isfinite(calibration["length_m"]) or calibration["length_m"]<=0:
        raise ValueError("proxy dimensions require an explicit metric calibration source")
    if any(abs(k)>1e-10 for k in pack["raw_distortion"]):
        raise ValueError("proxy render requires the zero-distortion packaging contract")
    if placement.get("pack_id")!=pack["pack_id"] or placement.get("space")!=pack["space"]:
        raise ValueError("placement identity or coordinate space mismatch")
    data=read(root/pack["cameras"]);K=np.array(pack["K"])
    reference=placement["reference_frame"]
    if reference not in surface["fit_frames"]:
        raise ValueError("placement must use a fit-frame image")
    proxies=[];names=set()
    colors=[[.8,.19,.04],[.03,.52,.72],[.50,.12,.63]]
    for i,row in enumerate(placement["proxies"]):
        if not row["name"].startswith("__PROXY_") or row["name"] in names:
            raise ValueError("unique __PROXY_ names required")
        names.add(row["name"])
        dims=np.asarray(row["dimensions_m"],float)
        if dims.shape!=(3,) or not np.isfinite(dims).all() or np.any(dims<=0):
            raise ValueError("three positive finite dimensions required")
        p=np.asarray(row["anchor_pixel"],float)
        if p.shape!=(2,) or not np.isfinite(p).all() or not (0<=p[0]<pack["size"][0] and 0<=p[1]<pack["size"][1]):
            raise ValueError("anchor outside representative image")
        center=plane_hit(p,data["frames"][str(reference)]["cam2recon"],K,
                         np.array(surface["n_recon"]),np.array(surface["plane_through_point_recon"]))
        proxies.append(dict(row,center_recon=center.tolist(),color=colors[i%len(colors)]))
    if not proxies:raise ValueError("at least one explicit proxy required")
    frames=sorted(map(int,data["frames"]))
    render_frames=[int(x) for x in a.render_frames.split(',')]
    if len(set(render_frames))!=len(render_frames) or not set(render_frames)<=set(r["frame"] for r in pack["images"]):
        raise ValueError("unique render frames must have representative plate images")
    if not 10<=a.resolution_percentage<=100 or not 1<=a.samples<=4096:
        raise ValueError("invalid preview resolution/samples")
    out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError("empty output directory required")
    out.mkdir(parents=True,exist_ok=True)
    source_blend=Path(delivery["blend"]).resolve()
    surface_file=source_blend.parent/"surface.json"
    if read(surface_file)["fit_id"]!=surface["fit_id"]:raise ValueError("delivery surface identity mismatch")
    files={"pack":Path(a.pack).resolve(),"delivery":Path(a.delivery).resolve(),
           "fit":Path(delivery["fit"]).resolve(),"surface":surface_file,
           "blend":source_blend,"placement":Path(a.placement).resolve()}
    job={"schema":"proxy-review-job-v1","pack_id":pack["pack_id"],"outdir":str(out),
         "pack":str(files["pack"]),"fit":str(files["fit"]),"source_blend":str(source_blend),
         "surface_sha256":sha256(surface_file),"cameras":str(root/pack["cameras"]),
         "K":pack["K"],"size":pack["size"],"reference_frame":reference,
         "all_frames":frames,"render_frames":render_frames,"proxies":proxies,
         "resolution_percentage":a.resolution_percentage,"samples":a.samples,
         "calibration":calibration,"files":{k:str(v) for k,v in files.items()},
         "hashes":{k:sha256(v) for k,v in files.items()},
         "script_sha256":{n:sha256(HERE/n) for n in SOURCES},
         "limits":"Virtual dimensions follow declared calibration; no observed known-height object in plate."}
    write_json(out/"job.json",job);write_json(out/"review.json",{"status":"building","production_ready":False})
    shutil.copy2(a.placement,out/"placement.json")
    blender(a.blender,source_blend,"proxy_blender_bridge.py",["--job",out/"job.json","--mode","build"],out/"build.log")
    blender(a.blender,out/"proxy.blend","proxy_blender_bridge.py",["--job",out/"job.json","--mode","audit"],out/"reopened.log")
    print(out/"job.json")


def load_job(path):
    job=read(path)
    for key,digest in job["hashes"].items():
        if sha256(job["files"][key])!=digest:raise ValueError("review input changed: "+key)
    if set(job["script_sha256"])!=set(SOURCES) or any(sha256(HERE/n)!=job["script_sha256"][n] for n in SOURCES):
        raise ValueError("proxy implementation changed; prepare a new job")
    pack,root=load_pack(job["pack"])
    return job,pack,root


def render_metrics(shadow,no_shadow,polygons):
    if shadow is None or no_shadow is None or shadow.ndim!=3 or shadow.shape[2]!=4 or shadow.shape!=no_shadow.shape:
        raise ValueError("matching rendered RGBA pair required")
    alpha=shadow[:,:,3]
    mask=np.zeros(alpha.shape,np.uint8)
    for poly in polygons:cv2.fillConvexPoly(mask,np.round(poly).astype(np.int32),255)
    mask=cv2.dilate(mask,np.ones((7,7),np.uint8))
    change=alpha.astype(float)-no_shadow[:,:,3].astype(float)
    outside=mask==0
    shadow_pixels=int(np.count_nonzero((change>3)&outside))
    zero=float(np.mean(alpha==0));opaque=int(np.count_nonzero(no_shadow[:,:,3]>250))
    return {"transparent_fraction":zero,"opaque_proxy_pixels":opaque,
            "shadow_pixels_outside_proxy":shadow_pixels,
            "passed":bool(zero>.05 and opaque>100 and shadow_pixels>20),
            "scope":"alpha transport and diagnostic shadow presence, not a lighting match"}


def finish(a):
    job,pack,root=load_job(a.job);out=Path(job["outdir"])
    write_json(out/"review.json",{"status":"checking","production_ready":False})
    audit=read(out/"reopened_audit.json")
    if audit.get("blend_sha256")!=sha256(out/"proxy.blend"):
        raise ValueError("proxy scene changed after reopen audit")
    if not audit["passed"]:raise ValueError("reopened proxy checks failed")
    surface=read(job["fit"]);data=read(job["cameras"])
    T=np.asarray(audit["recon_to_world"]);K=np.asarray(job["K"])
    technical=audit["passed"];contacts=[];rows=[]
    for proxy in audit["proxies"]:
        config=next(p for p in job["proxies"] if p["name"]==proxy["name"])
        vertices=np.array(proxy["vertices"])
        checks=geometry_checks(vertices,np.array(config["dimensions_m"]));technical &= all(checks.values())
        for validation in surface["patch_validation"]:
            ref=validation["reference_frame"];frame=validation["frame"]
            ref_pixels=project_world(vertices,T,data["frames"][str(ref)]["cam2recon"],K)
            target=project_world(vertices,T,data["frames"][str(frame)]["cam2recon"],K)
            c=contact_transfer(ref_pixels[:4],target[:4],validation);c["proxy"]=proxy["name"];contacts.append(c)
            # Height cue: discrepancy of a real 3-D top from a flat image warp.
            # This is a predicted effect, not an observed physical top error.
            flat=contact_transfer(ref_pixels[4:],target[4:],validation)
            rows.append({"proxy":proxy["name"],"frame":frame,"height_m":config["dimensions_m"][2],
                         "predicted_top_vs_flat_warp_median_px":flat.get("median_px"),
                         "top_observed_reference":None})
    write_json(out/"contact_checks.json",contacts)
    write_json(out/"height_cues.json",rows)
    overlays={}
    ratio=job["resolution_percentage"]/100
    for f in job["render_frames"]:
        plate=image_at(pack,root,f);canvas=plate.copy()
        for proxy in audit["proxies"]:
            v=np.array(proxy["vertices"])
            xy=project_world(v,T,data["frames"][str(f)]["cam2recon"],K)
            for i,j in BOX_EDGES:
                color=(255,100,230) if min(i,j)>=4 else ((80,255,80) if max(i,j)<4 else (0,220,255))
                cv2.line(canvas,tuple(np.round(xy[i]).astype(int)),tuple(np.round(xy[j]).astype(int)),color,2)
            cfg=next(p for p in job["proxies"] if p["name"]==proxy["name"])
            label=cfg["name"].replace("__PROXY_","")+" h=%dmm"%round(cfg["dimensions_m"][2]*1000)
            anchor=np.round(xy[4]).astype(int)
            cv2.putText(canvas,label,tuple(anchor),cv2.FONT_HERSHEY_SIMPLEX,.6,(255,255,255),2)
            for factor,color in ((.5,(255,180,0)),(1.5,(0,150,255))):
                alternate=v.copy();alternate[4:,2]*=factor
                top=project_world(alternate,T,data["frames"][str(f)]["cam2recon"],K)[4:]
                cv2.polylines(canvas,[np.round(top).astype(int)],True,color,1)
        cv2.putText(canvas,"Virtual height test: 40 / 80 / 120 mm; no observed top reference",(20,35),cv2.FONT_HERSHEY_SIMPLEX,.75,(255,255,255),2)
        imwrite(out/("wire_%04d.png"%f),canvas);overlays[f]=plate
    renders=[];composites=[]
    if a.render:
        blender(a.blender,out/"proxy.blend","proxy_blender_bridge.py",["--job",a.job,"--mode","render"],out/"render.log",timeout=600)
        for f,plate in overlays.items():
            shadow=cv2.imdecode(np.frombuffer((out/"renders"/("f%04d_shadow.png"%f)).read_bytes(),np.uint8),cv2.IMREAD_UNCHANGED)
            no=cv2.imdecode(np.frombuffer((out/"renders"/("f%04d_no_shadow.png"%f)).read_bytes(),np.uint8),cv2.IMREAD_UNCHANGED)
            polygons=[]
            for row in audit["frames"][str(f)]:
                polygons.append(cv2.convexHull(np.float32(row["pixels"])*ratio).reshape(-1,2))
            metric=render_metrics(shadow,no,polygons);metric["frame"]=f;renders.append(metric)
            plate=cv2.resize(plate,(shadow.shape[1],shadow.shape[0]),interpolation=cv2.INTER_AREA)
            alpha=shadow[:,:,3:4].astype(float)/255
            composite=np.uint8(np.clip(shadow[:,:,:3]*alpha+plate*(1-alpha),0,255))
            cv2.putText(composite,"Frame %d | diagnostic light | physical height unverified"%f,(12,24),cv2.FONT_HERSHEY_SIMPLEX,.5,(255,255,255),1)
            imwrite(out/("composite_%04d.png"%f),composite);composites.append(composite)
        imwrite(out/"contact_sheet.png",np.concatenate(composites,axis=0))
    write_json(out/"render_checks.json",renders)
    status=review_status(technical,contacts,bool(renders and all(r["passed"] for r in renders)))
    result=dict(status,schema="proxy-review-v1",pack_id=job["pack_id"],contacts=contacts,height_cues=rows,
                render_checks=renders,calibration=job["calibration"],blend=str(out/"proxy.blend"),
                input_hashes=job["hashes"],script_sha256=job["script_sha256"],
                scope="sampled planar contact checks + all-solved-frame proxy projection, no physical top/lighting/occlusion acceptance")
    # Check originals again after all independent Blender processes.
    load_job(a.job)
    write_json(out/"review.json",result)
    print(json.dumps(status,indent=2));print(out/"review.json")


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("prepare")
    for arg in ("pack","delivery","placement","outdir","blender"):q.add_argument("--"+arg,required=True)
    q.add_argument("--render-frames",default="1,49,97");q.add_argument("--resolution-percentage",type=int,default=50)
    q.add_argument("--samples",type=int,default=32)
    q=sub.add_parser("finish");q.add_argument("--job",required=True);q.add_argument("--blender",required=True)
    q.add_argument("--render",action="store_true")
    a=p.parse_args();{"prepare":prepare,"finish":finish}[a.command](a)


if __name__=="__main__":main()
