"""
落地与光照步骤：产品摆放 + 光照匹配

目标状态（用户手工版达到的效果，见 03_tests/out/real_ag2/prodlook/prod_f0097.png）：
  产品（手柄+硅胶套）站在承接面上，有接触阴影，受光与视频环境一致。

本脚本做三件事
--------------
A. **产品落地**：把产品集合的包围盒底面推到地面高度（自动，不靠手调）
B. **承接面**：建/更新阴影承接平面
C. **光照匹配**：按「光照契约」（由 measure_lighting.py 产出）设置
   · World 环境（HDRI 或纯色 + 强度）
   · 主光/补光（方向、色温、相对强度）
   · 色彩管理（视图变换、曝光）——**必须写死，不能吃默认值**

设计取向（重要）
----------------
用户的手工场景**没有任何灯物体**，光照全部来自 **World 环境贴图**（强度 30）。
这说明对这类"实景素材 + 产品合成"，**环境光才是主导**，实体灯是补充。
因此本脚本默认：**World 驱动为主，实体灯为辅**，与手工成果一致。

用法：
  blender --background <product_scene.blend> \
    --python place_product.py -- \
    --outdir <目录> --tag v1 \
    [--product-colls "Example_Product.001,Retro_Example_Product_Variant.001"] \
    [--ground-y 0.0] [--world-strength 30] [--cct 7100] \
    [--key-azimuth -35 --key-elevation 55] [--key-ratio 4.0] \
    [--view-transform Standard|AgX|ACES] [--render-frames 1,49,97]
"""

import bpy
import sys
import os
import json
import math
import time
from mathutils import Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {
        "outdir": None, "tag": "v1",
        # ⚠️ 产品由**多个网格 + 一个控制空物体**组成；移动/旋转/缩放靠那个空物体。
        #    因此这里要传的是**控制根物体名**（如 Example_Product_Root.001），
        #    它的全部后代会被自动纳入，作为"一个产品"整体处理。
        "roots": None,
        "ground_y": 0.0, "world_strength": None, "cct": None,
        "hdri": None, "world_color": None,
        "key_azimuth": None, "key_elevation": None, "key_ratio": None,
        "key_energy": None, "view_transform": None, "exposure": None,
        "render_frames": None, "engine": "BLENDER_EEVEE",
        "shadow_catcher": True, "make_ground": True, "up_axis": None,
        # ⚠️ 场景已有水平 shadow catcher 时**默认不再自建承接面**（否则共面 z-fighting
        #    会把接触阴影稀释约 10.6%，见 C 段实测）。要强行自建加 --force-ground。
        "force_ground": False,
        # 落地位移超过产品该轴尺寸的这个比例就告警；显式给了数值且超出则中止
        "max_shift_ratio": None,
        # ⚠️ 色彩空间纪律（用户 2026-09-23 明确要求）
        #   ① **视频加载的色彩空间** 与 **渲染输出的色彩管理** 都应该是 ACES 1.3
        #      —— 与用户常用渲染参数一致，不要另搞一套。
        #      这两个是**独立的设置**，但取值应当相同。
        #   ② 默认值即 ACES 1.3；需要用 sRGB 解读的素材再显式覆盖。
        "video_colorspace": "ACES 1.3 sRGB",   # 视频加载时
        "view_transform": None,                # None = 保持场景原值（应为 ACES 1.3）
        "default_view_transform": "ACES 1.3",  # 场景缺失时才用它兜底
    }
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k:
            i += 1
            continue
        def val():
            return argv[i + 1]
        if k == "--outdir": a["outdir"] = val(); i += 2
        elif k == "--tag": a["tag"] = val(); i += 2
        elif k == "--roots": a["roots"] = val(); i += 2
        elif k == "--product-colls": a["roots"] = val(); i += 2   # 兼容旧参数名
        elif k == "--up-axis": a["up_axis"] = int(val()); i += 2
        elif k == "--ground-y": a["ground_y"] = float(val()); i += 2
        elif k == "--world-strength": a["world_strength"] = float(val()); i += 2
        elif k == "--cct": a["cct"] = float(val()); i += 2
        elif k == "--hdri": a["hdri"] = val(); i += 2
        elif k == "--world-color": a["world_color"] = val(); i += 2
        elif k == "--key-azimuth": a["key_azimuth"] = float(val()); i += 2
        elif k == "--key-elevation": a["key_elevation"] = float(val()); i += 2
        elif k == "--key-ratio": a["key_ratio"] = float(val()); i += 2
        elif k == "--key-energy": a["key_energy"] = float(val()); i += 2
        elif k == "--view-transform": a["view_transform"] = val(); i += 2
        elif k == "--video-colorspace": a["video_colorspace"] = val(); i += 2
        elif k == "--no-video-colorspace": a["video_colorspace"] = None; i += 1
        elif k == "--exposure": a["exposure"] = float(val()); i += 2
        elif k == "--render-frames": a["render_frames"] = val(); i += 2
        elif k == "--engine": a["engine"] = val(); i += 2
        elif k == "--no-shadow-catcher": a["shadow_catcher"] = False; i += 1
        elif k == "--no-ground": a["make_ground"] = False; i += 1
        elif k == "--force-ground": a["force_ground"] = True; i += 1
        elif k == "--max-shift-ratio": a["max_shift_ratio"] = float(val()); i += 2
        else: i += 1
    if not a["outdir"]:
        print("ARGS_ERROR: --outdir required"); sys.exit(2)
    return a


