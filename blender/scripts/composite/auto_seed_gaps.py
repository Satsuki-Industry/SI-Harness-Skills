"""
自动补点（Auto-Seeding）：分析覆盖缺口 → 在缺口内补点 → 重新跟踪筛选解算 → 验证。

设计依据（2026-09-23 实测）
--------------------------
1. "点放得准"不是决定因素：用用户手工 14 点的精确坐标程序放点，解算仅 0.6298 px，
   反不如自动探测的 0.4572 px。→ **补点只需落在有纹理的稳定区域，不需像素级精确。**
2. 但**目标区覆盖**必须够：标定步骤 世界对齐需要产品占位区附近有可靠跟踪点。
3. 用户经验：**语义显著的位置是补点的好地方**——地图四角、弹药箱棱角、桌沿交角等。

实现方式
--------
不自己实现角点检测，而是复用 Blender 内建的 `detect_features`
（Shi-Tomasi 类），但**用区域掩膜约束它的输出**：
  ① detect_features 在整帧撒点
  ② 只保留落在「稀疏缺口区」内的点，其余全部删除
     （MovieTrackingTracks 没有 remove()，只能选中后 bpy.ops.clip.delete_track）
  ③ 跟踪 → Pass1 长度筛 → 解算 → Pass3 误差筛 → 解算
  ④ 输出前后对比 + 新标注图

用法：
  blender --background <tracked.blend> \
    --python auto_seed_gaps.py -- \
    --outdir <目录> --frame 97 \
    --region 0.28,0.52,0.44,0.36 \
    --grid 6x4 [--auto-gaps] \
    [--sparse-radius 120] [--min-neighbors 2] \
    [--point-list "x1,y1;x2,y2"] \
    [--min-coverage 0.95] [--err-mult 2.0]
"""

import bpy
import sys
import os
import json
import math
import csv
import time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "clip_path"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clip_context
from mathutils import Matrix


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {
        "outdir": None, "frame": None, "region": None,
        "point_list": None, "grid": "6x4", "auto_gaps": False,
        "sparse_radius": 140, "min_neighbors": 2,
        "min_coverage": 0.95, "err_mult": 2.0, "err_ceiling": 30.0,
        "err_threshold": 1.0,
        "detect_threshold": 0.15, "detect_min_distance": 26,
        "max_new": 120, "target": None, "frame_image": None,
    }
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k:                      # 空串参数（如 --grid ""）直接跳过，避免错位
            i += 1
            continue
        if k == "--outdir": a["outdir"] = argv[i + 1]; i += 2
        elif k == "--frame": a["frame"] = int(argv[i + 1]); i += 2
        elif k == "--region": a["region"] = argv[i + 1]; i += 2
        elif k == "--point-list": a["point_list"] = argv[i + 1]; i += 2
        elif k == "--grid": a["grid"] = argv[i + 1]; i += 2
        elif k == "--auto-gaps": a["auto_gaps"] = True; i += 1
        elif k == "--sparse-radius": a["sparse_radius"] = float(argv[i + 1]); i += 2
        elif k == "--min-neighbors": a["min_neighbors"] = int(argv[i + 1]); i += 2
        elif k == "--min-coverage": a["min_coverage"] = float(argv[i + 1]); i += 2
        elif k == "--err-mult": a["err_mult"] = float(argv[i + 1]); i += 2
        elif k == "--err-threshold": a["err_threshold"] = float(argv[i + 1]); i += 2
        elif k == "--err-ceiling": a["err_ceiling"] = float(argv[i + 1]); i += 2
        elif k == "--detect-threshold": a["detect_threshold"] = float(argv[i + 1]); i += 2
        elif k == "--detect-min-distance": a["detect_min_distance"] = int(float(argv[i + 1])); i += 2
        elif k == "--max-new": a["max_new"] = int(argv[i + 1]); i += 2
        elif k == "--frame-image": a["frame_image"] = argv[i + 1]; i += 2
        elif k == "--target": a["target"] = argv[i + 1]; i += 2
        else: i += 1
    if not a["outdir"]:
        print("ARGS_ERROR: --outdir required"); sys.exit(2)
    return a


def log(m):
    print(f"[SEED] {m}", flush=True)


# ---------------------------------------------------------------- 区域工具

def parse_region(s):
    if not s:
        return None
    x, y, w, h = [float(v) for v in s.split(",")]
    return (x, y, w, h)


