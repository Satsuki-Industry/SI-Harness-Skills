"""Resolve frozen marker tracks at one fixed focal length. Run inside Blender.

--video plate.mp4 --outdir <empty> --focal-mm 40 --run-id <id>
No tracking, pruning, GUI connection or source-file save is performed.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
import clip_context
from tracking_contract import fresh_solve,frame_gate,sha256,write_json


def marker_hash(obj):
    rows=[{"name":t.name,"weight":float(t.weight),
           "markers":[[int(m.frame),float(m.co.x),float(m.co.y),bool(m.mute)] for m in t.markers]}
          for t in obj.tracks]
    return hashlib.sha256(json.dumps(rows,sort_keys=True,allow_nan=False).encode()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--video",required=True);p.add_argument("--outdir",required=True)
    p.add_argument("--focal-mm",type=float,required=True);p.add_argument("--run-id",required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not math.isfinite(a.focal_mm) or a.focal_mm<=0:raise ValueError("positive finite focal required")
    out=Path(a.outdir).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError("empty focal attempt directory required")
    out.mkdir(parents=True,exist_ok=True)
    source=Path(bpy.data.filepath).resolve()
    report={"schema":"camera-hypothesis-v1","run_id":a.run_id,"ok":False,
            "source_blend":str(source),"source_sha256":sha256(source),
            "video_sha256":sha256(a.video),"focal_mm":a.focal_mm}
    ctx=None
    try:
        clips=[c for c in bpy.data.movieclips if c.tracking.objects.active.reconstruction.is_valid]
        if len(clips)!=1:raise ValueError("one valid camera track required")
        clip=clips[0];clip.filepath=str(Path(a.video).resolve())
        obj=clip.tracking.objects.active;settings=clip.tracking.settings
        report["tracks_sha256"]=marker_hash(obj);report["track_count"]=len(obj.tracks)
        report["keyframes"]=[obj.keyframe_a,obj.keyframe_b]
        report["original_auto_keyframes"]=bool(settings.use_keyframe_selection)
        settings.use_keyframe_selection=False
        settings.refine_intrinsics_focal_length=False
        settings.refine_intrinsics_principal_point=False
        settings.refine_intrinsics_radial_distortion=False
        settings.refine_intrinsics_tangential_distortion=False
        settings.use_tripod_solver=False
        clip.tracking.camera.focal_length=a.focal_mm
        ctx=clip_context.acquire(clip)
        if ctx is None:raise RuntimeError("CLIP_EDITOR unavailable")
        with bpy.context.temp_override(**ctx):recon=fresh_solve(bpy.ops.clip,obj)
        frames=sorted((int(c.frame),float(c.average_error)) for c in recon.cameras)
        report["tracks_after_sha256"]=marker_hash(obj)
        if report["tracks_sha256"]!=report["tracks_after_sha256"]:raise ValueError("solver changed frozen markers")
        start=int(clip.frame_start);end=start+int(clip.frame_duration)-1
        report.update(gate=frame_gate(frames,start,end,bool(recon.is_valid)),
                      per_frame=[{"frame":f,"error_px":e} for f,e in frames],
                      frame_range=[start,end],focal_solved_mm=float(clip.tracking.camera.focal_length))
        clip_context.release(ctx);ctx=None
        target=out/"hypothesis.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(target))
        report.update(ok=True,blend=str(target),blend_sha256=sha256(target))
        write_json(out/"solve.json",report)
    except Exception as error:
        report["error"]=str(error);write_json(out/"solve.json",report)
        raise
    finally:clip_context.release(ctx)


if __name__=="__main__":main()
