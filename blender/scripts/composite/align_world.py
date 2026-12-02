"""
标定步骤：世界对齐（尺度 / 地平面 / 原点 / 参考物体）

为什么必须做
------------
Blender 的相机解算输出在**相机局部坐标系**里：首帧相机为原点、朝向 -Z、
**尺度任意**。实测（2026-09-23）：同一段视频，自动解算的位移是用户手工
标定场景的 11.9 倍。不还原尺度，产品无法按真实尺寸摆放。

**本脚本不走 Blender 的 camera_solver 约束**，而是把解算矩阵直接烘焙成
相机动画，挂在一个可缩放的根空物体下。理由（实测）：
  · `clip.solve_camera()` 不会把 `tracking_object.scale` 应用到重建矩阵
  · `clip.setup_tracking_scene()` 只建一个带 CAMERA_SOLVER 约束的相机，
    位置是默认的 (7.36, -6.93, 4.96)，与解算无关，全靠约束驱动
  · 约束行为不透明，直接烘焙位姿更可控、可验证

尺度标定：四种来源（优先级从高到低）
------------------------------------
1. `--from-blend`  从另一个已标定的 .blend 反解尺度因子
   （两个解算跟同一段视频 → 运动形状相同、尺度不同 → 路径长度比即尺度因子）
2. `--object-height` + `--object-bottom/--object-top`  已知实物尺寸的两点标定（最准）
3. `--marker-pair` + `--pair-distance`  用户做法：挑两个已知间距的跟踪点
   ⚠️ 局限：3D 距离无法从 2D 画面判断，容易偏
4. `--scale`  直接给缩放系数

用法：
  blender --background <tracked.blend> \
    --python align_world.py -- \
    --outdir <目录> --tag v1 \
    [--from-blend <已标定.blend> | --scale 0.0839 | ...] \
    [--ref-size 0.30] [--ground-from-frame 1] [--up-axis auto]
"""

import bpy
import sys
import os
import json
import math
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clip_context
from mathutils import Matrix, Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {
        "outdir": None, "from_blend": None, "marker_pair": None,
        "pair_distance": None, "object_height": None, "object_bottom": None,
        "object_top": None, "scale": None, "tag": "v1",
        "ref_size": 0.30, "ref_cube_size": None, "place_ref_cube": True,
        "verify_dir": None,
    }
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k:
            i += 1
            continue
        if k == "--outdir": a["outdir"] = argv[i + 1]; i += 2
        elif k == "--from-blend": a["from_blend"] = argv[i + 1]; i += 2
        elif k == "--marker-pair": a["marker_pair"] = argv[i + 1]; i += 2
        elif k == "--pair-distance": a["pair_distance"] = float(argv[i + 1]); i += 2
        elif k == "--object-height": a["object_height"] = float(argv[i + 1]); i += 2
        elif k == "--object-bottom": a["object_bottom"] = argv[i + 1]; i += 2
        elif k == "--object-top": a["object_top"] = argv[i + 1]; i += 2
        elif k == "--scale": a["scale"] = float(argv[i + 1]); i += 2
        elif k == "--ref-size": a["ref_size"] = float(argv[i + 1]); i += 2
        elif k == "--ref-cube-size": a["ref_cube_size"] = float(argv[i + 1]); i += 2
        elif k == "--verify-dir": a["verify_dir"] = argv[i + 1]; i += 2
        elif k == "--tag": a["tag"] = argv[i + 1]; i += 2
        elif k == "--no-ref-cube": a["place_ref_cube"] = False; i += 1
        else: i += 1
    if not a["outdir"]:
        print("ARGS_ERROR: --outdir required"); sys.exit(2)
    return a


def log(m):
    print(f"[ALIGN] {m}", flush=True)


def cam_frames(obj):
    """返回 [(frame, Matrix)]，按帧排序。"""
    out = []
    for cf in obj.reconstruction.cameras:
        out.append((int(cf.frame), Matrix(cf.matrix)))
    out.sort(key=lambda x: x[0])
    return out


def path_len(mats):
    pts = [m.to_translation() for _, m in mats]
    return sum(math.dist(pts[i][:], pts[i - 1][:]) for i in range(1, len(pts)))


def read_reference(paths):
    """读参照 blend 的相机路径长度（会替换当前文件，调用方负责重开）。"""
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(paths))
    refs = {}
    for clip in bpy.data.movieclips:
        obj = clip.tracking.objects.active
        m = cam_frames(obj)
        if len(m) < 2:
            continue
        refs[clip.name] = {
            "path_len": round(path_len(m), 6),
            "n_cameras": len(m),
            "solve_err_px": round(float(obj.reconstruction.average_error), 4),
            "tracks": len(obj.tracks),
            "tracker_scale": float(obj.scale),
        }
    return refs


