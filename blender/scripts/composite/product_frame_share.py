# -*- coding: utf-8 -*-
"""产品在画面里到底占多大 —— **同时给线性占比与面积占比**，并可扫描最佳落位。

为什么要同时给两个口径
----------------------
"占画面 45%"这句话**有歧义**：
  · **线性占比**（宽/高）—— 设计文档里"占宽 45–50%"用的是这个；
  · **面积占比** —— 观众感知的"大不大"更接近这个。
两者差一个平方量级：**宽 50% × 高 50% 的物体，面积只占 25%**。
只报一个数就会在两个口径之间来回误解（本项目真实发生过：
报"占宽 25.9%"被读成"画面四分之一都是产品"，而面积其实只有 ~7%）。

本脚本对一个给定的地面落位，用已标定的相机（世界 = 米）逐帧算：
  · 产品**外接盒 8 角的投影凸包**（接近"观众看到的轮廓"）的 宽/高/面积 占比
  · 产品**地面投影矩形**的面积占比（俯视占地）
并可 `--scan` 在承载面上搜索一个"全程都在画面内且占比最大"的落位。

用法：
  blender --background <tracked_metered.blend> --python product_frame_share.py -- \
      --out report.json [--frames 1,25,49,73,97] \
      [--at center|ground-origin|u,v | --scan] \
      [--product 0.15962,0.10563,0.06493] [--yaw-deg 0]
"""
import bpy
import sys
import os
import json
import math
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane_fit


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"out": None, "frames": None, "at": "center", "scan": False,
         "product": "0.15962,0.10563,0.06493", "yaw": None, "yaw_mode": "toward",
         "emit_empty": None}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif k == "--frames":
            a["frames"] = argv[i + 1]; i += 2
        elif k == "--at":
            a["at"] = argv[i + 1]; i += 2
        elif k == "--scan":
            a["scan"] = True; i += 1
        elif k == "--product":
            a["product"] = argv[i + 1]; i += 2
        elif k == "--yaw-deg":
            a["yaw"] = float(argv[i + 1]); i += 2
        elif k == "--yaw-mode":
            a["yaw_mode"] = argv[i + 1]; i += 2
        elif k == "--emit-empty":
            a["emit_empty"] = argv[i + 1]; i += 2
        else:
            i += 1
    return a


