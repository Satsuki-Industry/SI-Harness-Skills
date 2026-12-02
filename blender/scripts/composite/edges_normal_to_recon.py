# -*- coding: utf-8 -*-
"""把 Agent 检出的 n_cam 转成 recon 法向（供 orient 的 --normal-file 用）。"""
import bpy
import sys
import json
import os

import numpy as np
from mathutils import Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
src, out = argv[0], argv[1]

clip = bpy.data.movieclips[0]
obj = clip.tracking.objects.active
recon = obj.reconstruction
d = json.load(open(src, encoding="utf-8"))
f = int(d.get("frame", 1))
n_cam = np.array(d["n_cam"], dtype=float)
n_cam /= np.linalg.norm(n_cam)
cf = next(c for c in recon.cameras if int(c.frame) == f)
M = np.array([list(r) for r in Matrix(cf.matrix)], dtype=float)   # cam -> recon
n_rec = M[:3, :3] @ n_cam
n_rec /= np.linalg.norm(n_rec)
rep = {"n_recon": [float(v) for v in n_rec],
       "n_cam": [float(v) for v in n_cam],
       "frame": f,
       "source": "agent_vision_band_edges",
       "implied_depression_deg": d.get("implied_depression_deg"),
       "d1_dot_d2": d.get("d1_dot_d2"),
       "vanish_depth_px": d.get("vanish_depth_px")}
with open(out, "w", encoding="utf-8") as fh:
    json.dump(rep, fh, ensure_ascii=False, indent=2)
print("[AN] " + json.dumps({"out": os.path.abspath(out),
      "n_recon": [round(float(v), 6) for v in n_rec],
      "norm": round(float(np.linalg.norm(n_rec)), 9)}, ensure_ascii=False), flush=True)
