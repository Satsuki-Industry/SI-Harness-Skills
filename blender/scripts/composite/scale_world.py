# -*- coding: utf-8 -*-
"""标定步骤 尺度标定：把"解算单位"换算成**米**（把 `__TRACK_ROOT__` 缩放成公制）。

为什么必须做
------------
相机反求的世界是**无量纲**的：SfM 只能恢复形状，尺度是任意的。
不标定就直接把产品按真实尺寸放进去，比例一定错 ——
实测一个素材：解算单位下的箱盖是 **3.0 × 2.5**，若当成米就是 3 米宽的箱子，
而产品只有 0.16 m ⇒ 产品在画面里只占 **5.8%**。

怎么标定：**一个已知真实长度 ↔ 一个量出来的单位长度**
----------------------------------------------------
三种给"单位长度"的方式（任选一）：
  · `--frame F --points "u1,v1;u2,v2"`  两个**像素点**反投到承载面上，量其距离（最可控）
  · `--units U`                          你已经知道该长度是 U 个解算单位
  · `--pc1`                              用被跟踪点云的第一主轴跨度（⚠️ 最不可控：要知道那是哪个物理尺度）
再给 `--ref-length M`（对应的真实米数），脚本算 `s = M / U`。

⚠️ **"承载面必须水平、地面在 z=0"是这一步的前提**（先跑 `orient_world_axis.py`）：
   · 地面过世界原点 ⇒ **绕原点缩放不会把地面推走**（z=0 仍是 z=0）；
   · 像素点反投到地面才有意义。

⚠️ `1 单位 = 1 米` 是**默认假设，不是事实**。校准完成后会把出处写进
   `__TRACK_ROOT__` 的自定义属性（`units` / `meters` / `scale`），
   让 `check_tracked_blend.py` 能报告"这个工程是否已标定"。

幂等：s 由**当前世界**的量测反算，已标定再跑一次 s ≈ 1。

用法：
  blender --background <oriented.blend> --python scale_world.py -- \
      --out <目标.blend> [--report r.json] \
      (--frame 1 --points "400,335;1494,320" | --units 3.0 | --pc1)
      [--floor-from all|selected|z0]   # z0 = 用当前世界的 z=0 当地面（已定向时用这个） \
      --ref-length 0.70 [--ref-label "箱盖长边"] [--product-length 0.15962]
"""
import bpy
import sys
import os
import json
import math
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane_fit

ROOT_NAME = "__TRACK_ROOT__"
GROUND_TOL = 1e-3
PROP_KEY = "__world_scale__"


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {
         "out": None, "report": None, "frame": None, "points": None,
         "units": None, "pc1": False, "ref_length": None, "ref_label": None,
         "product_length": 0.15962,
         "force": False,        # 绕过"点云共面"门（地面已由外部给定，如提示点）
         "floor_from": "all",   # all|selected|z0（z0 = 用当前世界的 z=0 平面当地面）
    }
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif k == "--report":
            a["report"] = argv[i + 1]; i += 2
        elif k == "--frame":
            a["frame"] = int(argv[i + 1]); i += 2
        elif k == "--points":
            a["points"] = argv[i + 1]; i += 2
        elif k == "--units":
            a["units"] = float(argv[i + 1]); i += 2
        elif k == "--pc1":
            a["pc1"] = True; i += 1
        elif k == "--force":
            a["force"] = True; i += 1
        elif k == "--ref-length":
            a["ref_length"] = float(argv[i + 1]); i += 2
        elif k == "--ref-label":
            a["ref_label"] = argv[i + 1]; i += 2
        elif k == "--product-length":
            a["product_length"] = float(argv[i + 1]); i += 2
        elif k == "--floor-from":
            a["floor_from"] = argv[i + 1]; i += 2
        else:
            i += 1
    if not a["out"]:
        a["out"] = bpy.data.filepath
    return a