def main():
    a = parse_args()
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    scene = bpy.context.scene
    cam = scene.camera
    W, H = int(clip.size[0]), int(clip.size[1])
    f_px = float(clip.tracking.camera.focal_length_pixels)
    kx, ky = f_px / W, f_px / H
    L, Wd, Hd = [float(x) for x in a["product"].split(",")]

    cams = sorted(((int(cf.frame), Matrix(cf.matrix)) for cf in recon.cameras),
                  key=lambda r: r[0])
    scene.frame_set(cams[0][0])
    bpy.context.view_layer.update()
    T = cam.matrix_world.copy() @ cams[0][1].inverted()

    # 每帧的 world->camera（含内参），并预取位姿
    poses = {}
    for f, M in cams:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        mw = cam.matrix_world.copy()
        poses[f] = {"C": mw.to_translation().copy(),
                    "Ri": mw.inverted().to_3x3(),
                    "ti": mw.inverted().to_translation(),
                    "view": (mw.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()}

    def to_px(P, f):
        p = poses[f]
        Pc = p["Ri"] @ Vector(P) + p["ti"]
        if Pc.z >= -1e-9:
            return None
        u = 0.5 - kx * (Pc.x / Pc.z)
        v = 0.5 - ky * (Pc.y / Pc.z)
        return (u * W, (1.0 - v) * H)

    def product_corners(center_xy, yaw_rad):
        """产品平放在地面上的外接盒 8 角（长轴沿地面某方向）。"""
        c = Vector((center_xy[0], center_xy[1], Hd / 2.0))
        ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)
        pts = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    dx, dy, dz = sx * L / 2, sy * Wd / 2, sz * Hd / 2
                    pts.append(Vector((c.x + ca * dx - sa * dy,
                                       c.y + sa * dx + ca * dy,
                                       c.z + dz)))
        return pts

    def measure(center_xy):
        per = {}
        for f in poses:
            # 朝向是**免费杠杆**：长轴顺着视线会被透视压缩（宽小高大），
            # 长边横跨画面则宽占比大。默认 toward；--yaw-mode across 换另一种。
            if a["yaw"] is not None:
                yaw = a["yaw"] * math.pi / 180.0
            else:
                v = poses[f]["view"]
                yaw = math.atan2(v.y, v.x)
                if a["yaw_mode"] == "across":
                    yaw += math.pi / 2.0
            px = [to_px(P, f) for P in product_corners(center_xy, yaw)]
            if any(p is None for p in px):
                per[f] = None
                continue
            xs = [p[0] for p in px]
            ys = [p[1] for p in px]
            bw = max(xs) - min(xs)
            bh = max(ys) - min(ys)
            # 凸包面积
            pts = sorted(set(px))
            hull = []

            def cross(o, p, q):
                return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])

            for p in pts:
                while len(hull) >= 2 and cross(hull[-2], hull[-1], p) <= 0:
                    hull.pop()
                hull.append(p)
            lower = len(hull) + 1
            for p in reversed(pts):
                while len(hull) >= lower and cross(hull[-2], hull[-1], p) <= 0:
                    hull.pop()
                hull.append(p)
            hull.pop()
            area = 0.0
            for i in range(len(hull)):
                x1, y1 = hull[i]
                x2, y2 = hull[(i + 1) % len(hull)]
                area += x1 * y2 - x2 * y1
            area = abs(area) / 2.0
            in_frame = (min(xs) >= 0 and max(xs) <= W - 1 and min(ys) >= 0 and max(ys) <= H - 1)
            per[f] = {
                "width_share": round(bw / W, 4),
                "height_share": round(bh / H, 4),
                "bbox_area_share": round((bw * bh) / (W * H), 4),
                "hull_area_share": round(area / (W * H), 4),
                "fully_in_frame": bool(in_frame),
                "px_bbox": [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))],
            }
        return per

    # 候选落位
    if a["at"] == "center":
        scene.frame_set(cams[len(cams) // 2][0])
        bpy.context.view_layer.update()
        C = cam.matrix_world.to_translation()
        v = (cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        t = -C.z / v.z
        base = (C + v * t)
        base_xy = (base.x, base.y)
    elif a["at"] == "ground-origin":
        base_xy = (0.0, 0.0)
    else:
        base_xy = tuple(float(x) for x in a["at"].split(","))

    res = {"blend": bpy.data.filepath, "clip_size": [W, H],
           "product_LWH_m": [L, Wd, Hd],
           "metric_note": ("width_share / height_share 是**线性占比**；"
                           "hull_area_share 是**面积占比**（8 角投影凸包 ÷ 画面面积）。"
                           "线性 50%×50% ⇒ 面积最多 25%。"),
           "placement_center_xy_m": [round(base_xy[0], 6), round(base_xy[1], 6)],
           "per_frame": {}}

    keys = sorted(poses)
    sel = ([int(x) for x in a["frames"].split(",")] if a["frames"]
           else [keys[0], keys[len(keys) // 2], keys[-1]])
    m = measure(base_xy)
    for f in sel:
        if f in m and m[f]:
            res["per_frame"][str(f)] = m[f]
    print("[SHARE] 落位 = " + json.dumps(res["placement_center_xy_m"]) +
          "  产品 = " + f"{L*100:.1f}x{Wd*100:.1f}x{Hd*100:.1f} cm", flush=True)
    for k, v in res["per_frame"].items():
        print(f"[SHARE]   f{k:>3}  宽 {v['width_share']*100:5.1f}%  高 {v['height_share']*100:5.1f}%"
              f"  **面积 {v['hull_area_share']*100:5.2f}%**  "
              f"(外接框面积 {v['bbox_area_share']*100:5.2f}%)  全程在框内={v['fully_in_frame']}",
              flush=True)

    # 扫描：在承载面上找一个"全程在画面内且最小占比最大"的落位
    if a["scan"]:
        best = None
        n = 21
        span = 3.0
        for i in range(n):
            for j in range(n):
                x = base_xy[0] - span / 2 + span * i / (n - 1)
                y = base_xy[1] - span / 2 + span * j / (n - 1)
                mm = measure((x, y))
                vals = [mm[f] for f in keys if mm[f]]
                if len(vals) != len(keys) or not all(v["fully_in_frame"] for v in vals):
                    continue
                worst = min(v["width_share"] for v in vals)
                score = min(v["hull_area_share"] for v in vals)
                if best is None or score > best["score"]:
                    best = {"score": score, "worst_width_share": worst,
                            "xy": [round(x, 6), round(y, 6)],
                            "last_frame_width_share": mm[keys[-1]]["width_share"],
                            "first_frame_width_share": mm[keys[0]]["width_share"]}
        if best:
            res["best_placement"] = best
            print("[SHARE] 扫描最佳落位 = " + json.dumps(best, ensure_ascii=False), flush=True)
            mm = measure(tuple(best["xy"]))
            for f in (keys[0], keys[-1]):
                v = mm[f]
                if v:
                    print(f"[SHARE]   best f{f}: 宽 {v['width_share']*100:.1f}%  "
                          f"面积 {v['hull_area_share']*100:.2f}%", flush=True)
        else:
            res["best_placement"] = None
            print("[SHARE] 扫描：没有任何落位能全程留在画面内", flush=True)

    if a["out"]:
        with open(a["out"], "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=2)

    # ---- 把推荐落位落成一个空物体，供阶段⑨使用（可选）----
    if a["emit_empty"] and res.get("best_placement"):
        xy = res["best_placement"]["xy"]
        e = bpy.data.objects.get(a["emit_empty"])
        if e is None:
            e = bpy.data.objects.new(a["emit_empty"], None)
            scene.collection.objects.link(e)
        e.empty_display_type = "PLAIN_AXES"
        e.empty_display_size = max(L, Wd) * 0.6
        e.location = (xy[0], xy[1], 0.0)
        v = poses[keys[len(keys) // 2]]["view"]
        yaw = math.atan2(v.y, v.x) + (math.pi / 2.0 if a["yaw_mode"] == "across" else 0.0)
        e.rotation_euler = (0.0, 0.0, yaw)
        e["__product_placement__"] = json.dumps({
            "why": "扫描出的'全程在画面内且占比最大'的地面落位（建议值，非设计定稿）",
            "product_LWH_m": [L, Wd, Hd], "yaw_mode": a["yaw_mode"],
            "yaw_rad": round(yaw, 6),
            "first_frame_width_share": res["best_placement"]["first_frame_width_share"],
            "last_frame_width_share": res["best_placement"]["last_frame_width_share"],
        }, ensure_ascii=False)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["out"]))
        print(f"[SHARE] 已写入建议落位空物体 {a['emit_empty']} @ {xy} "
              f"（朝向 {a['yaw_mode']}）→ {os.path.abspath(a['out'])}", flush=True)


main()
