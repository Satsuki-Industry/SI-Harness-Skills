# -*- coding: utf-8 -*-
"""决定性验证：用**被跟踪点**检验"真值平面诱导的单应"是否正确。

若单应/相机约定正确，则对任意落在承载面上的被跟踪点，
`H(p_48) == p_20`（像素）。残差大 ⇒ 我的约定错了，必须先修。

输出：每个点的残差 + 用**单应拟合**（DLT）从这些对应点反解出的 H，与理论 H 对比。
"""
import bpy
import sys
import json
import math

import numpy as np
from mathutils import Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ev = argv[0]
f_a, f_b = int(argv[1]), int(argv[2])          # 参考帧, 目标帧
normal_file, floor_file = argv[3], argv[4]
out_json = argv[5]

clip = bpy.data.movieclips[0]
obj = clip.tracking.objects.active
recon = obj.reconstruction
W, H = int(clip.size[0]), int(clip.size[1])
f_px = float(clip.tracking.camera.focal_length_pixels)
K = np.array([[-f_px, 0, W / 2.0], [0, f_px, H / 2.0], [0, 0, 1]], dtype=float)
Kinv = np.linalg.inv(K)

nf = json.load(open(normal_file, encoding="utf-8"))
fl = json.load(open(floor_file, encoding="utf-8"))
n_rec = np.array(nf["n_recon"], float); n_rec /= np.linalg.norm(n_rec)
C_rec = np.array(fl["plane_through_point_recon"], float)

ca = next(c for c in recon.cameras if int(c.frame) == f_a)
cb = next(c for c in recon.cameras if int(c.frame) == f_b)
Ma = np.array([list(r) for r in Matrix(ca.matrix)], dtype=float)   # cam_a -> recon
Mb = np.array([list(r) for r in Matrix(cb.matrix)], dtype=float)
X = np.linalg.inv(Mb) @ Ma                    # x_b = X x_a
R, t = X[:3, :3], X[:3, 3]
Mai = np.linalg.inv(Ma)
n_a = Mai[:3, :3] @ n_rec
C_a = Mai[:3, :3] @ C_rec + Mai[:3, 3]
d_a = float(n_a @ C_a)
Hthe = K @ (R + np.outer(t, n_a) / d_a) @ Kinv

# 收集在 a、b 两帧都有标记的**已解算**轨迹
def marker_px(tr, frame):
    for m in tr.markers:
        if int(round(m.frame)) == frame:
            return np.array([m.co[0] * W, (1.0 - m.co[1]) * H])
    return None

rows = []
for tr in obj.tracks:
    if not getattr(tr, "has_bundle", False):
        continue
    pa, pb = marker_px(tr, f_a), marker_px(tr, f_b)
    if pa is None or pb is None:
        continue
    ph = Hthe @ np.array([pa[0], pa[1], 1.0])
    ph = ph[:2] / ph[2]
    resid = float(np.linalg.norm(ph - pb))
    # 该点到承载面的距离（recon）
    bp = tr.bundle
    dist = abs(float(n_rec @ np.array([bp.x, bp.y, bp.z]) - n_rec @ C_rec))
    rows.append({"name": tr.name, "pa": [round(float(v), 1) for v in pa],
                 "pb": [round(float(v), 1) for v in pb],
                 "H_pa": [round(float(v), 1) for v in ph],
                 "resid_px": round(resid, 2),
                 "dist_to_plane_units": round(dist, 4)})
rows.sort(key=lambda r: r["resid_px"])
res = [r["resid_px"] for r in rows]
rep = {"frame_a": f_a, "frame_b": f_b, "n_points": len(rows),
       "theoretical_H": [[float(v) for v in row] for row in Hthe],
       "resid_median": (round(float(np.median(res)), 2) if res else None),
       "resid_max": (round(float(np.max(res)), 2) if res else None),
       "resid_p90": (round(float(np.percentile(res, 90)), 2) if res else None),
       "n_resid_lt_3px": int(sum(1 for r in res if r < 3)),
       "points": rows[:40]}
print("[HDIAG] " + json.dumps(rep, ensure_ascii=False, indent=1), flush=True)
with open(out_json, "w", encoding="utf-8") as fh:
    json.dump(rep, fh, ensure_ascii=False, indent=2)
