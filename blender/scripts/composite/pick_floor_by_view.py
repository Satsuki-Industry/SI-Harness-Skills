# -*- coding: utf-8 -*-
"""按「**相机在看的那张面**」选承载面 —— 不重解，只改 `select` 标志。

为什么需要
----------
沙段实测：迭代拟合"平面度最优"会收敛到**箱盖远边那条竖边/侧壁**
（法向 ≈ −Y ⇒ 定向后相机变"平视" 89.5°，与画面明显俯视矛盾）。
而且它不是共线问题（`spread = PC2/PC1 = 0.333` 通过）⇒ 共线判据救不了。

做法：**在点集里搜"相机正对着的那张面"**
  · 平面候选用随机三元组生成（RANSAC），内点 = 残差 < tol；
  · 只接受 **俯角 `depression = 90° − ∠(视轴, 法向)` 落在 [min,max] 区间** 的候选
    （竖直侧壁的俯角 ≈ 90°，直接被挡掉）；
  · 再要求 **二维铺展 `PC2/PC1 ≥ min_spread`** 与 **内点数 ≥ min_tracks**；
  · 在内点数相同时取 rms 更小者。

⚠️ 只写 `select` 标志（并可选把其余轨迹的 marker mute 掉），**不改解算数据**。幂等。

用法：
  blender --background <tracked.blend> --python pick_floor_by_view.py -- \
      --out <目标.blend> [--report r.json] \
      [--tol-ratio 0.006] [--min-tracks 8] [--min-spread 0.25] \
      [--depression 8,70] [--trials 4000] [--mute-others]
"""
import bpy
import sys
import os
import json
import math
import random

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane_fit
from mathutils import Matrix, Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"out": None, "report": None, "tol_ratio": 0.006, "min_tracks": 8,
         "min_spread": 0.25, "depression": "8,70", "trials": 4000,
         "mute_others": False, "seed": 12345, "prefer": "inliers"}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif k == "--report":
            a["report"] = argv[i + 1]; i += 2
        elif k == "--tol-ratio":
            a["tol_ratio"] = float(argv[i + 1]); i += 2
        elif k == "--min-tracks":
            a["min_tracks"] = int(argv[i + 1]); i += 2
        elif k == "--min-spread":
            a["min_spread"] = float(argv[i + 1]); i += 2
        elif k == "--depression":
            a["depression"] = argv[i + 1]; i += 2
        elif k == "--trials":
            a["trials"] = int(argv[i + 1]); i += 2
        elif k == "--mute-others":
            a["mute_others"] = True; i += 1
        elif k == "--seed":
            a["seed"] = int(argv[i + 1]); i += 2
        elif k == "--prefer":
            a["prefer"] = argv[i + 1]; i += 2
        else:
            i += 1
    return a


