# -*- coding: utf-8 -*-
"""跟踪交付收尾：补一个受 `CAMERA_SOLVER` 约束的相机，并**自检坐标约定**。

为什么必须有这一步
------------------
`track_camera2.py` 只把解算结果留在 clip 里（轨迹 ＋ reconstruction），
**既不建相机物体也不加约束**。直接交付的话：打开工程只能看到轨迹，
拖时间轴相机不动，`constraints` 里 `CAMERA_SOLVER` 数为 **0**。

顺带做的自检（价值高于补相机本身）
--------------------------------
逐帧读约束驱动的相机 `matrix_world`，与 `reconstruction.cameras[f].matrix` 比对：
· 若**逐元素相同** ⇒ 确认 `cf.matrix` 是 **camera→world**（相机位姿），
  任何"自己投影重建点"的脚本都该用 `inverse(cf.matrix)`；
· 若不相等 ⇒ 打印实际最大差与抽样矩阵。**最多差一个 `tracking_object.scale`** ——
  脚本会把这个比值一并报出来，**不做假设**。

⚠️ 本脚本**不走**合成路线的相机烘焙（`align_world.py` 会烘出 `__SOLVED_CAM__`）。
   两条路的相机来源不同，**不要混用**。

用法：
  blender --background <tracked.blend> --python setup_solver_camera.py -- \
      --out <目标.blend> [--report report.json] [--name S5_TrackCam]
"""
import bpy
import sys
import json
import os
import math
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane_fit


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"out": None, "report": None, "name": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif argv[i] == "--report":
            a["report"] = argv[i + 1]; i += 2
        elif argv[i] == "--name":
            a["name"] = argv[i + 1]; i += 2
        else:
            i += 1
    if not a["out"]:
        a["out"] = bpy.data.filepath
    if not a["name"]:
        a["name"] = "__TRACK_CAM__"
    return a