def inside_norm(region, nx, ny):
    if region is None:
        return True
    x, y, w, h = region
    return x <= nx <= x + w and y <= ny <= y + h


def track_px(track, frame, W, H):
    """轨迹在指定帧的像素坐标；取最近的 marker。"""
    if not track.markers:
        return None
    m = min(track.markers, key=lambda mk: abs(int(mk.frame) - frame))
    return (m.co.x * W, (1.0 - m.co.y) * H, int(m.frame))


def build_image_sampler(frame_image, W, H):
    """返回 (x,y)->(r,g,b) 采样函数，用于局部纹理强度评估。"""
    if not frame_image or not os.path.exists(frame_image):
        return None, None
    img = bpy.data.images.load(os.path.abspath(frame_image))
    try:
        img.colorspace_settings.name = "sRGB"
    except Exception:
        pass
    px = list(img.pixels)
    sw, sh = img.size

    def sample(x, y):
        sx = max(0, min(sw - 1, int(x)))
        sy = max(0, min(sh - 1, int(y)))
        i = (sy * sw + sx) * 4
        return px[i], px[i + 1], px[i + 2]

    return sample, (sw, sh)


def local_texture_strength(sample, x, y, rad=6):
    """局部梯度能量：角落/棱边的响应高，平滑区响应低。"""
    s = 0.0
    for dx, dy in ((-rad, 0), (rad, 0), (0, -rad), (0, rad)):
        r1, g1, b1 = sample(x, y)
        r2, g2, b2 = sample(x + dx, y + dy)
        s += abs(r2 - r1) + abs(g2 - g1) + abs(b2 - b1)
    return s


# ---------------------------------------------------------------- 主流程

