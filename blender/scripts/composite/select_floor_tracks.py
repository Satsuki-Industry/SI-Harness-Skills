# -*- coding: utf-8 -*-
"""把"承载面（箱盖）上的轨迹"选出来，供 `orient_world_axis.py --floor-from selected`
与 `scale_world.py --floor-from selected` 使用。

为什么需要
----------
沙漠段的点云**不是一张平面**（含车轮 / 天线基座 / 地形），所以那两个脚本会**正确地拒绝**
用整片点云做事 —— 那样会把"斜面当水平面"。必须先把**箱盖那批轨迹**挑出来。

做法：**迭代重加权拟合主导平面**（比按画面区域切更稳，不依赖"箱盖在下半屏"这种假设）：
  1. 用 `plane_fit.fit_plane`（**唯一实现**）对当前点集拟合；
  2. 丢掉残差 > k×中位残差的点；
  3. 用剩下的重新拟合，重复若干轮，直到内点集合稳定。

⚠️ 平面度**必须用 `plane_fit` 的口径**（`rms / 第二主轴跨度`）。
    本脚本第一版自己写了一套 `rms / 最大跨度`，得出 1.97% 的"看着很平"，
    而同一批点在 `plane_fit` 口径下是 **5.66%** —— **两套口径不能混用**。
⚠️ 🔴 **"平面度达标"不足以证明选对了承载面**（2026-09-30 沙段实测）：
    点云大半压在箱盖**远边**那条线上（**近共线**）时，平面拟合的平面度仍然很小（4.30%）
    ⇒ **假达标**，而法向根本不可定 —— 定向后相机视轴量出 89.5°（水平），与画面明显俯视矛盾。
    ⇒ 必须同时要求 **`spread = PC2/PC1 >= --min-spread`（默认 0.25）**：
      **近共线的点集一律拒绝**。
⚠️ 只写 `select` 标志，**不改任何 marker / 轨迹 / 解算数据**。幂等。

用法：
  blender --background <tracked.blend> --python select_floor_tracks.py -- \
      --out <目标.blend> [--report r.json] [--k 1.5] [--rounds 12] \
      [--target-planarity 0.02] [--min-tracks 10]
"""
import bpy
import sys
import os
import json
import math
from mathutils import Matrix, Vector

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE,
           os.path.join(_HERE, "..", "..", "..", "Tools")):
    if os.path.exists(os.path.join(_p, "plane_fit.py")):
        sys.path.insert(0, _p)
        break
import plane_fit


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"out": None, "report": None, "k": 1.5, "rounds": 12,
         "target_planarity": 0.02, "min_tracks": 10, "region": None, "min_spread": 0.25,
         "region_frame": 1, "min_depression": 8.0}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif k == "--report":
            a["report"] = argv[i + 1]; i += 2
        elif k == "--k":
            a["k"] = float(argv[i + 1]); i += 2
        elif k == "--rounds":
            a["rounds"] = int(argv[i + 1]); i += 2
        elif k == "--target-planarity":
            a["target_planarity"] = float(argv[i + 1]); i += 2
        elif k == "--min-tracks":
            a["min_tracks"] = int(argv[i + 1]); i += 2
        elif k == "--min-spread":
            a["min_spread"] = float(argv[i + 1]); i += 2
        elif k == "--region":
            a["region"] = [float(x) for x in argv[i + 1].split(",")]; i += 2
        elif k == "--region-frame":
            a["region_frame"] = int(argv[i + 1]); i += 2
        elif k == "--min-depression":
            a["min_depression"] = float(argv[i + 1]); i += 2
        else:
            i += 1
    return a