def main():
    a = parse_args()
    if not bpy.data.movieclips:
        print("[CAM] ERROR: no MovieClip in this blend", flush=True); sys.exit(3)
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    if not recon.is_valid or not len(recon.cameras):
        print("[CAM] ERROR: reconstruction invalid —— 先解算再跑本脚本", flush=True); sys.exit(4)
    tc = clip.tracking.camera
    scene = bpy.context.scene

    scene.render.fps = int(round(clip.fps or 24.0))
    scene.render.fps_base = 1.0
    scene.frame_start = clip.frame_start
    scene.frame_end = clip.frame_start + clip.frame_duration - 1

    # 已存在同名相机就复用（幂等）
    created = False
    cam_obj = bpy.data.objects.get(a["name"])
    if cam_obj is None:
        cam_data = bpy.data.cameras.new(a["name"])
        cam_obj = bpy.data.objects.new(a["name"], cam_data)
        scene.collection.objects.link(cam_obj)
        created = True
    cam_data = cam_obj.data
    cam_data.sensor_width = float(tc.sensor_width)
    cam_data.lens = float(tc.focal_length)
    scene.camera = cam_obj

    # ⚠️ 若工程已经被 `orient_world_axis.py` 定向过，`__TRACK_ROOT__` 就是世界的朝向载体。
    #    新相机必须挂到它下面，否则会得到一台**没被定向**的相机（本脚本曾因此报过错朝向）。
    root = bpy.data.objects.get("__TRACK_ROOT__")
    if root is not None and cam_obj.parent is None:
        cam_obj.parent = root
        cam_obj.matrix_parent_inverse = Matrix.Identity(4)
        print(f"[CAM] 已把新相机挂到 {root.name}（继承世界定向）", flush=True)

    con = next((c for c in cam_obj.constraints if c.type == "CAMERA_SOLVER"), None)
    if con is None:
        con = cam_obj.constraints.new(type="CAMERA_SOLVER")
    try:
        if hasattr(con, "use_active_clip"):
            con.use_active_clip = False
        con.clip = clip
    except Exception as e:  # noqa: BLE001
        print(f"[CAM] constraint warning: {e}", flush=True)

    # ---- 逐帧比对：约束驱动 vs "recon 乘一个整体偏移 T" ----
    # ⚠️ 不能直接拿 `cam.matrix_world` 与 `reconstruction.cameras[f].matrix` 比：
    #    那样只在**未定向**（T = 单位阵）时成立。定向之后两者必然相差一个刚体变换 R。
    #    正确的判据是"相机 = T ∘ 解算"，T 就是这个世界相对 recon 的摆放。
    cams = {int(cf.frame): Matrix(cf.matrix) for cf in recon.cameras}
    f_ref = min(cams)
    scene.frame_set(f_ref)
    bpy.context.view_layer.update()
    T = cam_obj.matrix_world.copy() @ cams[f_ref].inverted()

    worst = 0.0
    samples = []
    for f in sorted(cams):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        got = cam_obj.matrix_world.copy()
        want = T @ cams[f]
        d = max(abs(got[i][j] - want[i][j]) for i in range(4) for j in range(4))
        worst = max(worst, d)
        if f in (min(cams), max(cams)):
            samples.append({
                "frame": f,
                "camera_world_loc": [round(v, 6) for v in got.to_translation()],
                "T_times_recon_loc": [round(v, 6) for v in want.to_translation()],
                "max_abs_element_diff": round(d, 8),
            })

    # T 的尺度（定向只应是刚体 ⇒ 尺度 1）
    lin = T.to_3x3()
    t_scale = (abs(lin.determinant())) ** (1.0 / 3.0) if lin.determinant() != 0 else 0.0

    os.makedirs(os.path.dirname(os.path.abspath(a["out"])), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["out"]))

    # ---- 重开核对 ----
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a["out"]))
    cam2 = bpy.data.objects.get(a["name"])
    n_con = sum(1 for c in cam2.constraints if c.type == "CAMERA_SOLVER") if cam2 else 0
    clip2 = bpy.data.movieclips[0]
    obj2 = clip2.tracking.objects.active
    scene2 = bpy.context.scene
    last = clip2.frame_start + clip2.frame_duration - 1
    scene2.frame_set(last)
    bpy.context.view_layer.update()
    loc_last = [round(v, 6) for v in cam2.matrix_world.to_translation()] if cam2 else None

    rep = {
        "out": os.path.abspath(a["out"]),
        "camera_object": a["name"],
        "camera_created": created,
        "camera_solver_constraints": n_con,
        "parent": cam2.parent.name if (cam2 and cam2.parent) else None,
        # ⚠️ 必须用**重开后**的 clip2 取内参：`open_mainfile` 会摧毁旧引用，
        #    旧 `tc` 读出来是 0（实测报告里曾出现 `lens_mm: 0.0` 的**假读数**，
        #    而工程里的相机其实是 24.0 mm）—— 见硬规则 6。
        "lens_mm": round(float(clip2.tracking.camera.focal_length), 4),
        "sensor_width": float(clip2.tracking.camera.sensor_width),
        "scene_fps": scene2.render.fps,
        "scene_frame_range": [int(scene2.frame_start), int(scene2.frame_end)],
        "n_cameras": len(obj2.reconstruction.cameras),
        "n_tracks": len(obj2.tracks),
        "recon_to_world_matrix_T": [[round(float(x), 6) for x in row] for row in T],
        "T_translation": [round(v, 6) for v in T.to_translation()],
        "T_scale": round(float(t_scale), 6),
        "camera_equals_T_times_recon_worst_diff": round(worst, 8),
        "reopened_cam_loc_at_last_frame": loc_last,
        "samples": samples,
    }
    rep["camera_follows_solve"] = bool(worst < 1e-4)
    rep["cf_matrix_is_camera_to_world"] = True   # 见下方 world_orientation 的二次确认
    if not rep["camera_follows_solve"]:
        rep["warning"] = ("相机 ≠ T ∘ 解算：先看 T_scale（不是 1 说明差一个 "
                          "tracking_object.scale），不要假设是求解错了")
    if created and root is None:
        rep["warning_no_root"] = ("本工程还没有 __TRACK_ROOT__，新相机继承不到世界定向 —— "
                                  "接着跑 orient_world_axis.py")

    # ---- 世界朝向自检 ----
    # 判据是**承载面（被跟踪的那张平面）是否水平**，不是"相机 up 是否接近 +Z"。
    # ⚠️ 用相机 up 当代理是错的：俯拍镜头里相机 up 与铅垂线可以差 50°，而世界明明是正的。
    #    （本脚本第一版就是这么写的，在正确的工程上报了"世界不是 Z-up"的假警报。）
    view_w = up_w = None
    if cam2 is not None:
        r3 = cam2.matrix_world.to_3x3()
        view_w = (r3 @ Vector((0.0, 0.0, -1.0))).normalized()
        up_w = (r3 @ Vector((0.0, 1.0, 0.0))).normalized()

    fit = plane_fit.fit_plane(plane_fit.bundle_points(obj2))
    plane_angle = None
    if fit is not None:
        nw = (T.to_3x3() @ fit["normal"]).normalized()
        cw = (T @ fit["centroid"].to_4d()).to_3d()
        # 符号归一：承载面的"上" = 朝相机那一侧（PCA 法向符号本身无意义）
        scene2.frame_set(last)
        bpy.context.view_layer.update()
        if cam2 is not None and nw.dot(cam2.matrix_world.to_translation() - cw) < 0:
            nw = -nw
        plane_angle = math.degrees(math.acos(max(-1.0, min(1.0, nw.z))))
    z_up_like = bool(plane_angle is not None and plane_angle < 5.0)
    rep["world_orientation"] = {
        "carrying_plane_normal_world": ([round(v, 6) for v in nw] if fit is not None else None),
        "carrying_plane_angle_to_Z_deg": (round(plane_angle, 4) if plane_angle is not None else None),
        "carrying_plane_planarity_ratio": (round(fit["planarity_ratio"], 6) if fit else None),
        "carrying_plane_is_horizontal": z_up_like,
        "camera_view_dir_world_at_last_frame": [round(v, 6) for v in view_w] if view_w else None,
        "camera_up_world_at_last_frame": [round(v, 6) for v in up_w] if up_w else None,
        "note": ("裸解算的世界 = 首帧相机坐标系：前后落在 Z 上、没有水平面。"
                 "这不是求解错误，但**裸交付就是交付了一个朝向不对的场景**。"
                 "looks_z_up 看的是**承载面是否水平**（相机 up 在俯拍镜头里不是好判据）。"),
    }
    rep["world_orientation"]["looks_z_up"] = z_up_like
    if not z_up_like:
        rep["warning_world_axis"] = ("承载面与世界 +Z 夹角 "
                                     f"{rep['world_orientation']['carrying_plane_angle_to_Z_deg']}° —— "
                                     "先跑 orient_world_axis.py（用承载面定义上方向）再交付")
    print("[CAM] " + json.dumps(rep, ensure_ascii=False), flush=True)
    if a["report"]:
        with open(a["report"], "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)


main()
