# -*- coding: utf-8 -*-
"""交付件验收（**只读**）：一次盖住"解算质量 + 交付形态 + 世界朝向"。

与另两个脚本的分工
------------------
· `setup_solver_camera.py` —— **建**相机（会写文件）＋ 自检
· `orient_world_axis.py`   —— **定向**世界（会写文件）＋ 自检
· 本脚本 —— **只查不改**。给"别人交来的 / 上一轮的"工程做验收，或当门证据的采集器。

五项（缺一不可）
----------------
1. **解算**：逐帧误差中位/最大、相机数、覆盖
2. **结构覆盖**：点云主轴跨度 / 平面度（低误差可能是"平面退化的假 PASS"）
3. **交付形态**：有 `CAMERA_SOLVER` 相机 ＋ 相机 = T ∘ 解算（T 是 recon→世界的摆放）
4. **世界朝向与地面**：**承载面法向与世界 +Z 的夹角 ≈ 0**（不是看相机 up！）
   ＋ **地面在 z = 0**（世界 z=0 是地面的通用约定）＋ 相机在平面上方
5. **剪辑源**：存在，且在项目目录内（`.blend` 指向工作区外的素材是常见缺陷）
6. **世界尺度已标定成公制**：反求的世界**默认无量纲**，不标定 ⇒ 产品按真实尺寸放进去比例必错。
   读 `__TRACK_ROOT__` 的 `__world_scale__` 出处；标定见 `scale_world.py`

退出码：0 = 全过；1 = 有项不过（stderr 会打印哪一项）。

用法：
  blender --background <tracked.blend> --python check_tracked_blend.py -- \
      --project-root <项目根> [--out report.json]；不提供项目根时，剪辑源的项目归属不通过。
"""
import bpy
import sys
import os
import json
import math
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane_fit

Z_UP_MAX_DEG = 0.05
CAM_EQ_TOL = 1e-5


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"out": None, "project_root": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif argv[i] == "--project-root":
            a["project_root"] = argv[i + 1]; i += 2
        else:
            i += 1
    return a


def clip_is_in_project(clip_path, project_root):
    if not clip_path or not project_root:
        return False
    root = os.path.normcase(os.path.realpath(project_root))
    clip = os.path.normcase(os.path.realpath(clip_path))
    try:
        return clip != root and os.path.commonpath([root, clip]) == root
    except ValueError:  # e.g. separate Windows volumes
        return False