def log(m):
    print(f"[P9] {m}", flush=True)


def descendants(root):
    """返回 root 自身 + 全部后代（递归）。"""
    out = [root]
    for c in bpy.data.objects:
        if c.parent == root:
            out.extend(descendants(c))
    return out


def cct_to_rgb(kelvin):
    """色温 → 线性 RGB（Tanner Helland 近似，归一化到最大分量=1）。"""
    t = max(1000.0, min(40000.0, kelvin)) / 100.0
    if t <= 66:
        r = 255.0
        g = 99.4708025861 * math.log(t) - 161.1195681661
    else:
        r = 329.698727446 * ((t - 60) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60) ** -0.0755148492)
    if t >= 66:
        b = 255.0
    elif t <= 19:
        b = 0.0
    else:
        b = 138.5177312231 * math.log(t - 10) - 305.0447927307
    rgb = [max(0.0, min(255.0, v)) / 255.0 for v in (r, g, b)]
    mx = max(rgb) or 1.0
    return [v / mx for v in rgb]


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def main():
    t0 = time.time()
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)
    tag = a["tag"]
    report = {"args": a, "steps": []}

    def step(name, **kv):
        report["steps"].append({"step": name, "t": round(time.time() - t0, 2), **kv})
        log(f"{name}: {kv}")

    scene = bpy.context.scene

    # ---------------- A. 识别产品（以控制根物体为单位）----------------
    # ⚠️ 实测教训（2026-09-23）：产品由**多个网格 + 一个控制空物体**组成。
    #    早期版本按名字逐个抓网格，结果把**不同颜色变体**的零件混在一起
    #    （场景里并存 Example_Product.001/.002/.003 与各自的 Retopo_* 配件），
    #    抬升后出现"硅胶套与手柄错位"。
    #    正确做法：**以控制根物体为根，取其全部后代作为一个产品整体**，
    #    移动/旋转/缩放只作用于根物体。
    root_names = None
    if a["roots"]:
        root_names = [n.strip() for n in a["roots"].split(",") if n.strip()]

    roots = []
    if root_names:
        for n in root_names:
            o = bpy.data.objects.get(n)
            if o is None:
                log(f"警告：找不到控制根物体 {n}")
                continue
            roots.append(o)
    else:
        # 自动识别：没有父级、且有网格后代、名字不像承接面/相机/灯光 的空物体/物体
        exclude_kw = ("plane", "shadow", "ground", "桌面", "地面", "环境",
                      "camera", "light", "灯光", "参考", "pattern", "empty.")
        for o in bpy.data.objects:
            ln = o.name.lower()
            if any(k in ln for k in exclude_kw):
                continue
            fam = [d for d in descendants(o) if d.type in ("MESH", "CURVE")]
            if fam and o.parent is None:
                roots.append(o)

    if not roots:
        log("ERROR: 找不到产品控制根物体；请用 --roots 指定"); sys.exit(3)

    # 展开为"产品物体集合"（根 + 全部后代）
    product_objs = []
    for r in roots:
        for d in descendants(r):
            if d.type in ("MESH", "CURVE") and d not in product_objs:
                product_objs.append(d)

    report["product_roots"] = [o.name for o in roots]
    report["product_meshes"] = [o.name for o in product_objs]
    step("product_identified", roots=[o.name for o in roots],
         n_meshes=len(product_objs),
         meshes=[o.name for o in product_objs][:20])

    # ---------------- B. 判定"上方向" ----------------
    # ⚠️ 实测教训（2026-09-24）：**优先看 shadow catcher**，不要看"面积最大的平面"。
    #
    #   本场景实测：
    #     `Plane.001`      尺寸 (1.993, 0.167, 2.000)  法线沿 Y  面积 3.99 m² ← 这是**竖直背板**
    #     `桌面阴影`        尺寸 (1.866, 0.760, 0.000)  法线沿 Z  面积 1.42 m² ← 这才是**桌面**
    #     `桌面间接环境`     尺寸 (1.866, 0.760, 0.000)  法线沿 Z
    #
    #   旧判据"面积最大的平面"会选中竖直背板 → up=Y（错），
    #   于是按 Y 位移 +0.09174 m。因为 Y 在 Z-up 世界里是**水平方向**，
    #   产品没浮起来（Z 仍贴 0），而是**在桌面上被平移了 9.2 cm**，偏离跟踪解算位置。
    #
    #   新判据：
    #     ① 只在 `is_shadow_catcher` 的**水平承接面**里投票（用户手做的桌子就在这里）
    #     ② 多张承接面取面积加权，超过一张同轴即确认
    #     ③ 一个都没有时才退回"面积最大的平面"，并明确告警
    from collections import Counter
    votes = Counter()
    evidence = []
    for o in bpy.data.objects:
        if o.type != "MESH" or not getattr(o, "is_shadow_catcher", False):
            continue
        try:
            n = o.matrix_world.to_3x3() @ Vector(o.data.polygons[0].normal)
            n.normalize()
        except Exception:
            continue
        a_idx = max(range(3), key=lambda i: abs(n[i]))
        if abs(n[a_idx]) < 0.9:          # 不是干净的水平/竖直面，不投票
            continue
        # 用世界 bbox 算被它张开的两个轴的面积
        lo = [1e18] * 3; hi = [-1e18] * 3
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                lo[i] = min(lo[i], w[i]); hi[i] = max(hi[i], w[i])
        area = 1.0
        for i in range(3):
            if i != a_idx:
                area *= (hi[i] - lo[i])
        votes[a_idx] += 1
        evidence.append({"object": o.name, "axis": "XYZ"[a_idx],
                         "normal_dot": round(abs(n[a_idx]), 4),
                         "area": round(area, 4),
                         "at": round(min(lo[a_idx], hi[a_idx]), 5)})

    if votes:
        up_axis = votes.most_common(1)[0][0]
        axis_source = {"method": "shadow_catcher 承接面投票",
                       "axis": "XYZ"[up_axis], "votes": {"XYZ"[k]: v for k, v in votes.items()},
                       "evidence": evidence}
        if up_axis != 2:
            log(f"⚠️ 承接面判定的 up 轴是 {'XYZ'[up_axis]}，不是 Blender 惯例的 Z —— 请复核")
    else:
        # 退路：面积最大的平面（会误判竖直背板，仅作兜底）
        up_axis = None
        best_area = -1.0
        for o in bpy.data.objects:
            if o.type != "MESH":
                continue
            ln = o.name.lower()
            if not any(k in ln for k in ("plane", "桌面", "地面", "ground", "环境", "floor")):
                continue
            try:
                n = o.matrix_world.to_3x3() @ Vector(o.data.polygons[0].normal)
                n.normalize()
            except Exception:
                continue
            a_idx = max(range(3), key=lambda i: abs(n[i]))
            size_w = [0.0, 0.0, 0.0]
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                for i in range(3):
                    size_w[i] = max(size_w[i], abs(w[i]))
            area = 1.0
            for i in range(3):
                if i != a_idx:
                    area *= size_w[i]
            if area > best_area:
                best_area = area
                up_axis = a_idx
                axis_source = {"method": "⚠️ 退路：面积最大的平面（可能误选竖直背板）",
                               "object": o.name, "normal": [round(v, 4) for v in n],
                               "axis": "XYZ"[a_idx], "approx_area": round(area, 4)}
        if up_axis is None:
            up_axis = 2
            axis_source = {"method": "⚠️ 无任何参考面，回退 Blender 惯例 Z-up",
                           "axis": "Z"}
    up_axis_auto = up_axis
    step("up_axis_detected", **axis_source)

    # ---------------- C. 产品落地 ----------------
    def world_bbox(objs):
        # ⚠️ 实测教训（2026-09-24）：**绝对不能用 `o.bound_box`**。
        #
        #   实测：本产品 `bound_box` 给出的 up 轴最低点 = -0.09174，
        #   而真实顶点最低点 = -0.08167，**外扩了 0.0101 m**。
        #   脚本用 bound_box 量出偏移、却把修正施加到顶点上 → 两者不一致，
        #   产品最终比目标高出 1.0 cm（实测 grounded 后 Y 最低点 = +0.01007）。
        #
        #   所以测量必须和修正用**同一份数据**：真实顶点。
        #   CURVE（`Example_Product灯光.001`）没有 .vertices，用 to_mesh() 取。
        dg = bpy.context.evaluated_depsgraph_get()
        lo = Vector((1e18, 1e18, 1e18))
        hi = Vector((-1e18, -1e18, -1e18))
        n_used = 0
        for o in objs:
            pts = []
            try:
                ev = o.evaluated_get(dg)
                me = ev.to_mesh()
                if me is not None and len(me.vertices):
                    M = o.matrix_world
                    pts = [M @ v.co for v in me.vertices]
                    ev.to_mesh_clear()
            except Exception as e:
                log(f"  (取几何失败 {o.name}: {e})")
                pts = []
            if not pts:
                log(f"  ⚠️ {o.name} type={o.type} 无几何，未计入 bbox")
                continue
            n_used += 1
            for w in pts:
                for i in range(3):
                    if w[i] < lo[i]:
                        lo[i] = w[i]
                    if w[i] > hi[i]:
                        hi[i] = w[i]
        log(f"  world_bbox: 用真实顶点，参与物体 {n_used}/{len(objs)}")
        return lo, hi

    lo, hi = world_bbox(product_objs)
    size = hi - lo
    report["product"] = {
        "roots": [o.name for o in roots],
        "objects": [o.name for o in product_objs],
        "n_objects": len(product_objs),
        "bbox_size_m": [round(v, 5) for v in size],
        "bbox_min": [round(v, 5) for v in lo],
        "bbox_max": [round(v, 5) for v in hi],
    }
    step("product_bbox", n=len(product_objs),
         size=[round(v, 4) for v in size],
         bottom=round(lo[up_axis], 5))

    # 沿"上方向"把产品推到地面。
    # ⚠️ 实测踩坑（两次）：产品物体层级很深且父级带极端缩放：
    #      Example_Product.001 ← Example_Product_Root.001(EMPTY, scale=0.001)
    #      而子物体的 matrix_parent_inverse 是 1000（互相抵消）
    #    → 改 `location` 会再乘一遍 1000，实际位移几乎为零（实测底部从
    #      -0.088 变成 -4.565，完全错位）。
    #   **唯一可靠的做法：直接对 matrix_world 施加世界位移**，
    #   让 Blender 自己反解 local / parent_inverse 的组合。
    up_axis = int(a["up_axis"]) if a["up_axis"] is not None else int(up_axis_auto)
    dy_world = a["ground_y"] - lo[up_axis]

    # ⚠️ 位移异常预警（2026-09-24 加的护栏）
    #   实测事故：up 轴误判成 Y 之后，脚本把产品**水平**推了 0.09174 m，
    #   相对产品高度 0.0647 m 是 142%，却毫无提示地完成了。
    #   这个量级的位移必须是**显式确认过**的，不能悄悄发生。
    _ph = float(size[up_axis])
    _ratio = abs(dy_world) / _ph if _ph > 1e-9 else float("inf")
    log(f"落地位移 = {dy_world:+.5f} m（沿 {'XYZ'[up_axis]}），"
        f"产品该轴尺寸 = {_ph:.5f} m，占比 {_ratio*100:.1f}%")
    if _ratio > 0.20:
        log("!" * 70)
        log(f"⚠️ 位移异常：占产品尺寸 {_ratio*100:.1f}%（阈值 20%）")
        log(f"⚠️ up 轴判据来源：{axis_source}")
        log("⚠️ 若 up 轴判错，这个位移会把产品**平移**到错误位置（不是抬高）")
        log("⚠️ 产品在原工程已贴地时应传 --up-axis 或 --max-shift-ratio 放宽")
        log("!" * 70)
        if a["max_shift_ratio"] is not None and _ratio > float(a["max_shift_ratio"]):
            log(f"FATAL: 超过 --max-shift-ratio={a['max_shift_ratio']}，中止（未修改场景）")
            sys.exit(5)
    step("grounding_shift_check", shift=round(dy_world, 5),
         axis="XYZ"[up_axis], product_size_on_axis=round(_ph, 5),
         ratio=round(_ratio, 4),
         method=axis_source.get("method") if isinstance(axis_source, dict) else None)
    # ---------------- C2. 产品落地：**直接改网格顶点** ----------------
    # ⚠️ 四次尝试的教训（全部实测过，都不可靠）：
    #   ① 改 object.location  —— 被父级缩放(0.001)+parent_inverse(1000) 抵消
    #   ② 改 object.matrix_world —— 部分物体生效（底部只走到 -0.0141）
    #   ③ 手工设 parent + matrix_parent_inverse —— Retopo_Example_Product.001 完全不传导
    #   ④ bpy.ops.object.parent_set(keep_transform) —— 在 --background 下没改父级
    #
    # **最底层、绝对可靠的做法：把网格顶点在世界空间平移，写回局部坐标。**
    # 它不依赖任何父子关系或算子行为：
    #     v_local_new = M⁻¹ · (M · v_local_old + Δ)
    def ground_by_mesh_shift(objs, axis, delta_world):
        if abs(delta_world) < 1e-12:
            return 0
        d = Vector((0.0, 0.0, 0.0))
        d[axis] = delta_world
        n_moved = 0
        for o in objs:
            if o.type != "MESH" or o.data is None:
                continue
            Minv = o.matrix_world.inverted()
            me = o.data
            for v in me.vertices:
                w = o.matrix_world @ v.co
                v.co = Minv @ (w + d)
            me.update()
            n_moved += 1
        return n_moved

    # ---------------- C2. 产品落地：移动**控制根物体** ----------------
    # ⚠️ 五轮尝试的教训（全部实测过）：
    #   ① 改每个网格的 location —— 被父级缩放(0.001)+parent_inverse(1000) 抵消
    #   ② 改每个网格的 matrix_world —— 部分物体生效，底部只走到 -0.0141
    #   ③ 手工设 parent + matrix_parent_inverse —— 有个物体完全不传导
    #   ④ bpy.ops.object.parent_set(keep_transform) —— 后台模式没改父级
    #   ⑤ 直接平移网格顶点 —— 能精确落地，但**会破坏产品内部层级**，
    #      且若把不同变体的零件混在一起抬升 → 部件错位
    #
    # **正确做法（用户指明）：产品由多个网格 + 一个控制空物体组成，
    #   移动/旋转/缩放只作用于那个控制根物体。**
    #   根物体没有父级，直接改它的 location 即可，干净且不破坏层级。
    root_delta = Vector((0.0, 0.0, 0.0))
    root_delta[up_axis] = dy_world
    moved_roots = []
    for r in roots:
        r.location = r.location + root_delta
        moved_roots.append(r.name)
    bpy.context.view_layer.update()
    _ = bpy.context.evaluated_depsgraph_get()   # 刷新，否则复核读到旧几何
    n_mesh = len(product_objs)
    step("grounding_applied", roots_moved=moved_roots,
         delta=[round(v, 5) for v in root_delta])
    lo2, hi2 = world_bbox(product_objs)
    report["placement"] = {
        "up_axis": "XYZ"[up_axis],
        "shift_applied": round(dy_world, 5),
        "bbox_min_after": [round(v, 5) for v in lo2],
        "bbox_max_after": [round(v, 5) for v in hi2],
    }
    step("product_grounded", up_axis="XYZ"[up_axis], shift=round(dy_world, 5),
         bottom_before=round(lo[up_axis], 5),
         bottom_after=round(lo2[up_axis], 6),
         meshes_shifted=n_mesh)

    # ---------------- C. 承接面 ----------------
    # 实测教训（2026-09-24，A/B 对照）：
    #   场景里**本来就有**用户手做的 shadow catcher（`桌面阴影`、`桌面间接环境`，
    #   同为 z=0 的水平面）。再放一块自己的平面会与它们**共面 z-fighting**，
    #   命中哪张不确定 → 接触阴影被稀释。
    #
    #   实测数据（帧 13，OTX 渲染，分别隐藏/显示 __P9_GROUND__）：
    #     shadow catcher alpha（=阴影强度），产品底部往下逐带平均：
    #       0~20px   有地面 0.20393  无地面 0.22362  差 -0.01969
    #       40~60px  有地面 0.12053  无地面 0.13552  差 -0.01498
    #       100~120px 有地面 0.03296 无地面 0.03826  差 -0.00531
    #     环带(3~43px) 均值 0.14988 vs 0.16587 → **有地面时阴影弱 10.6%**
    #     差分图可见我那张平面留下的几何直边
    #
    #   默认改为：**场景已有 shadow catcher 承接面时不再新建**，除非显式 --force-ground。
    existing_catchers = []
    for ob in scene.objects:
        if not getattr(ob, "is_shadow_catcher", False):
            continue
        try:
            me = ob.data
            n = ob.matrix_world.to_3x3() @ Vector(me.polygons[0].normal)
            n.normalize()
            wc = ob.matrix_world @ Vector(me.polygons[0].center)
        except Exception:
            continue
        # 水平面 = 法线基本对齐世界 up 轴
        if abs(n[up_axis]) > 0.9:
            existing_catchers.append({
                "name": ob.name, "normal_up_dot": round(abs(n[up_axis]), 4),
                "height_on_up_axis": round(wc[up_axis], 5)})

    if a["make_ground"] and existing_catchers and not a["force_ground"]:
        log(f"跳过自建承接面：场景已有 {len(existing_catchers)} 个水平 shadow catcher")
        for c in existing_catchers:
            log(f"    {c['name']}  up·n={c['normal_up_dot']}  h={c['height_on_up_axis']}")
        log("  实测：自建平面与它们共面会 z-fighting，使阴影弱约 10.6%")
        log("  确实需要时加 --force-ground")
        step("ground_plane_skipped", reason="场景已有水平 shadow catcher",
             existing=existing_catchers,
             measured_shadow_weakening=0.106)
    elif a["make_ground"]:
        g = bpy.data.objects.get("__P9_GROUND__")
        if g is None:
            bpy.ops.mesh.primitive_plane_add(size=8.0)
            g = bpy.context.active_object
            g.name = "__P9_GROUND__"
        g.location = (0.0, a["ground_y"], 0.0) if up_axis == 1 else (0.0, 0.0, a["ground_y"])
        try:
            g.is_shadow_catcher = bool(a["shadow_catcher"])
        except Exception as e:
            log(f"is_shadow_catcher 不可用: {e}")
        step("ground_plane", plane_name=g.name,
             shadow_catcher=bool(a["shadow_catcher"]),
             location=[round(v, 4) for v in g.location])

    # ---------------- D. 光照匹配 ----------------
    # World 环境
    w = scene.world
    if w is None:
        w = bpy.data.worlds.new("P9World"); scene.world = w
    w.use_nodes = True
    bg_nodes = [n for n in w.node_tree.nodes if n.type == "BACKGROUND"]
    bg = bg_nodes[0] if bg_nodes else w.node_tree.nodes.new("ShaderNodeBackground")

    if a["hdri"] and os.path.exists(a["hdri"]):
        img = bpy.data.images.load(os.path.abspath(a["hdri"]))
        env = None
        for n in w.node_tree.nodes:
            if n.type == "TEX_ENVIRONMENT":
                env = n
        if env is None:
            env = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
            links = w.node_tree.links
            links.new(env.outputs["Color"], bg.inputs["Color"])
        env.image = img
        light_src = f"hdri:{os.path.basename(a['hdri'])}"
    else:
        col = [0.5, 0.5, 0.5]
        if a["world_color"]:
            col = [float(v) for v in a["world_color"].split(",")]
        if a["cct"]:
            lin = [srgb_to_linear(v) for v in cct_to_rgb(a["cct"])]
            col = [col[i] * lin[i] for i in range(3)]
        # ⚠️ 实测教训（2026-09-24）：用户的 World 里 `Background.Color` **已被连线**
        #    （Environment Texture → Hue/Sat/Value → Mix → Color）。
        #    往已连线的插槽写 default_value 是**空改**，但会把用户原来的默认值
        #    （实测 (0.0509, 0.0509, 0.0509)）改成 (0.5, 0.5, 0.5)，
        #    污染工程文件、也让人误以为脚本改动了光照。已连线就别写。
        c_sock = bg.inputs["Color"]
        if c_sock.is_linked:
            log("World Background.Color 已被连线（环境贴图驱动）→ 不写 default_value")
            light_src = "env_texture(已连线，脚本未改动)"
        else:
            c_sock.default_value = (col[0], col[1], col[2], 1.0)
            light_src = f"solid(cct={a['cct']})"
    if a["world_strength"] is not None:
        s_sock = bg.inputs["Strength"]
        if s_sock.is_linked:
            log("World Background.Strength 已被连线 → 不写")
        elif abs(float(s_sock.default_value) - a["world_strength"]) < 1e-9:
            log(f"World Background.Strength 已是 {a['world_strength']}，无需改动")
        else:
            log(f"World Background.Strength {s_sock.default_value} -> {a['world_strength']}")
            s_sock.default_value = a["world_strength"]
    step("world_set", source=light_src,
         color_linked=bool(bg.inputs["Color"].is_linked),
         color_default=[round(v, 4) for v in bg.inputs["Color"].default_value],
         strength=round(float(bg.inputs["Strength"].default_value), 4))

    # 实体灯（辅）：主光/补光
    made_lights = []
    if a["key_azimuth"] is not None and a["key_elevation"] is not None:
        # 主光：以相机为参照的方位角/俯仰角 → 世界坐标
        cam = scene.camera
        base_yaw = 0.0
        if cam:
            base_yaw = math.atan2(cam.matrix_world.to_3x3()[1][0],
                                  cam.matrix_world.to_3x3()[0][0])
        az = math.radians(a["key_azimuth"])
        el = math.radians(a["key_elevation"])
        # 主光放在产品上方、按方位角偏移
        cx = (lo2[0] + hi2[0]) / 2.0
        cz = (lo2[2] + hi2[2]) / 2.0
        span = max(size[0], size[2]) * 4.0
        lx = cx + span * math.sin(az + base_yaw)
        lz = cz + span * math.cos(az + base_yaw)
        ly = a["ground_y"] + span * math.tan(el)
        for nm, energy, colt, pos in (
            ("__P9_KEY__", a["key_energy"] or 60.0, cct_to_rgb(a["cct"] or 6500),
             (lx, ly, lz)),
        ):
            d = bpy.data.lights.new(nm, type="AREA")
            d.energy = energy
            d.size = span * 0.5
            d.color = tuple(colt)
            o = bpy.data.objects.new(nm, d)
            scene.collection.objects.link(o)
            o.location = pos
            # 朝向产品中心
            target = Vector((cx, (lo2[1] + hi2[1]) / 2.0, cz))
            direction = target - Vector(pos)
            o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            made_lights.append({"name": nm, "energy": energy,
                                "pos": [round(v, 4) for v in pos],
                                "size": round(d.size, 4)})

        # 补光：主光的对侧，强度按光比
        if a["key_ratio"]:
            inv_ratio = 1.0 / max(a["key_ratio"], 1e-6)
            fill_pos = (cx - (lx - cx), a["ground_y"] + span * 0.6, cz - (lz - cz))
            d = bpy.data.lights.new("__P9_FILL__", type="AREA")
            d.energy = (a["key_energy"] or 60.0) * inv_ratio
            d.size = span
            d.color = tuple(cct_to_rgb((a["cct"] or 6500) + 200))
            o = bpy.data.objects.new("__P9_FILL__", d)
            scene.collection.objects.link(o)
            o.location = fill_pos
            target = Vector((cx, (lo2[1] + hi2[1]) / 2.0, cz))
            o.rotation_euler = (target - Vector(fill_pos)).to_track_quat("-Z", "Y").to_euler()
            made_lights.append({"name": "__P9_FILL__", "energy": d.energy,
                                "ratio": a["key_ratio"]})
    report["lights_created"] = made_lights
    step("lights", n=len(made_lights), lights=made_lights)

    # ---------------- E. 色彩管理（与用户常用渲染参数一致）----------------
    # ⚠️ 色彩空间纪律（用户 2026-09-23 明确要求）
    #
    # ① **视频加载色彩空间** 与 **渲染色彩管理** 都应为 **ACES 1.3**。
    #    这两者是独立设置，但用户要求取值一致，且不得自行另搞一套。
    #    `clip.colorspace_settings.name` 决定视频被如何解读；
    #    `view_settings.view_transform` 决定渲染结果如何显示/输出。
    #
    # ② **不要擅自改 `view_transform`**。本场景原值就是 ACES 1.3。
    #    我曾改成 `Standard`，导致产品色调偏移（实测偏暗、偏蓝）。
    #    默认行为：保持场景原值；仅在场景缺失或显式传参时才写。
    target_vcs = a["video_colorspace"]
    if target_vcs:
        n_fixed = 0
        for c in bpy.data.movieclips:
            try:
                old = c.colorspace_settings.name
                if old == target_vcs:
                    continue
                c.colorspace_settings.name = target_vcs
                n_fixed += 1
                log(f"MovieClip {c.name}: colorspace {old!r} -> {target_vcs!r}")
            except Exception as e:
                log(f"设置 clip colorspace 失败: {e}")
        for im in bpy.data.images:
            if im.source in ("MOVIE", "SEQUENCE"):
                try:
                    old = im.colorspace_settings.name
                    if old == target_vcs:
                        continue
                    im.colorspace_settings.name = target_vcs
                    n_fixed += 1
                    log(f"Image {im.name}: colorspace {old!r} -> {target_vcs!r}")
                except Exception as e:
                    log(f"设置 image colorspace 失败: {e}")
        step("video_colorspace", target=target_vcs, n_changed=n_fixed)

    # 渲染视图变换：优先保持场景原值；显式传参才改
    cur_vt = scene.view_settings.view_transform
    want_vt = a["view_transform"]
    if want_vt:
        if cur_vt != want_vt:
            try:
                scene.view_settings.view_transform = want_vt
                log(f"view_transform {cur_vt!r} -> {want_vt!r}（按参数）")
            except Exception as e:
                log(f"view_transform 设置失败: {e}")
    else:
        # 只在明显不是 ACES 1.3 时提示，不擅自改
        if "ACES" not in str(cur_vt).upper():
            log(f"⚠️ 提示：当前 view_transform={cur_vt!r}，"
                f"与常用参数（ACES 1.3）不同。未擅自改动；"
                f"如需统一请显式传 --view-transform \"ACES 1.3\"")
    if a["exposure"] is not None:
        scene.view_settings.exposure = a["exposure"]
    step("colour_management",
         video_colorspace=(bpy.data.movieclips[0].colorspace_settings.name
                           if bpy.data.movieclips else None),
         view_transform=scene.view_settings.view_transform,
         look=scene.view_settings.look,
         exposure=scene.view_settings.exposure,
         display=scene.display_settings.display_device)

    # ---------------- F. 落盘 + 可选渲染 ----------------
    blend_out = os.path.join(outdir, f"product_placed_{tag}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out)
    report["blend"] = blend_out

    if a["render_frames"]:
        frames = [int(x) for x in a["render_frames"].split(",") if x.strip()]
        scene = bpy.context.scene          # 保存后重新取，规避失效引用
        # 渲染设置
        try:
            if a["engine"] == "CYCLES":
                import addon_utils
                addon_utils.enable("cycles", default_set=True, persistent=True)
                scene.render.engine = "CYCLES"
                scene.cycles.samples = 48
            else:
                scene.render.engine = a["engine"]
        except Exception as e:
            log(f"引擎设置失败: {e}")
        scene.render.film_transparent = True
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        # 清掉可能存在的空合成器（会吞掉渲染输出）
        try:
            scene.use_nodes = False
        except Exception:
            pass
        for f in [x for x in bpy.data.objects if x.name.startswith("__SHADOW_CATCHER__")]:
            bpy.data.objects.remove(f, do_unlink=True)
        seq = os.path.join(outdir, "alpha")
        os.makedirs(seq, exist_ok=True)
        rendered = []
        for f in frames:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(seq, f"p{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            p = os.path.join(seq, f"p{f:04d}.png")
            rendered.append({"frame": f, "file": p, "exists": os.path.exists(p)})
            log(f"rendered {f}")
        report["rendered"] = rendered

    report["ok"] = True
    with open(os.path.join(outdir, f"place_{tag}_report.json"), "w",
              encoding="utf-8") as fp:
        json.dump(report, fp, ensure_ascii=False, indent=2)
    log(f"DONE -> {blend_out}")


main()