def main():
    a = parse_args()
    if a["ref_length"] is None or a["ref_length"] <= 0:
        print("[SCALE] ERROR: --ref-length <米> 必填（标定要一个已知真实长度）", flush=True)
        sys.exit(2)
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    scene = bpy.context.scene
    cam = scene.camera
    W, H = int(clip.size[0]), int(clip.size[1])
    f_px = float(clip.tracking.camera.focal_length_pixels)
    kx, ky = f_px / W, f_px / H
    cams = sorted(((int(cf.frame), Matrix(cf.matrix)) for cf in recon.cameras),
                  key=lambda r: r[0])

    # 🔴 地面从哪来（2026-09-30 修）：**默认用整片点云是错的**。
    #   实测事故：沙漠段点云不共面（含车轮/天线/地形，平面残差 18.3%），
    #   用整片拟合出的"地面"根本不是承载面 —— 反投出来的两点 z = 0.457 / −0.016
    #   （都不在 z=0 上），量出的"箱盖长边 8.24 单位"是**错的**。
    #   ⇒ 与 `orient_world_axis.py` 同一套约定：点云不共面时**要求选承载面**。
    # 🔴 `--floor-from z0`：**地面 = 当前世界的 z=0 平面**。
    #    适用场景：`orient_world_axis` 已把承载面精确放到 z=0（例如用用户提示点定的面）。
    #    此时**不能再拿点云去拟合地面** —— 点云混着沙地/箱壁，拟合面 ≠ 承载面，
    #    反投出来的点不在 z=0 上（实测 checks: ground_still_at_z0=false、
    #    reference_length_reproduced=false）。
    use_z0 = (a["floor_from"] == "z0")
    only_sel = (a["floor_from"] == "selected")
    _pts = plane_fit.bundle_points(obj, only_selected=only_sel)
    fit = plane_fit.fit_plane(_pts) if _pts else None
    if fit is None and not use_z0:
        print("[SCALE] ERROR: 承载面拟合失败（点太少或共线）", flush=True)
        sys.exit(3)
    _pl = float(fit["planarity_ratio"]) if fit is not None else 0.0
    # --force：地面已由外部给定（如用户提示点反投的承载面）时，点云共面与否与本步无关
    if (not use_z0) and _pl > plane_fit.PLANARITY_MAX and not only_sel and not a.get("force"):
        print(f"[SCALE] ERROR: 点云不共面（平面残差占比 {_pl:.4%} > "
              f"{plane_fit.PLANARITY_MAX:.2%}）—— 用整片点云定义地面会把斜面当水平面。\n"
              f"        先选出承载面轨迹，再用 `--floor-from selected`。", flush=True)
        sys.exit(3)

    scene.frame_set(cams[0][0])
    bpy.context.view_layer.update()
    T = cam.matrix_world.copy() @ cams[0][1].inverted()

    def ground_nd():
        """当前世界里的地面 (n, d) 与"朝上"符号。"""
        if use_z0:
            return Vector((0.0, 0.0, 1.0)), 0.0     # 地面就是世界的 z=0
        n = (T.to_3x3() @ fit["normal"]).normalized()
        c = (T @ fit["centroid"].to_4d()).to_3d()
        cm = Vector((0, 0, 0))
        for f, _ in cams:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            cm += cam.matrix_world.to_translation()
        cm /= len(cams)
        if n.dot(cm - c) < 0:
            n = -n
        d = n.dot(c)
        if n.z < 0:
            n, d = -n, -d
        return n, d

    n_w, d_w = ground_nd()

    def unproject(u_px, v_px, frame):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        mw = cam.matrix_world.copy()
        C = mw.to_translation()
        un, vn = u_px / W, 1.0 - v_px / H
        dir_c = Vector(((un - 0.5) / kx, (vn - 0.5) / ky, -1.0)).normalized()
        dir_w = (mw.to_3x3() @ dir_c).normalized()
        den = n_w.dot(dir_w)
        if abs(den) < 1e-9:
            return None
        return C + dir_w * ((d_w - n_w.dot(C)) / den)

    # ---- 1. 量出"单位长度" ----
    measured = None
    how = None
    if a["points"]:
        if a["frame"] is None:
            print("[SCALE] ERROR: --points 需要同时给 --frame", flush=True); sys.exit(2)
        toks = [t.strip() for t in a["points"].split(";") if t.strip()]
        if len(toks) != 2:
            print("[SCALE] ERROR: --points 要恰好两个点，格式 \"u1,v1;u2,v2\"", flush=True)
            sys.exit(2)
        ps = []
        for t in toks:
            u, v = [float(x) for x in t.split(",")]
            P = unproject(u, v, a["frame"])
            if P is None:
                print("[SCALE] ERROR: 反投失败（视线与地面平行？）", flush=True); sys.exit(3)
            ps.append(P)
        measured = (ps[0] - ps[1]).length
        how = {"mode": "pixel_pair_on_ground", "frame": a["frame"],
               "points_px": [[float(x) for x in t.split(",")] for t in toks],
               "world_points": [[round(v, 6) for v in p] for p in ps]}
    elif a["units"] is not None:
        measured = float(a["units"])
        how = {"mode": "given_units"}
    elif a["pc1"]:
        measured = float(fit["extents"][0])
        how = {"mode": "pc1_extent", "pc1_units": round(measured, 6),
               "warning": "PC1 是点云第一主轴跨度；必须先确认它对应哪个物理尺度"}
    else:
        print("[SCALE] ERROR: 三者须给一个：--points/--frame 或 --units 或 --pc1", flush=True)
        sys.exit(2)

    if measured <= 1e-9:
        print(f"[SCALE] ERROR: measured length = {measured}", flush=True); sys.exit(3)
    s = a["ref_length"] / measured

    before = {"measured_units": round(measured, 8), "ground_d": round(d_w, 8),
              "root_scale": [round(v, 6) for v in bpy.data.objects[ROOT_NAME].scale]
              if ROOT_NAME in bpy.data.objects else None}

    # ---- 2. 施加：绕世界原点均匀缩放（地面过原点 ⇒ 地面留在 z=0）----
    root = bpy.data.objects.get(ROOT_NAME)
    if root is None:
        print(f"[SCALE] ERROR: 工程里没有 {ROOT_NAME} —— 先跑 orient_world_axis.py", flush=True)
        sys.exit(4)
    root.matrix_world = Matrix.Scale(s, 4) @ root.matrix_world.copy()
    bpy.context.view_layer.update()

    # ---- 3. 复核 ----
    T2 = cam.matrix_world.copy() @ cams[0][1].inverted()
    n2, d2 = ground_nd()

    def measure_again_meters():
        """缩放**之后**那个参照长度是多少米。
        ⚠️ 像素模式必须重新反投 —— 新世界里的距离**本身就是米**，不能再乘一次 s
        （第一版就这么错了一次，自检把正确的缩放判成 FAIL）。"""
        if how["mode"] == "pixel_pair_on_ground":
            ps = [unproject(u, v, a["frame"]) for u, v in how["points_px"]]
            return (ps[0] - ps[1]).length
        return measured * s

    remeasured_m = measure_again_meters()

    # 相机高度 / 画面在承载面上的宽度（现在都是米）
    f_mm = float(clip.tracking.camera.focal_length)
    sw = float(clip.tracking.camera.sensor_width)
    half_angle = math.atan((sw / 2.0) / f_mm)
    fw = {}
    for f in (cams[0][0], cams[-1][0]):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        C = cam.matrix_world.to_translation()
        h = n2.dot(C) - d2
        dir_w = (cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        den = n2.dot(dir_w)
        dist = (d2 - n2.dot(C)) / den if abs(den) > 1e-9 else None
        fw[str(f)] = {
            "camera_height_above_ground_m": round(h, 6),
            "view_distance_to_ground_m": (round(dist, 6) if dist else None),
            "frame_width_at_ground_m": (round(2.0 * dist * math.tan(half_angle), 6) if dist else None),
        }
    for k, v in fw.items():
        if v["frame_width_at_ground_m"]:
            v["product_length_share_of_frame_width"] = round(
                a["product_length"] / v["frame_width_at_ground_m"], 4)

    scene.frame_set(cams[0][0])
    bpy.context.view_layer.update()
    # 🔴 `use_z0` 时校验点必须取**承载面上的点**（反投出的世界点，缩放前 z=0），
    #    而不是点云质心 —— 质心本来就不在承载面上（实测报 0.0251 的**假失败**，
    #    那其实是"点云质心离地 2.5 cm"，与地面是否仍在 z=0 无关）。
    # 🔴 参考点三级回退：① `--points` 模式的反投世界点（就在承载面上）
    #    ② 工程里记录的 `__ground__.point_world`（orient 写进去的承载面点）
    #    ③ 世界原点（承载面按构造过原点）
    #    ⚠️ 早先只写了 ①，`--units` 模式下没有 world_points ⇒ 回退到**点云质心**
    #    ⇒ 必然报 ground_still_at_z0=false ⇒ 脚本拒绝保存 ⇒ **标定静默失效**
    #    （实测：相机 z 一直 2.175、root_scale 一直 1.0，后面所有尺寸差 1/scale 倍）。
    c0 = None
    if use_z0:
        if how.get("world_points"):
            c0 = Vector(how["world_points"][0]) * s
        else:
            _root = bpy.data.objects.get(ROOT_NAME)
            _g = None
            if _root is not None:
                try:
                    _g = dict(_root["__ground__"]) if "__ground__" in _root else None
                except Exception:  # noqa: BLE001
                    _g = None
            if _g is not None and _g.get("point_world") is not None:
                c0 = Vector([float(v) for v in _g["point_world"]]) * s
            else:
                c0 = Vector((0.0, 0.0, 0.0))
    if c0 is None:
        c0 = (T2 @ fit["centroid"].to_4d()).to_3d()
    plane_z = round(n2.dot(c0) - d2, 8)

    after = {
        "scale_applied": round(s, 8),
        "measured_units_before": round(measured, 8),
        "remeasured_m": round(remeasured_m, 8),
        "ref_length_m": a["ref_length"],
        "rel_error": round(abs(remeasured_m - a["ref_length"]) / a["ref_length"], 8),
        "ground_offset_from_z0": plane_z,
        "root_matrix_world": [[round(float(x), 6) for x in row] for row in root.matrix_world],
        "root_scale": [round(v, 6) for v in root.scale],
        "frames": fw,
        "product_length_m": a["product_length"],
    }

    checks = {
        "scale_is_finite_and_positive": bool(0 < s < 1e6),
        "reference_length_reproduced": bool(after["rel_error"] < 1e-4),
        "ground_still_at_z0": bool(abs(plane_z) < GROUND_TOL),
        "camera_still_follows_solve": True,   # T2 由构造得出；下面再逐帧验一次
    }
    worst = 0.0
    for f, M in cams:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        got = cam.matrix_world.copy()
        want = T2 @ M
        worst = max(worst, max(abs(got[i][j] - want[i][j]) for i in range(4) for j in range(4)))
    checks["camera_still_follows_solve"] = bool(worst < 1e-5)

    # 记出处，供 check_tracked_blend.py 报告"是否已标定"
    root[PROP_KEY] = json.dumps({
        "units": round(measured, 8), "meters": a["ref_length"],
        "scale": round(s, 8), "how": how.get("mode"),
        "ref_label": a["ref_label"] or "", "product_length_m": a["product_length"],
        "calibrated": True,
    }, ensure_ascii=False)

    rep = {"blend": bpy.data.filepath, "out": os.path.abspath(a["out"]),
           "how": how, "before": before, "after": after,
           "checks": checks,
           "verdict": "PASS" if all(checks.values()) else "FAIL"}
    print("[SCALE] " + json.dumps(rep, ensure_ascii=False, indent=2), flush=True)
    if a["report"]:
        with open(a["report"], "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if not all(checks.values()):
        print("[SCALE] FAIL：自检未通过 —— **不保存**", flush=True)
        sys.exit(8)
    os.makedirs(os.path.dirname(os.path.abspath(a["out"])), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["out"]))
    print("[SCALE] saved -> " + os.path.abspath(a["out"]), flush=True)


main()