def main():
    a = parse_args()
    if not bpy.data.movieclips:
        print("[CHECK] FAIL: no MovieClip", flush=True); sys.exit(1)
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    scene = bpy.context.scene
    cam = scene.camera
    out = {"blend": bpy.data.filepath}

    cams = sorted(((int(cf.frame), Matrix(cf.matrix)) for cf in recon.cameras),
                  key=lambda r: r[0])
    if not cams:
        print("[CHECK] FAIL: empty reconstruction", flush=True); sys.exit(1)
    per = sorted(float(cf.average_error) for cf in recon.cameras)
    span = clip.frame_duration
    out["1_solve"] = {
        "n_cameras": len(cams), "frame_range": [cams[0][0], cams[-1][0]], "span": span,
        "coverage": round(len(cams) / span, 4),
        "per_frame_median_px": round(per[len(per) // 2], 6),
        "per_frame_max_px": round(per[-1], 6),
        "global_average_px": round(float(recon.average_error), 6),
        "n_tracks": len(obj.tracks),
        "note": "阈值由项目门定义；本脚本只报数，不判通过线",
    }

    fit = plane_fit.fit_plane(plane_fit.bundle_points(obj))
    out["2_structure"] = ({
        "n_points": fit["n_points"],
        "extent_pc1_pc2_pc3": [round(v, 6) for v in fit["extents"]],
        "plane_rms": round(fit["rms"], 8),
        "planarity_ratio": round(fit["planarity_ratio"], 6),
        "degenerates_to_plane": bool(fit["planarity_ratio"] < plane_fit.PLANARITY_MAX),
        "note": "退化成平面 ⇒ 交付必须写明适用范围，不得声称重建了三维场景",
    } if fit else None)

    # ⚠️ 读 matrix_world 前必须先 frame_set + update：
    #    刚 open 的工程里约束还没求值，直接读会拿到未求值的矩阵（本脚本第一版就踩了）。
    scene.frame_set(cams[0][0])
    bpy.context.view_layer.update()
    con = [c for c in cam.constraints if c.type == "CAMERA_SOLVER"] if cam else []
    T = cam.matrix_world.copy() @ cams[0][1].inverted() if cam else None
    worst = None
    if cam is not None:
        worst = 0.0
        for f, M in cams:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            got = cam.matrix_world.copy()
            want = T @ M
            worst = max(worst, max(abs(got[i][j] - want[i][j]) for i in range(4) for j in range(4)))
    out["3_delivery_form"] = {
        "scene_camera": cam.name if cam else None,
        "camera_solver_constraints": len(con),
        "parent": cam.parent.name if (cam and cam.parent) else None,
        "camera_basis_is_identity": (bool(max(
            abs(cam.matrix_basis[i][j] - Matrix.Identity(4)[i][j])
            for i in range(4) for j in range(4)) < 1e-6) if cam else None),
        "recon_to_world_T_translation": ([round(v, 6) for v in T.to_translation()] if T else None),
        "T_scale": (round(abs(T.to_3x3().determinant()) ** (1.0 / 3.0), 6) if T else None),
        "camera_equals_T_times_solve_worst_diff": (round(worst, 10) if worst is not None else None),
    }

    world = None
    if fit is not None and cam is not None:
        nw = (T.to_3x3() @ fit["normal"]).normalized()
        cw = (T @ fit["centroid"].to_4d()).to_3d()
        pos = []
        for f, _ in cams:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            pos.append(cam.matrix_world.to_translation().copy())
        cm = sum(pos, Vector((0, 0, 0))) / len(pos)
        if nw.dot(cm - cw) < 0:       # PCA 法向符号无意义，按"朝相机侧"归一
            nw = -nw
        ang = math.degrees(math.acos(max(-1.0, min(1.0, nw.z))))
        # 🔴 若工程里记录了**实际采用的承载面**（`__ground__`），优先用它 ——
        #    点云拟合面在"点云混着沙地/箱壁"的素材上根本不是承载面（沙漠段实测）。
        _root = bpy.data.objects.get("__TRACK_ROOT__")
        _g = None
        if _root is not None:
            try:
                _g = dict(_root["__ground__"]) if "__ground__" in _root else None
            except Exception:  # noqa: BLE001
                _g = None
        if _g:
            # ⚠️ 记录的是**世界坐标**（承载面就是世界的 z=0 平面）⇒ **不要再乘 root 矩阵**
            #    （乘了会转第二次：实测把 0° 变成 46.64°）。世界 z=0 是世界的属性，
            #    不随 root 内容移动；缩放又恰好绕世界原点 ⇒ 记录值始终有效。
            nw = Vector(_g["normal_world"]).normalized()
            cw = Vector(_g["point_world"])
            if nw.z < 0:
                nw = -nw
            ang = math.degrees(math.acos(max(-1.0, min(1.0, nw.z))))
            _src = _g.get("source")
        # 必须在选定实际承载面后计算高度；否则这里仍减去点云拟合面，
        # 会与下方按 __ground__ 计算的公制读数矛盾，也可能误判相机在地下。
        zs = [p.z - cw.z for p in pos]
        world = {
            "ground_source": (_src if _g else "point_cloud_fit"),
            "carrying_plane_normal_world": [round(v, 6) for v in nw],
            "carrying_plane_angle_to_Z_deg": round(ang, 6),
            "is_z_up": bool(ang < Z_UP_MAX_DEG),
            "ground_plane_z": round(cw.z, 8),
            "ground_at_z0": bool(abs(cw.z) < 1e-4),
            "camera_travel_world_XYZ": [round(v, 6) for v in (pos[-1] - pos[0])],
            "camera_travel_note": "X=左右, Y=前后, Z=上下；SfM 尺度任意，不是米",
            "camera_start_world": [round(v, 6) for v in pos[0]],
            "camera_height_above_plane_min_max": [round(min(zs), 6), round(max(zs), 6)],
            "camera_above_plane": bool(min(zs) > 0),
            "note": ("判据是**承载面法向**，不是相机 up —— 俯拍镜头里相机 up 与铅垂线可以差 50°，"
                     "用它会误报"),
        }
    out["4_world_orientation"] = world

    ap = bpy.path.abspath(clip.filepath)
    in_proj = clip_is_in_project(ap, a["project_root"])
    out["5_clip"] = {"path": ap, "exists": os.path.exists(ap), "in_project": bool(in_proj)}

    # ---- 6. 世界尺度是否已标定成公制（反求的世界默认是**无量纲**的）----
    root = bpy.data.objects.get("__TRACK_ROOT__")
    sc = None
    if root is not None:
        raw = root.get("__world_scale__")
        if raw:
            try:
                sc = json.loads(raw) if isinstance(raw, str) else dict(raw)
            except Exception:  # noqa: BLE001
                sc = {"calibrated": True, "raw": str(raw)}
    metric = None
    if sc and out.get("4_world_orientation"):
        f_mm = float(clip.tracking.camera.focal_length)
        sw = float(clip.tracking.camera.sensor_width)
        half = math.atan((sw / 2.0) / f_mm)
        mrows = {}
        for f, _ in cams:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            C = cam.matrix_world.to_translation()
            h = C.z - out["4_world_orientation"].get("ground_plane_z", 0.0)
            dirw = (cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
            den = dirw.z
            dist = (-C.z / den) if abs(den) > 1e-9 else None
            row = {"camera_height_above_ground_m": round(h, 6)}
            if dist:
                fwm = 2.0 * dist * math.tan(half)
                row["frame_width_at_ground_m"] = round(fwm, 6)
                pl = (sc or {}).get("product_length_m")
                if pl:
                    row["product_length_share_of_frame_width"] = round(pl / fwm, 4)
            mrows[str(f)] = row
        metric = {"first_frame": mrows[str(cams[0][0])], "last_frame": mrows[str(cams[-1][0])]}
    out["6_world_scale"] = {
        "calibration_provenance": sc,
        "calibrated": bool(sc and sc.get("calibrated")),
        "metric_readout": metric,
        "note": ("反求的世界**默认无量纲**：不标定就等于假设 1 单位 = 1 米，"
                 "产品按真实尺寸放进去比例一定错。标定见 `scale_world.py`"
                 "（一个已知真实长度 ↔ 一个量出来的单位长度）。"),
    }

    checks = {
        "has_camera_solver_constraint": len(con) == 1,
        "camera_follows_solve": bool(worst is not None and worst < CAM_EQ_TOL),
        "world_is_z_up": bool(world and world["is_z_up"]),
        "ground_at_z0": bool(world and world["ground_at_z0"]),
        "camera_above_plane": bool(world and world["camera_above_plane"]),
        "world_scale_calibrated": bool(sc and sc.get("calibrated")),
        "clip_exists": out["5_clip"]["exists"],
        "clip_in_project": out["5_clip"]["in_project"],
    }
    out["checks"] = checks
    out["verdict"] = "PASS" if all(checks.values()) else "FAIL"
    print("[CHECK] " + json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    if a["out"]:
        with open(a["out"], "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    if out["verdict"] != "PASS":
        print("[CHECK] 未过的项：" + ", ".join(k for k, v in checks.items() if not v), flush=True)
        sys.exit(1)


main()
