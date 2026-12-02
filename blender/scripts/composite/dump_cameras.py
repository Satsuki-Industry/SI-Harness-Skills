# -*- coding: utf-8 -*-
"""导出若干帧的相机矩阵 + 内参（供多帧一致性打分用）。

输出 JSON：
  {"K": {"f_px":..,"cx":..,"cy":..,"W":..,"H":..},
   "frames": {"48": {"M_cam2recon": [[..4x4..]], "recon2cam": [[..]]}, ...}}
其中 `cf.matrix` 是 **camera→recon**；投影时用 recon2cam = cf.matrix.inverted()。
"""
import bpy
import sys
import os
import json

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = argv[0]
frames = [int(v) for v in argv[1].split(",")]

clip = bpy.data.movieclips[0]
obj = clip.tracking.objects.active
recon = obj.reconstruction
W, H = int(clip.size[0]), int(clip.size[1])
f_px = float(clip.tracking.camera.focal_length_pixels)
tc=clip.tracking.camera
cx,cy_bottom=map(float,tc.principal_point_pixels)
rep = {"K": {"f_px": f_px, "cx": cx, "cy": H-cy_bottom, "W": W, "H": H},
       "coordinate_space":"raw_pixel_top_left",
       "distortion":{"model":tc.distortion_model,"k":[tc.k1,tc.k2,tc.k3],"pixel_aspect":tc.pixel_aspect},
       "note":"Raw pixel observations include distortion; use surface_workflow.py for rectified review.",
       "frames": {}}
for f in frames:
    cf = next((c for c in recon.cameras if int(c.frame) == f), None)
    if cf is None:
        continue
    M = [list(row) for row in cf.matrix]
    inv = [list(row) for row in cf.matrix.inverted()]
    rep["frames"][str(f)] = {"cam2recon": [[float(v) for v in r] for r in M],
                             "recon2cam": [[float(v) for v in r] for r in inv]}
with open(out, "w", encoding="utf-8") as fh:
    json.dump(rep, fh, ensure_ascii=False, indent=2)
print("[CAMS] " + json.dumps({"out": os.path.abspath(out), "n": len(rep["frames"]),
      "f_px": round(f_px, 3), "size": [W, H]}, ensure_ascii=False), flush=True)