def main():
    a = parse_args()
    if not a["out"]:
        a["out"] = bpy.data.filepath
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    tracks = [t for t in obj.tracks if getattr(t, "has_bundle", False)]
    if len(tracks) < a["min_tracks"]:
        print(f"[FLOOR] FATAL: 只有 {len(tracks)} 条带 bundle 的轨迹", flush=True)
        sys.exit(5)
    pts = [t.bundle.copy() for t in tracks]

    # ---- 选候选集合 ----
    # 🔴 实测教训（2026-09-30）：**光靠"平面度最好"会挑到背景那张面**。
    #   沙漠段迭代拟合收敛到 17 点、平面度 4.3%（看着很达标），
    #   但那 17 条的画面均值全在 y=116–289（**背景沙地/车轮/天线**），
    #   箱盖上的轨迹（y=414–560）反而全被判成离群 ——
    #   定向后相机俯角量出 **89.5°（几乎水平）**，而画面明明是俯视箱盖。
    #   ⇒ **必须用画面证据限定候选区**，再用平面拟合在区内提纯；
    #     并且在报告里给出**语义自检**：相机必须"**看着**"这张面。
    if a["region"]:
        x0, y0, x1, y1 = a["region"]
        W, H = 1920, 1080
        try:
            W = int(bpy.data.movieclips[0].size[0]); H = int(bpy.data.movieclips[0].size[1])
        except Exception:
            pass
        f0 = a["region_frame"]
        cand = []
        for i, t in enumerate(tracks):
            m = next((mm for mm in t.markers if int(round(mm.frame)) == f0), None)
            if m is None:
                continue
            u = m.co[0] * W
            v = (1.0 - m.co[1]) * H
            if x0 <= u <= x1 and y0 <= v <= y1:
                cand.append(i)
        print(f"[FLOOR] 区域筛选（帧{f0} {x0},{y0}..{x1},{y1}）: "
              f"{len(cand)}/{len(tracks)} 条候选", flush=True)
    else:
        cand = list(range(len(tracks)))

    if len(cand) < a["min_tracks"]:
        print(f"[FLOOR] FATAL: 候选只有 {len(cand)} 条", flush=True); sys.exit(5)

    def fit(idx):
        return plane_fit.fit_plane([pts[i] for i in idx])

    keep = list(cand)
    k_eff = a["k"]
    history = []
    for r in range(a["rounds"]):
        f = fit(keep)
        if f is None:
            print("[FLOOR] FATAL: 拟合失败（点太少或共线）", flush=True); sys.exit(6)
        # ⚠️ **先判"够不够平"，够了就接受，不要再往里削**（第一版把判据放在削之后，
        #    于是一路削到 9 个点、撞上 min_tracks 而失败 —— 明明 17 个点时已经 4.3% 达标）。
        _sp = (sorted(f["extents"], reverse=True)[1]
               / max(sorted(f["extents"], reverse=True)[0], 1e-9))
        if (f["planarity_ratio"] <= a["target_planarity"]
                and _sp >= a["min_spread"]):
            history.append({"round": r, "k": round(k_eff, 4), "n_in": len(keep),
                            "n_out": len(keep), "rms": round(f["rms"], 8),
                            "planarity": round(f["planarity_ratio"], 8),
                            "accepted": True})
            print(f"[FLOOR] r{r}: in={len(keep)} 已达标 planarity="
                  f"{f['planarity_ratio']:.4%} spread={_sp:.3f} ⇒ 接受", flush=True)
            break
        n, c = f["normal"], f["centroid"]
        res = [abs((pts[i] - c).dot(n)) for i in keep]
        med = sorted(res)[len(res) // 2]
        thr = max(k_eff * med, 1e-9)
        newkeep = [keep[j] for j, x in enumerate(res) if x <= thr]
        history.append({"round": r, "k": round(k_eff, 4), "n_in": len(keep),
                        "n_out": len(newkeep), "rms": round(f["rms"], 8),
                        "planarity": round(f["planarity_ratio"], 8),
                        "median_res": round(med, 8), "threshold": round(thr, 8)})
        print(f"[FLOOR] r{r} k={k_eff:.2f}: in={len(keep)} -> {len(newkeep)} "
              f"planarity={f['planarity_ratio']:.4%} spread={_sp:.3f} "
              f"rms={f['rms']:.6f}", flush=True)
        if len(newkeep) < a["min_tracks"]:
            break
        if len(newkeep) == len(keep):
            if k_eff <= 0.6:
                keep = newkeep
                break
            k_eff = max(0.6, k_eff * 0.8)   # 稳定但还不够平 ⇒ 收紧 k 再试
            continue
        keep = newkeep

    f = fit(keep)
    for t in obj.tracks:
        t.select = False
    sel = set(keep)
    for i, t in enumerate(tracks):
        if i in sel:
            t.select = True

    dropped = [tracks[i] for i in range(len(tracks)) if i not in sel]
    drop_px = []
    for t in dropped:
        ms = list(t.markers)
        xs = [m.co[0] for m in ms]; ys = [m.co[1] for m in ms]
        drop_px.append({"track": t.name,
                        "mean_px": [round(sum(xs) / len(xs) * 1920, 1),
                                    round((1.0 - sum(ys) / len(ys)) * 1080, 1)]})

    # ---- 🔴 语义自检：相机必须"**看着**"这张面（不能是擦边的面）----
    #   在 recon 坐标系里算（世界尚未定向，但"看得出看不出来"是相似不变量）。
    #   实测教训：挑到背景面时，视轴与那张面几乎**平行**（俯角 0.5°）——
    #   单看"平面度 4.3%"完全看不出来。
    cf1 = next(c for c in obj.reconstruction.cameras if int(c.frame) == 1)
    M1 = Matrix(cf1.matrix)
    view1 = (M1.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    C1 = M1.to_translation()
    nn = f["normal"].normalized()
    if (C1 - f["centroid"]).dot(nn) < 0:
        nn = -nn
    cos_vn = abs(max(-1.0, min(1.0, view1.dot(nn))))   # 取 abs：法向符号任意
    depression = 90.0 - math.degrees(math.acos(cos_vn))   # 视轴与"面"的夹角
    perp = abs((C1 - f["centroid"]).dot(nn))
    spans = sorted(f["extents"], reverse=True)
    ratio = perp / max(spans[0] if spans else 1.0, 1e-9)
    _sp_f = (sorted(f["extents"], reverse=True)[1]
             / max(sorted(f["extents"], reverse=True)[0], 1e-9))
    sel_px = []
    for i in keep:
        t = tracks[i]
        ms = list(t.markers)
        f0 = next((m for m in ms if int(round(m.frame)) == 1), None)
        if f0:
            sel_px.append([t.name, round(f0.co[0] * 1920, 1),
                           round((1.0 - f0.co[1]) * 1080, 1)])
    rep = {
        "blend": bpy.data.filepath, "out": os.path.abspath(a["out"]),
        "n_tracks_total": len(obj.tracks), "n_with_bundle": len(tracks),
        "n_selected": len(keep), "k_final": round(k_eff, 4),
        "plane": {"normal_recon": [round(v, 6) for v in f["normal"]],
                  "centroid_recon": [round(v, 6) for v in f["centroid"]],
                  "rms": round(f["rms"], 8),
                  "planarity_ratio_planeFit": round(f["planarity_ratio"], 8),
                  "extents": [round(v, 6) for v in f["extents"]],
                  "spread_pc2_over_pc1": round(_sp_f, 6)},
        "history": history,
        "dropped_tracks_mean_px": drop_px,
        "selected_frame1_px": sel_px,
        "semantics": {
            "view_dir_recon_frame1": [round(v, 6) for v in view1],
            "plane_normal_recon_signed": [round(v, 6) for v in nn],
            "cos_view_normal": round(cos_vn, 6),
            "depression_deg": round(depression, 4),
            "camera_perp_dist_over_plane_span": round(ratio, 6),
            "note": "depression = 视轴与该面的夹角；**擦边**（≈0）说明选的不是相机在看的那张面",
        },
        "checks": {"enough_inliers": len(keep) >= a["min_tracks"],
                   "planar_enough": f["planarity_ratio"] <= a["target_planarity"],
                   "camera_looks_at_plane": depression >= a["min_depression"],
                   "spread_2d_enough": _sp_f >= a["min_spread"]},
    }
    ok = all(rep["checks"].values())
    print("[FLOOR] " + json.dumps(rep, ensure_ascii=False, indent=2), flush=True)
    if a["report"]:
        with open(a["report"], "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if not ok:
        print("[FLOOR] FAIL：自检未过（平面度或内点数）—— **不保存**", flush=True)
        sys.exit(8)
    os.makedirs(os.path.dirname(os.path.abspath(a["out"])), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["out"]))
    print("[FLOOR] saved -> " + os.path.abspath(a["out"]), flush=True)


main()
