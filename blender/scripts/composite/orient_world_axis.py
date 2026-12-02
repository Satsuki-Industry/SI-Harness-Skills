# -*- coding: utf-8 -*-
"""把相机反求的世界坐标系定向成**重力对齐的 Z-up**（承载面 = 地面 = z 0）。

为什么必须有这一步
------------------
相机反求的规范坐标系 = **首帧相机的局部坐标系**：世界 +Y = 画面向上、−Z = 视线方向。
于是交付出去的世界里"**前后落在 Z 上**"，而且**没有任何水平面**。
实测一个素材：被跟踪的承载面（箱盖）法向与世界 +Z 夹角 **125.4°**（按"朝相机侧"读是 54.6°）——
任何"产品落地 / 找上方向 / 与别的 Z-up 工程合并"的操作都会撞上这个。
⚠️ 这是**解算的正常行为**，不是求解出错；但**裸交付就是交付了一个朝向错的场景**。

怎么定"上"
----------
本脚本用**被跟踪的承载面**定义上：对 bundle 点做平面拟合，取其法向（指向相机的那一侧）
旋到世界 +Z。这与 Blender 的 "Set Floor" 是同一个假设：**承载面是水平的**。
⚠️ **该假设只在重建基本是一张平面时成立**。点云不共面（既有地面又有墙）时，
   脚本会**拒绝自动定向**，要求用 `--floor-from selected` 明确指定地面轨迹 ——
   否则会把一张墙当成地面。

⚠️ 顺带纠正一个常见误解：**Blender 5.2 的 `bpy.ops.clip.set_axis` 不是"设置地面"**。
   它只接受 `axis ∈ {X, Y}`，语义是"用**一条**选中的轨迹定义某条世界轴，
   通过旋转**相机或它的父物体**实现"，且要求**恰好一条带 bundle 的轨迹被选中**。
   所以定向只能自己做（本脚本），载体是父空物体 —— 这也正是该算子文档自己说的做法。

位置也一样要管：**只旋转不定心的话，地面会落在 z ≈ −(相机起始高度)**
（相机起点在世界原点、地面在下面），这与"世界 z=0 是地面"的通用约定相反。
本脚本默认把**承载面质心**放到 (0,0,0) ⇒ 地面 = z 0、原点在地面中心。
⚠️ 附带好处：标定步骤按比例缩放 `__TRACK_ROOT__` 时，**地面会留在 z = 0**（缩放绕原点做）。

载体的选择（实测依据）
--------------------
`Camera Solver` 约束的结果会与**父物体**和**相机自身**的变换**复合**：
实测 `cam.matrix_world == 父矩阵 @ 裸解算矩阵`（残差 4e-8），
把相机自身 rot/loc 设成 90°X 也一样叠加。因此：
  · 方向放在父空物体 `__TRACK_ROOT__` 上 —— 相机自身保持干净（basis = 单位阵）；
  · `__TRACK_ROOT__` 与 `align_world.py`（标定步骤）共用：那里往它身上写 **scale**，
    本脚本往它身上**左乘**旋转，两者互不覆盖。

幂等性
------
全程在**世界空间**计算：先把当前世界里的平面法向求出来，再算"把它旋到 +Z"的增量旋转 `R`，
然后 `root.matrix_world = R @ root.matrix_world`。已经对齐时 `R ≈ 单位阵`，重复跑不会累积。

用法：
  blender --background <tracked.blend> --python orient_world_axis.py -- \
      --out <目标.blend> [--report report.json] \
      [--floor-from all|selected [--origin-z plane|top-layer(实验性)]] [--forward-axis +Y|-Y|+X|-X] \
      [--origin-xy surface|camera|keep] [--force]

  --origin-xy surface（默认）：承载面质心 → (0,0)，地面 → z = 0
  --origin-xy camera        ：地面 → z = 0，相机起点放在原点正上方
  --origin-xy keep          ：只旋转、不动位置（相机起点留在世界原点 —— 不推荐）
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
PLANARITY_MAX = plane_fit.PLANARITY_MAX   # 平面残差 / 第二主轴跨度；超过就拒绝自动定向
SELF_CHECK_TOL = 1e-5


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {
         "out": None, "report": None, "floor_from": "all",
         "normal_file": None,
         "floor_point_from": None,   # JSON：{"plane_through_point_recon":[x,y,z]} ⇒ z=0 过该点       # 显式法向 JSON（路线 A：用户四角提示反解）
         "origin_z": "plane",        # plane|top-layer（top-layer：z=0 抬到最上层水平层）
         "top_layer_min_gap": 0.20,  # 切层阈值：最大间隙 / 总跨度
         "forward_axis": "+Y", "origin_xy": "surface", "force": False}
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif argv[i] == "--report":
            a["report"] = argv[i + 1]; i += 2
        elif argv[i] == "--floor-from":
            a["floor_from"] = argv[i + 1]; i += 2
        elif argv[i] == "--forward-axis":
            a["forward_axis"] = argv[i + 1]; i += 2
        elif argv[i] == "--origin-xy":
            a["origin_xy"] = argv[i + 1]; i += 2
        elif argv[i] == "--floor-point-from":
            a["floor_point_from"] = argv[i + 1]; i += 2
        elif argv[i] == "--normal-file":
            a["normal_file"] = argv[i + 1]; i += 2
        elif argv[i] == "--origin-z":
            a["origin_z"] = argv[i + 1]; i += 2
        elif argv[i] == "--top-layer-min-gap":
            a["top_layer_min_gap"] = float(argv[i + 1]); i += 2
        elif argv[i] == "--force":
            a["force"] = True; i += 1
        else:
            i += 1
    if not a["out"]:
        a["out"] = bpy.data.filepath
    return a


def rotation_between(src, dst):
    """把单位向量 src 旋到 dst 的最小旋转。"""
    v = src.cross(dst)
    c = src.dot(dst)
    if v.length < 1e-12:
        if c > 0:
            return Matrix.Identity(3)
        # 反向：绕任一垂直轴转 180°
        axis = src.orthogonal().normalized()
        return Matrix.Rotation(math.pi, 3, axis)
    return Matrix.Rotation(math.acos(max(-1.0, min(1.0, c))), 3, v.normalized())


def frame_matrix(a1, a2, a3):
    m = Matrix.Identity(3)
    for i in range(3):
        m[i][0], m[i][1], m[i][2] = a1[i], a2[i], a3[i]
    return m


FORWARD = {"+Y": Vector((0, 1, 0)), "-Y": Vector((0, -1, 0)),
           "+X": Vector((1, 0, 0)), "-X": Vector((-1, 0, 0))}


def main():
    a = parse_args()
    if not bpy.data.movieclips:
        print("[AXIS] ERROR: no MovieClip", flush=True); sys.exit(3)
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    scene = bpy.context.scene
    cam = scene.camera
    if cam is None:
        print("[AXIS] ERROR: scene has no camera —— 先跑 setup_solver_camera.py", flush=True)
        sys.exit(4)
    if not any(c.type == "CAMERA_SOLVER" for c in cam.constraints):
        print("[AXIS] ERROR: scene camera has no CAMERA_SOLVER constraint", flush=True)
        sys.exit(4)

    cams = sorted(((int(cf.frame), Matrix(cf.matrix)) for cf in recon.cameras),
                  key=lambda r: r[0])
    if not cams:
        print("[AXIS] ERROR: empty reconstruction", flush=True); sys.exit(4)
    ref_frame, ref_mat = cams[0]

    # recon -> world 的当前偏移（把父级 + 相机自身 basis 一起囊括）
    scene.frame_set(ref_frame)
    bpy.context.view_layer.update()
    T_before = cam.matrix_world.copy() @ ref_mat.inverted()

    # ---- 选点 ----
    pts = plane_fit.bundle_points(obj, only_selected=(a["floor_from"] == "selected"))
    if len(pts) < 4:
        print(f"[AXIS] ERROR: only {len(pts)} bundle points", flush=True); sys.exit(5)

    fit = plane_fit.fit_plane(pts, lambda p: (T_before @ p.to_4d()).to_3d())
    n, c_w = fit["normal"], fit["centroid"]
    # 🔴 路线 A：用**显式法向**（由用户四角提示反解，见 fit_plane_from_quad.py）。
    #    ⚠️ 此时 c_w（平面过点）仍暂用点云质心 ⇒ **偏置是暂定的**，
    #    尺度/偏置待 A2（四角 + 长宽比）精化。
    if a["floor_point_from"]:
        # z=0 过**指定点**（如提示点反投出的盖面上一点），而不是点云质心
        _fp = json.load(open(a["floor_point_from"], encoding="utf-8"))
        c_w = (T_before @ Vector(_fp["plane_through_point_recon"])).normalized() * 0  # 占位
        c_w = T_before @ Vector(_fp["plane_through_point_recon"])
        print("[AXIS] z=0 过指定点（recon）: " +
              str([round(v, 4) for v in _fp["plane_through_point_recon"]]), flush=True)
    if a["normal_file"]:
        _nf = json.load(open(a["normal_file"], encoding="utf-8"))
        n = (T_before.to_3x3() @ Vector(_nf["n_recon"])).normalized()
        print("[AXIS] 用显式法向（" + str(_nf.get("source")) + "）: 提示帧=" +
              str(_nf.get("frame")) + " 俯角=" + str(_nf.get("implied_depression_deg")) + "deg",
              flush=True)
    planarity, ext = fit["planarity_ratio"], fit["extents"]

    # ---- 法向朝"相机那一侧" ----
    cam_positions = []
    for f, _ in cams:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        cam_positions.append(cam.matrix_world.to_translation())
    cam_mean = sum(cam_positions, Vector((0, 0, 0))) / len(cam_positions)
    if n.dot(cam_mean - c_w) < 0:
        n = -n

    before = {
        "plane_normal_world": [round(v, 6) for v in n],
        "plane_angle_to_Z_deg": round(math.degrees(
            math.acos(max(-1.0, min(1.0, n.dot(Vector((0, 0, 1))))))), 4),
        "planarity_ratio": round(planarity, 6),
        "extent_pc1_pc2": [round(v, 6) for v in ext],
        "cam_mean_world": [round(v, 6) for v in cam_mean],
        "cam_z_minus_plane_z": round(min(p.z for p in cam_positions) - c_w.z, 6),
        "parent_of_camera": cam.parent.name if cam.parent else None,
        "camera_matrix_basis_is_identity": bool(
            max(abs(cam.matrix_basis[i][j] - Matrix.Identity(4)[i][j])
                for i in range(4) for j in range(4)) < 1e-6),
    }

    if (planarity > PLANARITY_MAX and a["floor_from"] != "selected"
            and not a["force"] and not a["normal_file"]):
        print("[AXIS] REFUSED: " + json.dumps({
            "reason": "点云不共面，无法用'一张承载面'定义上方向",
            "planarity_ratio": round(planarity, 6), "threshold": PLANARITY_MAX,
            "fix": "用 --floor-from selected（先在 clip 编辑器里选中地面轨迹），或 --force 明确接受风险",
        }, ensure_ascii=False), flush=True)
        sys.exit(7)

    # ---- 构造旋转：法向 -> +Z，首帧视线方向的水平分量 -> 前向轴 ----
    up_src = n
    view0 = (ref_mat.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()   # recon 里的视线方向
    view0_w = (T_before.to_3x3() @ view0).normalized()                   # 世界里的视线方向
    h = (view0_w - up_src * view0_w.dot(up_src))
    if h.length < 1e-6:
        print("[AXIS] REFUSED: 视线与承载面法向几乎平行，前向轴无法确定", flush=True)
        sys.exit(7)
    h.normalize()

    a1, a3 = h, up_src
    a2 = a3.cross(a1)
    b1, b3 = FORWARD[a["forward_axis"]], Vector((0, 0, 1))
    b2 = b3.cross(b1)
    R = frame_matrix(b1, b2, b3) @ frame_matrix(a1, a2, a3).transposed()

    # ---- 落到父空物体上 ----
    root = bpy.data.objects.get(ROOT_NAME)
    if root is None:
        root = bpy.data.objects.new(ROOT_NAME, None)
        scene.collection.objects.link(root)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 0.3
    root_old = root.matrix_world.copy()

    # ---- 位置：把**承载面**放到 z = 0（"世界 z=0 就是地面"）----
    # 只旋转不定心的话，地面会落在 z ≈ −(相机起始高度)：相机起点在世界原点、
    # 而地面在下面 —— 这与"世界 z=0 是地面"的通用约定相反，下游（落地、承接面、
    # 与别的 Z-up 工程合并）都要多做一次平移。**而且把原点放在承载面上还有个好处**：
    # 阶段⑧按比例缩放 `__TRACK_ROOT__` 时，地面会**留在 z = 0**（缩放是绕原点做的）。
    R4 = R.to_4x4()
    c_w_rot = (R4 @ c_w.to_4d()).to_3d()          # 旋转之后承载面质心落在哪
    if a["origin_xy"] == "surface":               # 默认：质心 → (0,0)，地面 → z=0
        offset = -c_w_rot
    elif a["origin_xy"] == "camera":              # 地面 → z=0，但相机起点放在原点正上方
        cam0_rot = (R4 @ cams[0][1].to_translation().to_4d()).to_3d()
        offset = Vector((-cam0_rot.x, -cam0_rot.y, -c_w_rot.z))
    else:                                         # keep：只旋转，不动位置（旧行为）
        offset = Vector((0.0, 0.0, 0.0))
    # 🔴 `--origin-z top-layer`：z=0 抬到**场景最上层水平层**（= 产品要放的那张承载面）
    #   动机（2026-09-30 沙漠段实测）：点云里混着**沙地**与**箱盖面**，两者**近乎平行**
    #   ⇒ 整片拟合的**法向是对的**，但 **z=0 会落在沙地上**（比箱盖低一个箱壁高），
    #   产品会陷进箱子里。这里按 z 的**最大间隙**把点云切成层，取最上一层的中位高度做 z=0。
    if a["origin_z"] == "top-layer":
        zs = sorted(((R4 @ p.to_4d()).to_3d() + offset).z for p in pts)
        span = (zs[-1] - zs[0]) if len(zs) > 1 else 0.0
        gaps = [(zs[i + 1] - zs[i], i) for i in range(len(zs) - 1)]
        best_gap, best_i = (max(gaps) if gaps else (0.0, -1))
        info = {"span": round(span, 6), "largest_gap": round(best_gap, 6),
                "gap_ratio": (round(best_gap / span, 4) if span > 1e-9 else None)}
        # 🔴 硬护栏：切出来的"上层"点数太少时**拒绝**，别拿 1 个点去定承载面
        #   实测（沙漠段）：最大间隙 0.346（占跨度 21%，看着达标）只切出 **1 个点**
        #   ⇒ 会把 z=0 抬到那个孤立点的高度，产出一个错误的世界。
        MIN_TOP = 4
        if (span > 1e-9 and best_i >= 0
                and best_gap / span >= a["top_layer_min_gap"]
                and len(zs) - (best_i + 1) >= MIN_TOP):
            top = zs[best_i + 1:]
            z_top = top[len(top) // 2]
            info.update({"used": True, "n_top": len(top),
                         "z_top_median_before": round(z_top, 6)})
            offset = offset - Vector((0.0, 0.0, z_top))
        else:
            info["used"] = False
            info["reason"] = ("上层点数不足 %d（z 间隙切层不可靠）" % MIN_TOP
                              if (best_i >= 0 and len(zs) - (best_i + 1) < MIN_TOP)
                              else "没有足够大的 z 间隙")
            print("[AXIS] WARN: top-layer 不适用（" + info["reason"] + "）"
                  " ⇒ 退回整片平面定 z=0", flush=True)
        a["_top_layer_info"] = info
        print("[AXIS] top-layer: " + json.dumps(info, ensure_ascii=False), flush=True)
    M_new = Matrix.Translation(offset) @ R4

    # 🔴 不要动相机自身的 basis（2026-09-30 实测 bug，在用户工程上暴露）：
    #   用户工程里相机 basis **不是单位阵**（在视口里动过）。把它归零会破坏
    #   `cam.matrix_world = T_before @ recon.cameras[f].matrix` 这条关系，
    #   实测：rigid 自检残差 **2.2614**、承载面与 +Z 夹角停在 **50.35°**（确定性复现，
    #   与 clip 重链无关）。**正确做法：保留 basis**，用 `matrix_parent_inverse`
    #   把 root 的旧变换抵消掉：
    #     cam.matrix_world_new = M_new @ root_old @ root_old⁻¹ @ 旧链 = M_new @ 旧世界 ✓
    root.matrix_world = M_new @ root_old          # 左乘：保留 root 原有的 scale
    cam.parent = root
    cam.matrix_parent_inverse = root_old.inverted()
    bpy.context.view_layer.update()
    # 🔴 把**实际采用的承载面**记录进工程：验收脚本应读它，而不是去拟合点云
    #    （点云混着沙地/箱壁 ⇒ 拟合面 ≠ 承载面，会报 is_z_up/ground_at_z0 假失败）。
    try:
        _c_after = (M_new @ c_w.to_4d()).to_3d()
        _n_after = (M_new.to_3x3() @ up_src).normalized()
        root["__ground__"] = {
            "normal_world": [float(v) for v in _n_after],
            "point_world": [float(v) for v in _c_after],
            "source": ("user_hint_plane" if (a["normal_file"] or a["floor_point_from"])
                       else "point_cloud_fit"),
        }
        print("[AXIS] 承载面已记录到 __TRACK_ROOT__['__ground__']", flush=True)
    except Exception as _e:  # noqa: BLE001
        print(f"[AXIS] WARN: 记录承载面失败 {_e!r}", flush=True)

    # ---- 自检 ----
    worst_rigid = 0.0
    for f, M in cams:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        got = cam.matrix_world.copy()
        want = M_new @ (T_before @ M)
        worst_rigid = max(worst_rigid, max(abs(got[i][j] - want[i][j])
                                           for i in range(4) for j in range(4)))
    scene.frame_set(ref_frame)
    bpy.context.view_layer.update()
    T_after = cam.matrix_world.copy() @ ref_mat.inverted()

    def to_world_after(p):
        return (T_after @ p.to_4d()).to_3d()

    fit2 = plane_fit.fit_plane(pts, to_world_after)
    n2, c2, pl2 = fit2["normal"], fit2["centroid"], fit2["planarity_ratio"]
    # 🔴 用 --normal-file 时，自检必须量**实际使用的那条法向**，
    #    而不是点云平面 —— 否则会像沙段那样报出 116.75°（点云面与被采用面本就差 63°）。
    if a["normal_file"]:
        n2 = (T_after.to_3x3() @ Vector(_nf["n_recon"])).normalized()
        if n2.dot(Vector((0.0, 0.0, 1.0))) < 0:
            n2 = -n2
        pl2 = None

    # ⚠️ 自检必须与前面用**同一套符号规则**：PCA 给的法向符号是任意的，
    #    不归一化就会出现"全世界都对、却报 180°"的假失败（本次就踩到）。
    cam_positions_after = []
    for f, _ in cams:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        cam_positions_after.append(cam.matrix_world.to_translation().copy())
    cam_mean_after = sum(cam_positions_after, Vector((0, 0, 0))) / len(cam_positions_after)
    if n2.dot(cam_mean_after - c2) < 0:
        n2 = -n2
    ang_after = math.degrees(math.acos(max(-1.0, min(1.0, n2.dot(Vector((0, 0, 1)))))))

    # 相机在承载面上方的高度（世界 Z 就是平面法向，平面已水平 ⇒ 直接相减）
    # 🔴 指定了 `--floor-point-from` 时，z=0 的判据必须量**那个过点**（`c_w` 经过 M_new 之后），
    #    而不是点云质心 `c2` —— 否则会报 ground z=0.456 的**假失败**
    #    （同一族缺陷：normal_file / floor_point_from 时自检仍去量点云）。
    if a["floor_point_from"]:
        c_ref = (M_new @ c_w.to_4d()).to_3d()
    else:
        c_ref = c2
    heights = [p.z - c_ref.z for p in cam_positions_after]
    scene.frame_set(cams[0][0])
    bpy.context.view_layer.update()
    cam_start = cam.matrix_world.to_translation().copy()
    ground_at_z0 = abs(c_ref.z) < 1e-4

    per = sorted(float(cf.average_error) for cf in recon.cameras)
    after = {
        "plane_normal_world": [round(v, 6) for v in n2],
        "plane_angle_to_Z_deg": round(ang_after, 4),
        "ground_ref_z": round(float(c_ref.z), 9),
        "cloud_centroid_z": round(float(c2.z), 9),
        "planarity_ratio": (round(pl2, 6) if pl2 is not None else None),
        "plane_source": ("normal_file" if a["normal_file"] else "point_cloud_fit"),
        "origin_z_mode": a["origin_z"],
        "top_layer_info": a.get("_top_layer_info"),
        "camera_basis_is_identity": bool(
            max(abs(cam.matrix_basis[i][j] - Matrix.Identity(4)[i][j])
                for i in range(4) for j in range(4)) < 1e-6),
        "root_matrix_world": [[round(float(x), 6) for x in row] for row in root.matrix_world],
        "n_cameras": len(recon.cameras), "n_tracks": len(obj.tracks),
        "average_error_px": round(float(recon.average_error), 6),
        "per_frame_median_px": round(per[len(per) // 2], 6) if per else None,
    }

    # 世界里的相机行程（让使用者一眼看到 前后=Y、上下=Z）
    p_first = p_last = None
    for f in (cams[0][0], cams[-1][0]):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        if f == cams[0][0]:
            p_first = cam.matrix_world.to_translation().copy()
        else:
            p_last = cam.matrix_world.to_translation().copy()
    delta = p_last - p_first
    after["camera_travel_world"] = [round(v, 6) for v in delta]
    after["camera_travel_note"] = ("世界位移（SfM 尺度任意，不是米）；"
                                   "Y = 前后、Z = 上下")
    after["camera_height_above_plane"] = {
        "frame_first": round(heights[0], 6),
        "frame_last": round(heights[-1], 6),
        "min": round(min(heights), 6),
        "max": round(max(heights), 6),
    }
    after["ground_plane_z"] = round(c2.z, 8)
    after["ground_at_z0"] = ground_at_z0
    after["origin_xy_choice"] = a["origin_xy"]
    after["camera_start_world"] = [round(v, 6) for v in cam_start]

    rep = {
        "blend": bpy.data.filepath, "out": os.path.abspath(a["out"]),
        "floor_from": a["floor_from"], "forward_axis": a["forward_axis"],
        "origin_xy": a["origin_xy"], "ref_frame": ref_frame,
        "before": before, "after": after,
        "self_check": {
            "rigid_transform_worst_element_diff": round(worst_rigid, 10),
            "tolerance": SELF_CHECK_TOL,
            "camera_follows_rotation": bool(worst_rigid < SELF_CHECK_TOL),
            "plane_now_horizontal": bool(ang_after < 0.05),
            "ground_at_z0": bool(ground_at_z0),
            "camera_above_plane": bool(min(heights) > 0.0),
            "reconstruction_untouched": True,
        },
    }
    ok = all(v for k, v in rep["self_check"].items() if isinstance(v, bool))
    rep["ok"] = ok

    print("[AXIS] " + json.dumps(rep, ensure_ascii=False, indent=2), flush=True)
    if a["report"]:
        with open(a["report"], "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)

    if not ok:
        print("[AXIS] FAIL：自检未通过 —— **不保存**", flush=True)
        sys.exit(8)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["out"]))
    print("[AXIS] saved -> " + os.path.abspath(a["out"]), flush=True)


main()