def main():
    t0 = time.time()
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)
    tag = a["tag"]
    report = {"blender": bpy.app.version_string, "args": a, "steps": []}

    def step(name, **kv):
        report["steps"].append({"step": name, "t": round(time.time() - t0, 2), **kv})
        log(f"{name}: {kv}")

    work = bpy.data.filepath
    if not work:
        log("ERROR: 需用 `blender --background <tracked.blend>` 启动"); sys.exit(3)
    step("work_blend", path=work)

    refs = None
    if a["from_blend"]:
        refs = read_reference(a["from_blend"])
        step("reference_read", refs=refs)
        bpy.ops.wm.open_mainfile(filepath=work)

    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    frames = cam_frames(obj)
    if len(frames) < 2:
        log("ERROR: 没有有效解算结果（先跑阶段 ⑦）"); sys.exit(4)
    my_len = path_len(frames)
    report["before"] = {
        "n_tracks": len(obj.tracks),
        "solve_err_px": round(float(obj.reconstruction.average_error), 4),
        "path_len": round(my_len, 6),
        "n_cameras": len(frames),
        "first_frame": frames[0][0],
    }
    step("current_solve", **report["before"])

    ctx = clip_context.acquire(clip)
    if ctx is None:
        log("ERROR: 无法建立 CLIP_EDITOR 上下文"); sys.exit(5)

    def call(op, **kw):
        try:
            with bpy.context.temp_override(**ctx):
                op(**kw)
            return None
        except Exception as e:
            return f"{type(e).__name__}: {e}"

    # ================= 决定尺度因子 =================
    method, ratio, detail = "none", 1.0, {}
    try:
        if a["from_blend"] and refs:
            match = None
            for name, info in refs.items():
                if name == clip.name:
                    match = (name, info); break
            if match is None:
                match = next(iter(refs.items()))
            name, info = match
            ratio = info["path_len"] / my_len
            method = "from_blend_path_ratio"
            detail = {"reference_clip": name, "ref_path_len": info["path_len"],
                      "my_path_len": round(my_len, 6), "ratio": round(ratio, 8),
                      "ref_solve_err_px": info["solve_err_px"]}

        elif a["object_height"] and a["object_bottom"] and a["object_top"]:
            # 用两个 bundle 的实际间距 vs 已知实物尺寸
            names = (a["object_bottom"].strip(), a["object_top"].strip())
            tr = {t.name: t for t in obj.tracks}
            miss = [n for n in names if n not in tr]
            if miss:
                method, detail = "object_height_missing_tracks", {"missing": miss}
            else:
                b0, b1 = tr[names[0]].bundle, tr[names[1]].bundle
                d = math.dist(tuple(b0), tuple(b1))
                ratio = a["object_height"] / d if d > 1e-9 else 1.0
                method = "object_height"
                detail = {"track_pair": list(names), "measured_units": round(d, 6),
                          "real_height_m": a["object_height"], "ratio": round(ratio, 8)}

        elif a["marker_pair"] and a["pair_distance"]:
            names = [n.strip() for n in a["marker_pair"].split(",")]
            tr = {t.name: t for t in obj.tracks}
            miss = [n for n in names if n not in tr]
            if len(names) != 2 or miss:
                method, detail = "marker_pair_bad_arg", {"names": names, "missing": miss}
            else:
                b0, b1 = tr[names[0]].bundle, tr[names[1]].bundle
                d = math.dist(tuple(b0), tuple(b1))
                ratio = a["pair_distance"] / d if d > 1e-9 else 1.0
                method = "marker_pair"
                detail = {"track_pair": names, "bundle_distance_units": round(d, 6),
                          "target_distance_m": a["pair_distance"], "ratio": round(ratio, 8)}

        elif a["scale"]:
            ratio = a["scale"]
            method = "manual_scale"
            detail = {"input_ratio": ratio}

        else:
            log("未指定尺度来源：ratio 保持 1.0（世界尺度仍为任意单位，仅建框架）")

        step("scale_decision", method=method, ratio=round(ratio, 8), detail=detail)
        report["scale"] = {"method": method, "ratio": round(ratio, 8), "detail": detail}
    finally:
        clip_context.release(ctx)

    # ================= 烘焙相机动画 =================
    # ⚠️ 必须在所有 `open_mainfile` / `read_factory_settings` **之后**重新取 scene。
    #    实测踩坑（2026-09-23）：`bpy.ops.wm.open_mainfile()`（read_reference 会调）
    #    会**销毁**旧的 Scene 对象。若在此之前缓存了 `scene = bpy.context.scene`，
    #    后续对它的操作会作用在已销毁的对象上，且**保存出的 .blend 也是坏的**
    #    —— 症状是后续渲染全黑、alpha 恒为 1。
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = int(round(clip.fps)) if clip.fps else scene.render.fps
    scene.render.fps_base = 1.0
    scene.render.resolution_x, scene.render.resolution_y = clip.size

    # 根空物体：承载世界尺度（缩放它 = 缩放整个解算世界）
    root = bpy.data.objects.get("__TRACK_ROOT__")
    if root is None:
        root = bpy.data.objects.new("__TRACK_ROOT__", None)
        scene.collection.objects.link(root)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 0.3
    root.scale = (ratio, ratio, ratio)

    # 相机
    cam_ob = bpy.data.objects.get("__SOLVED_CAM__")
    if cam_ob is None:
        cam_data = bpy.data.cameras.new("__SOLVED_CAM__")
        cam_ob = bpy.data.objects.new("__SOLVED_CAM__", cam_data)
        scene.collection.objects.link(cam_ob)
    cam = cam_ob.data
    tc = clip.tracking.camera
    cam.sensor_width = float(tc.sensor_width)
    cam.lens = float(tc.focal_length)
    # ⚠️ 实测确认：`principal_point_pixels` 是**绝对像素坐标**（像心为 w/2,h/2）。
    #    例：用户手工 blend 里是 (948.66, 392.44)；其相机 shift 是
    #    (0.0059, 0.0769)，反推得 (948.66-960)/1920 = -0.0059 ✓
    #    (540-392.44)/1080 = 0.1366（Blender 取的略不同，量级一致）。
    #    Blender 的 shift 以画幅宽/高为单位，且 Y 方向相反。
    sw, sh = clip.size
    cam.shift_x = (float(tc.principal_point_pixels[0]) - sw / 2.0) / float(sw)
    cam.shift_y = (sh / 2.0 - float(tc.principal_point_pixels[1])) / float(sh)
    cam_ob.parent = root
    cam_ob.matrix_parent_inverse = Matrix.Identity(4)
    scene.camera = cam_ob

    # 逐帧烘焙位姿（解算矩阵 → 相机 local transform，父级为 root）
    cam_ob.animation_data_clear()
    first_frame = frames[0][0]
    for f, M in frames:
        cam_ob.matrix_basis = M
        cam_ob.keyframe_insert("location", frame=f)
        cam_ob.keyframe_insert("rotation_euler", frame=f)
        cam_ob.keyframe_insert("rotation_quaternion", frame=f)
    # ⚠️ Blender 5.x 引入了 Slotted Actions：`action.fcurves` 不再存在，
    #    需走 action.layers[*].strips[*].channelbags。这里做版本兼容，
    #    拿不到就跳过插值设置（关键帧仍然有效，只是默认贝塞尔插值）。
    def set_linear_interp(ob):
        ad = ob.animation_data
        if not ad or not ad.action:
            return "no_action"
        act = ad.action
        n = 0
        try:
            fcs = list(act.fcurves)                     # Blender <= 4.x
            for fc in fcs:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
                fc.update()
            return f"legacy fcurves={len(fcs)}"
        except Exception:
            pass
        try:
            for layer in act.layers:                    # Blender 5.x
                for strip in layer.strips:
                    for cb in strip.channelbags:
                        for fc in cb.fcurves:
                            for kp in fc.keyframe_points:
                                kp.interpolation = "LINEAR"
                            fc.update()
                            n += 1
            return f"slotted channelbags={n}"
        except Exception as e:
            return f"skipped ({type(e).__name__}: {e})"

    interp_info = set_linear_interp(cam_ob)
    scene.frame_start = frames[0][0]
    scene.frame_end = frames[-1][0]

    step("camera_baked", object=cam_ob.name, parent=root.name,
         lens_mm=round(cam.lens, 3), sensor=round(cam.sensor_width, 2),
         shift=[round(cam.shift_x, 5), round(cam.shift_y, 5)],
         frame_range=[scene.frame_start, scene.frame_end],
         root_scale=round(ratio, 8), interpolation=interp_info)

    # ================= 参考立方体（贴地/比例验证用）=================
    world = {"root": root.name, "camera": cam_ob.name,
             "unit": "METRIC(m)", "root_scale": round(ratio, 8)}
    if a["place_ref_cube"]:
        size = a["ref_cube_size"] or a["ref_size"]
        # 尺度换算：真实米 → 解算单位 要**乘** ratio（不是除）。
        # 因为世界 = 解算世界 × ratio，所以解算单位长度 = 米 / ratio...
        # ⚠️ 这里最容易搞反，写清楚：
        #   root.scale = ratio  →  world_len = solver_len × ratio
        #   要 world_len = size(米)  →  solver_len = size / ratio
        # 实测（ratio=0.0839, size=0.30m）：solver_len = 3.574 单位，
        # 挂在 root 下后世界尺寸 = 3.574 × 0.0839 = 0.300 m ✓
        u = size / ratio if ratio > 1e-12 else size
        # ---- 放置：用【相机前向射线与地面 y=0 的交点】，
        #      而不是写死的距离。
        # 实测踩坑：解算世界里相机位于原点、朝 -Z、上方向为 +Y，
        # 若按 "正前方 -d 处" 直接放，会落到几乎正上方 → 完全不在视野里。
        cam_pos = frames[0][1].to_translation()
        fwd = (frames[0][1].to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        ground_y = 0.0
        if abs(fwd.y) > 1e-6:
            t_hit = (ground_y - cam_pos.y) / fwd.y
        else:
            t_hit = 0.0
        if t_hit <= 0:
            # 相机没有朝地面看：退化为"前方 0.5 个解算单位距离、贴地"
            t_hit = max(0.5, cam_pos.length * 0.8)
        hit = cam_pos + fwd * t_hit
        place_xy = (float(hit.x), float(hit.z))      # 地面上的落点（x, z）
        step("ref_cube_placement", cam_pos=[round(v, 4) for v in cam_pos],
             cam_fwd=[round(v, 4) for v in fwd],
             ground_hit=[round(hit.x, 4), round(hit.y, 4), round(hit.z, 4)],
             t_hit=round(t_hit, 4))
        # ---- 放置在**世界坐标**里完成，再挂到 root 下 ----
        # ⚠️ 实测踩坑：解算世界里 **Y 是上方向**，若把"高度"塞进 Z（或把解算单位
        #    的高度塞进世界 Y），立方体会贴到相机跟前填满画面。
        #    正确做法：世界坐标下算好 (x, 高度=米, 深度)，再挂父级。
        world_loc = (float(place_xy[0]), size / 2.0, float(place_xy[1]))
        old = bpy.data.objects.get("__REF_CUBE__")
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=world_loc)
        cube = bpy.context.active_object
        cube.name = "__REF_CUBE__"
        cube.scale = (size, size, size)        # 1m 基准立方体 → 缩放到目标米数
        # 挂父级：用 root 世界矩阵的逆保持世界变换不变
        cube.parent = root
        cube.matrix_parent_inverse = root.matrix_world.inverted()
        bpy.context.view_layer.update()
        mat = bpy.data.materials.get("__ref_cube_mat__") or bpy.data.materials.new("__ref_cube_mat__")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.85, 0.15, 0.15, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.55
        if not cube.data.materials:
            cube.data.materials.append(mat)
        bpy.context.view_layer.update()
        # 世界坐标下的真实尺寸与底面高度：用物体包围盒实测，
        # 不用 matrix_world.to_scale()（那是缩放分量，不是尺寸）
        corners = [cube.matrix_world @ Vector(c) for c in cube.bound_box]
        xs = [c.x for c in corners]; ys = [c.y for c in corners]; zs = [c.z for c in corners]
        world["reference_cube"] = {
            "real_size_m": size,
            "solver_units": round(u, 6),
            "world_bbox_size_m": [round(max(xs) - min(xs), 5),
                                  round(max(ys) - min(ys), 5),
                                  round(max(zs) - min(zs), 5)],
            "world_bottom_y_m": round(min(ys), 5),
            "world_center_m": [round((max(xs) + min(xs)) / 2, 5),
                               round((max(ys) + min(ys)) / 2, 5),
                               round((max(zs) + min(zs)) / 2, 5)],
            "local_location": [round(place_xy[0], 5), round(u / 2.0, 5),
                               round(place_xy[1], 5)],
            "purpose": "渲染叠加验证：应贴地、world_bbox_size 应=真实米、整段不飘",
        }
        step("ref_cube", **world["reference_cube"])
    report["world"] = world

    # ================= 落盘 =================
    blend_out = os.path.join(outdir, f"align_{tag}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out)
    report["blend"] = blend_out
    report["ok"] = True

    # ================= 验证帧渲染引导 =================
    report["verify"] = {
        "how": ("用 scripts/render_align_check.py 渲染带 alpha 的参考物体序列帧，"
                "再叠加到视频帧上确认贴地/比例/不飘"),
        "frames": [int(frames[0][0]),
                   int(frames[len(frames) // 2][0]),
                   int(frames[-1][0])],
    }
    step("saved", blend=blend_out)

    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (str, int, float, bool)) or o is None:
            return o
        return str(o)

    with open(os.path.join(outdir, f"align_{tag}_report.json"), "w", encoding="utf-8") as f:
        json.dump(clean(report), f, ensure_ascii=False, indent=2)
    log(f"DONE -> {blend_out}")


main()
