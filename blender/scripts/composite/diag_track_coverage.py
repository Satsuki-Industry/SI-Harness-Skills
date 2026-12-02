# -*- coding: utf-8 -*-
"""结构覆盖诊断 —— 识破"平面退化的假 PASS"。

为什么必须有这一步
------------------
逐帧重投影误差低、覆盖率 100%，**不等于**相机在整幅画面上被约束住。
实测（一个倾斜平面为主体的素材）：逐帧中位 **0.2842 px**、最大 0.5628 px、97/97 帧有相机，
而 **23 条存活轨迹全部落在主体的两个特征簇上**，重建点云 PCA 跨度 `4.25 × 1.17 × 0.054`、
**平面拟合残差 0.0117（＝主轴跨度的 1.0%）**、**背景零重建**。
⇒ 解算在"它有点的地方"很准，在没点的区域（背景、主体近端）只是**外推**。

本脚本回答的是 **"解算覆盖了哪些结构"**，不回答"解准不准"（那是 per_frame_error.py 的事）。
两个一起读，才能写出交付物的**适用范围**。

读法
----
· `planarity_ratio`（平面拟合残差 ÷ 第二主轴跨度）**越小越退化**：
  ~1% ⇒ 点云基本是一张平面，别声称重建了三维场景。
· `extent_along_pc1_pc2_pc3`：三个主轴跨度。第三维远小于前两维 ⇒ 共面。
· `depth_ratio`：各点到首帧相机的距离 max/min。接近 1 ⇒ 所有点在同一深度层。
· `tracks[]` 的 `mean_x/mean_y` 与 `spread`：看轨迹是否只聚成少数簇、
  以及它们落在画面的哪一块 —— 这就是"可信区"。

用法：
  blender --background <tracked.blend> --python diag_track_coverage.py -- \
      [--out report.json] [--top 40]
"""
import bpy
import sys
import json
import math
import os
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane_fit


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"out": None, "top": 40}
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif argv[i] == "--top":
            a["top"] = int(float(argv[i + 1])); i += 2
        else:
            i += 1
    return a


def main():
    a = parse_args()
    if not bpy.data.movieclips:
        print("[COV] ERROR: no MovieClip in this blend", flush=True)
        sys.exit(3)
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    W, H = clip.size

    tracks = []
    for t in obj.tracks:
        ms = [m for m in t.markers if not m.mute]
        if not ms:
            continue
        # marker.co 是归一化坐标（0..1，y 自下而上）→ 像素（左上原点）
        px = [(m.co.x * W, (1.0 - m.co.y) * H) for m in ms]
        xs = [p[0] for p in px]
        ys = [p[1] for p in px]
        tracks.append({
            "name": t.name,
            "n_markers": len(ms),
            "frame_min": int(min(int(m.frame) for m in ms)),
            "frame_max": int(max(int(m.frame) for m in ms)),
            "mean_x": round(sum(xs) / len(xs), 1),
            "mean_y": round(sum(ys) / len(ys), 1),
            "spread_x": round(max(xs) - min(xs), 1),
            "spread_y": round(max(ys) - min(ys), 1),
            "avg_error": round(float(t.average_error), 4),
            "has_bundle": bool(t.has_bundle),
        })

    pts = plane_fit.bundle_points(obj)
    fit = plane_fit.fit_plane(pts)
    cloud = None
    if fit is not None:
        c = fit["centroid"]
        cams = {int(cf.frame): Matrix(cf.matrix) for cf in recon.cameras}
        depths = []
        f0 = min(cams) if cams else None
        if f0 is not None:
            M0 = cams[f0]
            for p in pts:
                depths.append(-(M0 @ p).z)
        cloud = {
            "n_points": fit["n_points"],
            "centroid": [round(v, 6) for v in c],
            "extent_along_pc1_pc2_pc3": [round(v, 6) for v in fit["extents"]],
            "plane_rms_dist": round(fit["rms"], 8),
            "planarity_ratio": round(fit["planarity_ratio"], 6),
            "plane_normal": [round(v, 6) for v in fit["normal"]],
            "plane_normal_sign_note": "PCA 法向符号任意；要判朝向请用 orient_world_axis.py",
            "plane_frame": "reconstruction 坐标系（不是世界；世界 = recon 再经 __TRACK_ROOT__ 摆放）",
            "depth_min": round(min(depths), 6) if depths else None,
            "depth_max": round(max(depths), 6) if depths else None,
            "depth_ratio": round(max(depths) / min(depths), 4) if depths else None,
            "depth_reference_frame": f0,
        }

    cams_sum = None
    if recon.cameras:
        path = sorted(((int(cf.frame), Matrix(cf.matrix).to_translation(),
                        [math.degrees(x) for x in Matrix(cf.matrix).to_euler("XYZ")])
                       for cf in recon.cameras), key=lambda r: r[0])
        M1 = Matrix(recon.cameras[0].matrix)
        # ⚠️ cf.matrix 是 camera->world；平移增量直接相减即相机位移
        total = (path[-1][1] - path[0][1]).length
        diffs = [(path[i + 1][1] - path[i][1]).length for i in range(len(path) - 1)]
        cams_sum = {
            "n_cameras": len(path),
            "frame_range": [path[0][0], path[-1][0]],
            "total_translation": round(total, 6),
            "step_median": round(sorted(diffs)[len(diffs) // 2], 6) if diffs else 0.0,
            "rot_delta_deg": [round(path[-1][2][i] - path[0][2][i], 3) for i in range(3)],
            "sensor_width": float(clip.tracking.camera.sensor_width),
            "focal_mm": round(float(clip.tracking.camera.focal_length), 4),
            "note": "SfM 尺度任意：total_translation 不是米",
        }

    res = {
        "blend": bpy.data.filepath,
        "clip_size": [W, H],
        "n_tracks": len(tracks),
        "n_with_bundle": len(pts),
        "camera": cams_sum,
        "cloud": cloud,
        "tracks": sorted(tracks, key=lambda r: -r["n_markers"]),
    }
    print("[COV] " + json.dumps({k: v for k, v in res.items() if k != "tracks"},
                                ensure_ascii=False), flush=True)
    print("[COV] 轨迹（按标记数降序）：name / n / 帧区间 / 画面均值(px) / 覆盖范围(px) / err",
          flush=True)
    for t in res["tracks"][:a["top"]]:
        print(f"[COV]   {t['name']:<14} n={t['n_markers']:<4} f{t['frame_min']}-{t['frame_max']:<4} "
              f"mean=({t['mean_x']:>7.1f},{t['mean_y']:>6.1f}) "
              f"span=({t['spread_x']:>7.1f},{t['spread_y']:>6.1f}) err={t['avg_error']}", flush=True)
    if cloud:
        print(f"[COV] 点云：跨度 {cloud['extent_along_pc1_pc2_pc3']}  "
              f"平面残差 {cloud['plane_rms_dist']}（＝第二主轴跨度的 "
              f"{cloud['planarity_ratio'] * 100:.2f}%）  深度比 {cloud['depth_ratio']}", flush=True)
        if cloud["planarity_ratio"] < 0.05:
            print("[COV] ⚠️ 点云接近共面 ⇒ 这是**平面解**：交付必须写明适用范围，"
                  "不得声称重建了三维场景。", flush=True)
    if a["out"]:
        with open(a["out"], "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        print(f"[COV] report -> {a['out']}", flush=True)


main()