def main():
    a = parse_args()
    if not a["out"]:
        a["out"] = bpy.data.filepath
    random.seed(a["seed"])
    dep_lo, dep_hi = [float(x) for x in a["depression"].split(",")]

    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    tracks = [t for t in obj.tracks if getattr(t, "has_bundle", False)]
    pts = [t.bundle.copy() for t in tracks]
    n = len(pts)
    if n < a["min_tracks"]:
        print(f"[PICK] FATAL: 只有 {n} 条带 bundle 的轨迹", flush=True); sys.exit(5)

    # 相机视轴（recon）。recon = 首帧相机坐标系 ⇒ 首帧视轴恒为 (0,0,-1)，
    # 但为稳妥仍从矩阵取，便于将来换帧。
    cf1 = next(c for c in recon.cameras if int(c.frame) == 1)
    M1 = Matrix(cf1.matrix)
    C1 = M1.to_translation()
    view1 = (M1.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()

    span = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
    tol = a["tol_ratio"] * span
    print(f"[PICK] n={n} span={span:.4f} tol={tol:.6f} "
          f"depression 窗口=[{dep_lo},{dep_hi}]", flush=True)

    def eval_plane(idx):
        f = plane_fit.fit_plane([pts[i] for i in idx])
        if f is None:
            return None
        nn = f["normal"].normalized()
        if (C1 - f["centroid"]).dot(nn) < 0:
            nn = -nn
        cos_vn = abs(max(-1.0, min(1.0, view1.dot(nn))))   # 取 abs：法向符号任意
        depression = 90.0 - math.degrees(math.acos(cos_vn))
        ex = sorted(f["extents"], reverse=True)
        spread = ex[1] / max(ex[0], 1e-9)
        return {"f": f, "nn": nn, "depression": depression, "spread": spread}

    best = None
    tested = 0
    for _ in range(a["trials"]):
        idx = random.sample(range(n), 3)
        p0, p1, p2 = (pts[i] for i in idx)
        nrm = (p1 - p0).cross(p2 - p0)
        if nrm.length < 1e-9:
            continue
        nrm.normalize()
        d = nrm.dot(p0)
        # 先快速取内点
        inl = [i for i in range(n) if abs(nrm.dot(pts[i]) - d) <= tol]
        if len(inl) < a["min_tracks"]:
            continue
        r = eval_plane(inl)
        tested += 1
        if r is None:
            continue
        if not (dep_lo <= r["depression"] <= dep_hi):
            continue
        if r["spread"] < a["min_spread"]:
            continue
        if a["prefer"] == "top":
            # 承载面 = **最上层**那张有铺展的面：以质心沿自身法向的高度为主要排序键
            height = r["f"]["centroid"].dot(r["nn"])
            key = (round(height, 4), len(inl), -r["f"]["rms"])
        else:
            key = (len(inl), -r["f"]["rms"])
        if best is None or key > best["key"]:
            best = {"key": key, "idx": inl, "depression": r["depression"],
                    "spread": r["spread"], "rms": r["f"]["rms"],
                    "planarity": r["f"]["planarity_ratio"],
                    "normal": [round(v, 6) for v in r["nn"]],
                    "centroid": [round(v, 6) for v in r["f"]["centroid"]],
                    "height_along_normal": round(r["f"]["centroid"].dot(r["nn"]), 6)}

    if best is None:
        print(f"[PICK] FAIL：{a['trials']} 次采样（有效评估 {tested}）里没有"
              f"任何平面同时满足俯角窗口与铺展要求 —— "
              f"说明**箱盖面根本没被跟踪到**，只能重跟踪或外部给定地面", flush=True)
        sys.exit(8)

    keep = set(best["idx"])
    for t in obj.tracks:
        t.select = False
    for i, t in enumerate(tracks):
        t.select = (i in keep)

    muted = 0
    if a["mute_others"]:
        for i, t in enumerate(tracks):
            if i in keep:
                continue
            for m in t.markers:
                if not m.mute:
                    m.mute = True
                    muted += 1

    sel_px = []
    for i in sorted(keep):
        t = tracks[i]
        m = next((mm for mm in t.markers if int(round(mm.frame)) == 1), None)
        if m:
            sel_px.append([t.name, round(m.co[0] * 1920, 1),
                           round((1.0 - m.co[1]) * 1080, 1)])

    rep = {
        "blend": bpy.data.filepath, "out": os.path.abspath(a["out"]),
        "n_tracks_with_bundle": n, "trials": a["trials"],
        "planes_evaluated": tested, "tol": round(tol, 8),
        "picked": {"n_inliers": len(keep), "depression_deg": round(best["depression"], 4),
                   "spread_pc2_over_pc1": round(best["spread"], 6),
                   "rms": round(best["rms"], 8),
                   "planarity_ratio": round(best["planarity"], 8),
                   "normal_recon": best["normal"],
                   "centroid_recon": best["centroid"]},
        "selected_tracks": [tracks[i].name for i in sorted(keep)],
        "selected_frame1_px": sel_px,
        "muted_markers": muted,
        "checks": {"enough_inliers": len(keep) >= a["min_tracks"],
                   "camera_looks_at_plane": dep_lo <= best["depression"] <= dep_hi,
                   "spread_2d_enough": best["spread"] >= a["min_spread"]},
    }
    print("[PICK] " + json.dumps(rep, ensure_ascii=False, indent=2), flush=True)
    if a["report"]:
        with open(a["report"], "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if not all(rep["checks"].values()):
        print("[PICK] FAIL：自检未过 —— **不保存**", flush=True)
        sys.exit(9)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["out"]))
    print("[PICK] saved -> " + os.path.abspath(a["out"]), flush=True)


main()