def main():
    t0 = time.time()
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)
    region = parse_region(a["region"])

    if not bpy.data.movieclips:
        log("ERROR: blend 里没有 MovieClip"); sys.exit(3)
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    tsets = clip.tracking.settings
    W, H = clip.size
    fmin = clip.frame_start
    fmax = clip.frame_start + clip.frame_duration - 1

    frame = a["frame"] or fmax
    if frame < fmin or frame > fmax:
        log(f"锚点帧 {frame} 越界（clip 有效范围 {fmin}-{fmax}）→ 夹到范围内")
        frame = max(fmin, min(frame, fmax))

    report = {"clip": clip.name, "size": [W, H], "anchor_frame": frame,
              "frame_range": [fmin, fmax], "region": list(region) if region else None,
              "args": a, "steps": []}

    def step(name, **kv):
        report["steps"].append({"step": name, "t": round(time.time() - t0, 2), **kv})
        log(f"{name}: {kv}")

    # ---- 解算设置（固定焦距，与主流程一致）----
    tsets.refine_intrinsics_focal_length = False
    tsets.refine_intrinsics_principal_point = False
    tsets.refine_intrinsics_radial_distortion = False
    tsets.default_motion_model = "LocRotScale"
    tsets.default_correlation_min = 0.75

    ctx = clip_context.acquire(clip)
    if ctx is None:
        log("ERROR: 无法建立 CLIP_EDITOR 上下文"); sys.exit(4)
    sp = ctx["space_data"]
    sp.clip_user.frame_current = frame

    def call(op, **kw):
        try:
            with bpy.context.temp_override(**ctx):
                op(**kw)
            return None
        except Exception as e:
            return f"{type(e).__name__}: {e}"

    def stats():
        tr = list(obj.tracks)
        if not tr:
            return {"n": 0}
        lens = sorted(len(t.markers) for t in tr)
        errs = sorted(float(t.average_error) for t in tr)
        return {"n": len(tr), "min_len": lens[0], "median_len": lens[len(lens) // 2],
                "max_len": lens[-1], "median_err": round(errs[len(errs) // 2], 4),
                "max_err": round(errs[-1], 4)}

    def delete_tracks(tracks):
        # ⚠️ 必须按**名字**选中后再删。
        # 实测教训（diag_append.py）：调用 detect_features 之后，
        # obj.tracks 里的 Python 对象会整体重新分配，之前用 id(t) 抓的引用
        # 全部失效（实测 baseline ids still present: 0/491），
        # 导致"选中 0 条 → delete_track 返回 FINISHED 但什么都没删"。
        # 轨迹名（Track.001 ...）是稳定的，用它做标识。
        names = set(t.name for t in tracks)
        if not names:
            return 0
        for t in obj.tracks:
            t.select = t.name in names
        n_sel = sum(1 for t in obj.tracks if t.select)
        e = call(bpy.ops.clip.delete_track)
        if e:
            log(f"delete_track 失败: {e}")
        return n_sel

    def solve():
        for t in obj.tracks:
            t.select = True
        call(bpy.ops.clip.solve_camera)
        r = obj.reconstruction
        return {"is_valid": bool(r.is_valid),
                "err_px": round(float(r.average_error), 4),
                "cameras": len(r.cameras),
                "focal_mm": round(float(clip.tracking.camera.focal_length), 3)}

    try:
        # ================= 阶段 A：现状评估 =================
        before = stats()
        solve_before = solve()
        step("A_baseline", tracks=before, solve=solve_before)

        need = max(2, int(round((fmax - fmin + 1) * a["min_coverage"])))
        full = [t for t in obj.tracks if len(t.markers) >= need]

        # 目标区覆盖
        def coverage(track_list):
            if region is None:
                return None
            inside = []
            for t in track_list:
                p = track_px(t, frame, W, H)
                if p and inside_norm(region, p[0] / W, p[1] / H):
                    inside.append((t, p))
            return inside

        inside_before = coverage(full) or []
        step("A_coverage", n_full=len(full), n_inside=len(inside_before),
             need_frames=need)

        # ================= 阶段 B：确定补点位置 =================
        WIP = clip.frame_start  # 占位，避免 lint 抱怨
        candidates = []

        # B1. 显式点表（语义指定，优先级最高）
        #     用户经验：地图四角、弹药箱一角、桌沿交角这类语义显著处是最好的补点位置
        if a["point_list"]:
            for pair in a["point_list"].split(";"):
                pair = pair.strip()
                if not pair:
                    continue
                xs, ys = pair.split(",")
                px, py = float(xs), float(ys)
                candidates.append({"px": [px, py], "source": "explicit"})
            step("B1_explicit", n=len(candidates))

        # B2. 网格铺点（把目标区分成 N×M 格，格心补点）
        if a["grid"] and a["grid"].strip():
            cols, rows = [int(v) for v in a["grid"].lower().split("x")]
            gx0, gy0, gw, gh = region or (0.0, 0.0, 1.0, 1.0)
            for ci in range(cols):
                for ri in range(rows):
                    nx = gx0 + gw * (ci + 0.5) / cols
                    ny = gy0 + gh * (ri + 0.5) / rows
                    # 已有全程轨迹附近就不重复铺
                    px, py = nx * W, ny * H
                    near = any(math.dist((px, py), p[:2]) < a["sparse_radius"] * 0.5
                               for _, p in inside_before)
                    if not near:
                        candidates.append({"px": [px, py], "source": "grid"})
            step("B2_grid", grid=a["grid"], n=len(candidates))

        # B3. 稀疏区自动补点（用纹理强度筛选，避开平滑/无特征区）
        if a["auto_gaps"]:
            sample, _ = build_image_sampler(a.get("frame_image"), W, H)
            gx0, gy0, gw, gh = region or (0.0, 0.0, 1.0, 1.0)
            # 在目标区上按 120px 步长扫，找局部邻域内轨迹少、纹理强的位置
            step_size = 120
            added = 0
            for py in range(int(gy0 * H), int((gy0 + gh) * H), step_size):
                for px in range(int(gx0 * W), int((gx0 + gw) * W), step_size):
                    nb = sum(1 for _, p in inside_before
                             if math.dist((px, py), p[:2]) < a["sparse_radius"])
                    if nb >= a["min_neighbors"]:
                        continue
                    if sample:
                        strength = local_texture_strength(sample, px, py)
                        if strength < 0.06:      # 太平滑，跟踪不住
                            continue
                    candidates.append({"px": [px, py], "source": "gap",
                                       "neighbors": nb})
                    added += 1
            step("B3_auto_gaps", added=added, total=len(candidates))

        # 去重 + 限量
        dedup = []
        for c in candidates:
            if any(math.dist(c["px"], d["px"]) < 20 for d in dedup):
                continue
            dedup.append(c)
        dedup = dedup[:a["max_new"]]
        report["candidates"] = dedup
        step("B4_final_candidates", n=len(dedup),
             sources={s: sum(1 for c in dedup if c["source"] == s)
                      for s in set(c["source"] for c in dedup)})

        if not dedup:
            report["result"] = "no_candidates"
            write_json(outdir, report)
            log("没有候选补点位置，退出"); sys.exit(0)

        # ================= 阶段 C：放点 + 区域掩膜 =================
        # ⚠️ 关键：**追加，不是重建**
        # 实测教训（2026-09-23）：把已解好的 491 条轨迹当候选池重做一遍，
        # Pass3 的阈值按"新池子中位误差"算，会把原来那些好点一起削掉
        # → 解算 0.69 → 0.78 px，目标区覆盖 32 → 12。补点必须**增量**进行。
        baseline_tracks = list(obj.tracks)
        # 用名字做标识（id() 在 detect_features 后会失效，见 delete_tracks 注释）
        baseline_names = set(t.name for t in baseline_tracks)
        step("C0_append_mode", baseline=len(baseline_tracks))

        before_n = len(obj.tracks)
        e = call(bpy.ops.clip.detect_features, placement="FRAME", margin=8,
                 threshold=a["detect_threshold"],
                 min_distance=a["detect_min_distance"])
        new_all = [t for t in obj.tracks if t.name not in baseline_names]
        step("C1_detect", op_error=e, added=len(new_all),
             baseline_still=sum(1 for t in obj.tracks if t.name in baseline_names))

        # 保留：离任一候选点足够近的（只处理新点，基线轨迹不动）
        keep, drop = [], []
        for t in new_all:
            p = track_px(t, frame, W, H)
            if p is None:
                drop.append(t); continue
            dmin = min(math.dist(p[:2], c["px"]) for c in dedup)
            (keep if dmin <= 45 else drop).append(t)
        dropped = delete_tracks(drop)
        step("C2_mask", kept=len(keep), dropped=dropped, deleted=dropped,
             remaining=len(obj.tracks))

        if len(obj.tracks) < 8:
            report["result"] = "too_few_tracks_after_mask"
            write_json(outdir, report)
            log("掩膜后轨迹不足 8 条，退出"); sys.exit(5)

        # ================= 阶段 D：只跟踪新点 =================
        # 原有轨迹保持不动（已解算好）；只对新加入的做跟踪
        new_names = set(t.name for t in keep)
        for t in obj.tracks:
            t.select = t.name in new_names
        e_f = call(bpy.ops.clip.track_markers, backwards=False, sequence=True)
        e_b = call(bpy.ops.clip.track_markers, backwards=True, sequence=True)
        step("D_track_new_only", fwd=e_f, bwd=e_b, after=stats())

        # ================= 阶段 E：隔离评估新点 + 并入 + 回滚保护 =================
        # ⚠️ 实测教训（sparse 基线，2026-09-23）：
        #   直接把新点追加进已解算的池子，会把解算从 0.4659 px 拉到 **20.25 px**。
        #   原因：新点质量未知，一旦混入就污染了解算，而它们的 average_error
        #   又只能在"被污染的解算"里读出——形成死循环。
        #   正确做法：**先隔离评估**（只留新点解算，得到它们自己的误差），
        #   把确实好的并进来，并在最终误差反而变差时**回滚到基线**。

        # 先把基线存一份（回滚用）
        baseline_backup = {}
        for t in obj.tracks:
            if t.name in baseline_names:
                baseline_backup[t.name] = [int(m.frame) for m in t.markers]

        short = [t for t in obj.tracks
                 if t.name in new_names and len(t.markers) < need]
        n_short = delete_tracks(short)
        step("E1_drop_short_new_only", need_frames=need, dropped=n_short,
             after=stats())

        survivors = [t.name for t in obj.tracks if t.name in new_names]
        step("E2_survivors", n=len(survivors))
        if not survivors:
            report["result"] = "no_surviving_seed_points"
            report["baseline"] = {"solve": solve_before}
            write_json(outdir, report)
            log("没有跟满全程的新点，回滚到基线（不做任何改动）")
            sys.exit(0)

        # --- 隔离评估：只选新点解算 ---
        for t in obj.tracks:
            t.select = t.name in new_names
        call(bpy.ops.clip.solve_camera)
        r_iso = obj.reconstruction
        iso_errors = {t.name: float(t.average_error) for t in obj.tracks
                      if t.name in new_names}
        iso_solve = {"is_valid": bool(r_iso.is_valid),
                     "err_px": round(float(r_iso.average_error), 4),
                     "cameras": len(r_iso.cameras)}
        step("E3_isolated_solve_new_only", **iso_solve)

        # 新点内部相对阈值（中位 × 倍数，上限兜底）
        iso_vals = sorted(iso_errors.values())
        iso_med = iso_vals[len(iso_vals) // 2] if iso_vals else 0.0
        iso_cut = min(max(a["err_threshold"], iso_med * a["err_mult"]),
                      a["err_ceiling"])
        bad = [t for t in obj.tracks
               if t.name in new_names and iso_errors.get(t.name, 1e9) > iso_cut]
        n_bad = delete_tracks(bad)
        good_new = [t.name for t in obj.tracks if t.name in new_names]
        step("E4_isolated_filter", iso_med=round(iso_med, 4),
             cut_px=round(iso_cut, 4), dropped=n_bad, kept=len(good_new))

        if not good_new:
            report["result"] = "all_seed_points_rejected_by_isolated_solve"
            report["isolated_solve"] = iso_solve
            write_json(outdir, report)
            log("隔离评估后无合格新点，回滚到基线")
            sys.exit(0)

        # --- 并入全部轨迹，正式解算 ---
        solve2 = solve()
        step("E5_solve_combined", **solve2)

        full2 = [t for t in obj.tracks if len(t.markers) >= need]
        inside_after = coverage(full2) or []
        step("E6_coverage_after", n_full=len(full2), n_inside=len(inside_after))

        # --- 回滚保护：误差反而变差就放弃补点 ---
        base_err = solve_before.get("err_px", 1e9)
        new_err = solve2.get("err_px", 1e9)
        rolled_back = False
        if new_err > base_err * 1.05:      # 允许 5% 波动
            rolled_back = True
            step("E7_rollback", reason=f"补点后误差变差 {base_err} -> {new_err}",
                 kept_new=len(good_new))
            # 删掉所有新点，恢复基线
            delete_tracks([t for t in obj.tracks if t.name in new_names])
            solve_final = solve()
            step("E8_solve_after_rollback", **solve_final)
            full_final = [t for t in obj.tracks if len(t.markers) >= need]
            inside_final = coverage(full_final) or []
        else:
            solve_final = solve2
            inside_final = inside_after
            step("E7_accept", delta=round(new_err - base_err, 4))

        # ================= 阶段 F：前后对比 =================
        report["result"] = {
            "rolled_back": rolled_back,
            "before": {"tracks": before, "solve": solve_before,
                       "n_inside_region": len(inside_before)},
            "after": {"tracks": stats(), "solve": solve_final,
                      "n_inside_region": len(inside_final)},
            "isolated_solve_of_new_points": iso_solve,
            "new_points_kept": len(good_new) if not rolled_back else 0,
        }
        step("F_summary", rolled_back=rolled_back,
             before_err=solve_before.get("err_px"),
             after_err=solve_final.get("err_px"),
             before_inside=len(inside_before), after_inside=len(inside_final))

        # 导出相机路径
        path = []
        for cf in obj.reconstruction.cameras:
            M = Matrix(cf.matrix)
            loc = M.to_translation(); rot = M.to_euler("XYZ")
            path.append({"frame": int(cf.frame),
                         "loc_x": round(loc.x, 6), "loc_y": round(loc.y, 6),
                         "loc_z": round(loc.z, 6),
                         "rot_x_deg": round(math.degrees(rot.x), 6),
                         "rot_y_deg": round(math.degrees(rot.y), 6),
                         "rot_z_deg": round(math.degrees(rot.z), 6),
                         "reproj_error_px": round(float(cf.average_error), 6)})
        if path:
            p = os.path.join(outdir, "autoseed_camera_path.csv")
            with open(p, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(path[0].keys()))
                w.writeheader(); w.writerows(path)
            report["camera_path_csv"] = p

        blend_out = os.path.join(outdir, "autoseed_tracked.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_out)
        report["blend"] = blend_out
        report["ok"] = True

    finally:
        clip_context.release(ctx)

    write_json(outdir, report)
    log(f"DONE -> {outdir}")


def write_json(outdir, report):
    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (str, int, float, bool)) or o is None:
            return o
        return str(o)
    with open(os.path.join(outdir, "autoseed_report.json"), "w", encoding="utf-8") as f:
        json.dump(clean(report), f, ensure_ascii=False, indent=2)


main()
