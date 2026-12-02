# -*- coding: utf-8 -*-
"""导出"解算相机 + 主平面"，供 `crosscheck_plane_homography.py` 做独立交叉验证。

坐标约定（**用实测 marker 标定过，不要改**）
----------------------------------------
· `MovieReconstructedCamera.matrix` 是 **camera→world**（相机位姿），
  world→camera = `inverse(matrix)`。
· Blender 相机朝 **−Z**，归一化投影矩阵（映射到渲染的 (u,v) ∈ [0,1]、y 向上）是
  `K_eff = [[-fx, 0, 0.5], [0, -fy, 0.5], [0, 0, 1]]`
  —— **只有前两列取负，0.5 那一列不取负**。
  实测四种组合：正向/+f **1037.9 px**、正向/−f 2220.3 px、取逆/+f 1156.8 px、
  **取逆/−f 0.2976 px** ✅（中位重投影误差，115 条观测）。
  二次确认：`CAMERA_SOLVER` 约束驱动的相机 `matrix_world` 与
  `reconstruction.cameras[f].matrix` 逐帧**逐元素完全相同**。
⚠️ 本文件同时导出 `observations`（实测 marker + 对应 bundle 点），
   就是为了让你能**自己重跑这个标定**，而不是相信上面的数字。

用法：
  blender --background <tracked.blend> --python export_plane_cam.py -- \
      --out <导出.json> [--frames 1,25,49,73,97]
"""
import bpy
import sys
import os
import json
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane_fit


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"out": None, "frames": "1,25,49,73,97"}
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif argv[i] == "--frames":
            a["frames"] = argv[i + 1]; i += 2
        else:
            i += 1
    if not a["out"]:
        print("ARGS_ERROR: --out required", flush=True); sys.exit(2)
    return a


def main():
    a = parse_args()
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    W, H = int(clip.size[0]), int(clip.size[1])
    f_px = float(clip.tracking.camera.focal_length_pixels)
    kx, ky = f_px / W, f_px / H

    fit = plane_fit.fit_plane(plane_fit.bundle_points(obj))
    if fit is None:
        print("[EXPORT] ERROR: too few bundle points", flush=True); sys.exit(4)
    n, c, d = fit["normal"], fit["centroid"], fit["normal"].dot(fit["centroid"])
    if d < 0:                       # 法向符号是任意的（见 plane_fit 模块头）；这里定个确定规则
        n, d = -n, -d

    want = [int(x) for x in a["frames"].split(",") if x.strip()]
    cams = {}
    for cf in recon.cameras:
        f = int(cf.frame)
        if f in want:
            cams[str(f)] = [[float(x) for x in row] for row in Matrix(cf.matrix)]

    obs = []
    want_set = set(want)
    for t in obj.tracks:
        if not t.has_bundle:
            continue
        b = Vector(t.bundle)
        for m in t.markers:
            if int(m.frame) in want_set:
                obs.append({"track": t.name, "frame": int(m.frame),
                            "u": float(m.co.x), "v": float(m.co.y),
                            "bundle": [float(b[0]), float(b[1]), float(b[2])]})

    res = {
        "blend": bpy.data.filepath,
        "size": [W, H],
        "focal_px": f_px,
        "focal_mm": float(clip.tracking.camera.focal_length),
        "sensor_width": float(clip.tracking.camera.sensor_width),
        "K_norm": [[kx, 0.0, 0.5], [0.0, ky, 0.5], [0.0, 0.0, 1.0]],
        "K_eff_note": "实际投影用 K_eff = [[-fx,0,0.5],[0,-fy,0.5],[0,0,1]]（前两列取负）",
        "matrix_semantics": "cameras[f] 是 camera->world；world->camera = inverse",
        "plane_normal": [float(x) for x in n],
        "plane_d": float(d),
        "plane_centroid": [float(x) for x in c],
        "n_points": fit["n_points"],
        "n_cameras": len(recon.cameras),
        "cameras": cams,
        "observations": obs,
    }
    with open(a["out"], "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    print("[EXPORT] " + json.dumps({k: v for k, v in res.items()
                                    if k not in ("cameras", "observations")},
                                   ensure_ascii=False), flush=True)
    print(f"[EXPORT] observations={len(obs)}  cameras={len(cams)}  -> {a['out']}", flush=True)


main()
