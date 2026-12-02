"""
track3.py —— 相机跟踪 v3（本项目适配版，基于 blender/scripts/composite/track_camera2.py）

为什么需要 v3（对 VID_20260127_183127.mp4 的实测结论）
------------------------------------------------------
素材：1920x1080 / 30 fps / 627 帧的**手机手持实拍**（小米，Android 14）。
镜头运动：广角拍广场 + 白色建筑 → 大幅俯拍地面（中段几乎全是混凝土）→ 抬回广角。
与 skill 原素材（AI 生成的推进镜头）的关键差异：**画面内容大改**，
末帧可见的内容只覆盖约 187 帧，因此 skill 的“末帧单锚点 + 只向后跟”必然失败
（实测 run A：110 点全部 max_len=187，pass1 后无点可用，解算直接报
 "At least 8 common tracks on both keyframes"）。

对 v1(v2) 的修改
----------------
1. **修复 delete_tracks**：原版用 `id(t) in ids` 设置 select。
   bpy 集合元素每次访问都重建包装对象、地址被复用，实测 `id()` 匹配到 **78/78** 条
   （等于全选或乱选），delete_track 静默失效（报告 dropped=68，实际轨迹数仍 189）。
   改为**按轨迹名**匹配后实测删除 10 条 → 精确生效（VERDICT=DELETE_OK）。
2. **暴露跟踪器参数**：pattern / search / correlation_min / motion_model / frames_limit。
   原版写死 pattern=21、search=71、LocRotScale、corr_min=0.75。
   本素材中段是**大倾角俯拍平面**，帧间图像运动接近单应（含强透视），
   LocRotScale（相似变换）跟不上 → 需要能切 Affine / Perspective。
3. **密集多锚点播种 + 每锚点配额**：锚点铺满整段，保证相邻段有重叠、解算能连成一条链。
4. **--probe 模式**：在整段上扫描“每帧能检测到多少特征”，用来定位特征荒漠区。
5. **逐帧相机覆盖报告**：解算后统计哪些帧有相机、缺口在哪（原版只报 n_cameras）。

用法：
  blender --background --python track3.py -- \
      --video <mp4> --outdir <目录> [--probe] [...]


> 🔴 本脚本**新建场景**，**不要加 `--factory-startup`**：直接不传文件启动即可 ——
> 不传工程文件时会读取当前用户的 `startup.blend`，其物体和设置须按当前任务核对，
> 不能把旧机器的空场景与11项设置对照当作当前基线。需要清空物体时可用
> `bpy.ops.wm.read_homefile(use_empty=True)`（**保留用户设置**），
> **不要**用 `read_factory_settings()`（会连偏好一起推回出厂）。
"""

import bpy
import sys
import os
import json
import csv
import math
import time
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# clip_context 与本脚本同目录（安装到 skill 后也是）；再兜底到宿主 skill 目录。
for _p in (os.path.dirname(os.path.abspath(__file__)),
           os.path.expanduser(r"<生效库>/blender/scripts/composite")):
    if os.path.exists(os.path.join(_p, "clip_context.py")):
        sys.path.insert(0, _p)
        break
import clip_context


# ---------------------------------------------------------------- 参数

def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {
        "video": None, "outdir": None, "fps": None, "tag": "v3",
        # 播种
        "anchor_step": 40,        # 锚点间隔（帧）；0 = 用 --anchors
        "anchors": 0,             # 指定锚点个数（0 = 用 anchor_step）
        "per_anchor": 60,         # 每个锚点保留多少个点（0 = 不限）
        "anchor_margin": 1,       # 锚点离首尾至少留几帧
        # 检测
        "detect_threshold": 0.2, "detect_min_distance": 25, "detect_margin": 8,
        # 跟踪器
        "pattern_size": 21, "search_size": 71, "corr_min": 0.75,
        "motion_model": "LocRotScale", "frames_limit": 0,
        # ★ Blender 默认 pattern_match='KEYFRAME'：模板固定在建点那一帧，
        #   视角一变相关系数就掉、轨迹立刻断。大角度俯仰的手持镜头应改
        #   'PREV_FRAME'（逐帧匹配）。注意枚举名是 PREV_FRAME，不是 PREVIOUS_FRAME。
        "pattern_match": "PREV_FRAME", "normalize": True,
        # 筛选
        "min_len": 0,             # 跟踪后丢弃短于该帧数的轨迹（0=不丢）
        "clean": True,            # 解算一遍后是否 clean_tracks
        "err_threshold": 1.0, "err_mult": 2.0, "err_ceiling": 30.0,
        # 解算
        "focal_mm": None, "focal_mode": "fixed", "auto_distortion": False,
        "keyframe_selection": None,   # None=不改；True/False=显式设置
        # 其他
        "probe": False, "probe_step": 20,
        "probe_thresholds": "0.1,0.2,0.3",
    }
    i = 0
    while i < len(argv):
        k, v = argv[i], (argv[i + 1] if i + 1 < len(argv) else None)
        if k == "--video": a["video"] = v; i += 2
        elif k == "--outdir": a["outdir"] = v; i += 2
        elif k == "--fps": a["fps"] = float(v); i += 2
        elif k == "--tag": a["tag"] = v; i += 2
        elif k == "--anchor-step": a["anchor_step"] = int(float(v)); i += 2
        elif k == "--anchors": a["anchors"] = int(float(v)); i += 2
        elif k == "--per-anchor": a["per_anchor"] = int(float(v)); i += 2
        elif k == "--anchor-margin": a["anchor_margin"] = int(float(v)); i += 2
        elif k == "--detect-threshold": a["detect_threshold"] = float(v); i += 2
        elif k == "--detect-min-distance": a["detect_min_distance"] = int(float(v)); i += 2
        elif k == "--detect-margin": a["detect_margin"] = int(float(v)); i += 2
        elif k == "--pattern-size": a["pattern_size"] = int(float(v)); i += 2
        elif k == "--search-size": a["search_size"] = int(float(v)); i += 2
        elif k == "--corr-min": a["corr_min"] = float(v); i += 2
        elif k == "--motion-model": a["motion_model"] = v; i += 2
        elif k == "--pattern-match": a["pattern_match"] = v; i += 2
        elif k == "--no-normalize": a["normalize"] = False; i += 1
        elif k == "--frames-limit": a["frames_limit"] = int(float(v)); i += 2
        elif k == "--min-len": a["min_len"] = int(float(v)); i += 2
        elif k == "--no-clean": a["clean"] = False; i += 1
        elif k == "--err-threshold": a["err_threshold"] = float(v); i += 2
        elif k == "--err-mult": a["err_mult"] = float(v); i += 2
        elif k == "--err-ceiling": a["err_ceiling"] = float(v); i += 2
        elif k == "--focal-mm": a["focal_mm"] = float(v); i += 2
        elif k == "--focal-mode": a["focal_mode"] = v; i += 2
        elif k == "--auto-distortion": a["auto_distortion"] = True; i += 1
        elif k == "--keyframe-selection": a["keyframe_selection"] = (v == "1"); i += 2
        elif k == "--probe": a["probe"] = True; i += 1
        elif k == "--probe-step": a["probe_step"] = int(float(v)); i += 2
        elif k == "--probe-thresholds": a["probe_thresholds"] = v; i += 2
        else: i += 1
    if not a["video"] or not a["outdir"]:
        print("ARGS_ERROR: --video / --outdir required"); sys.exit(2)
    return a


def log(m):
    print(f"[T3] {m}", flush=True)


# ---------------------------------------------------------------- 轨迹操作
# ★ 关键修复：一律按【轨迹名】选中，绝不用 id()

def select_by_names(camera_obj, names):
    names = set(names)
    n = 0
    for t in camera_obj.tracks:
        sel = t.name in names
        t.select = sel
        if sel:
            n += 1
    return n


def delete_tracks(camera_obj, tracks, ctx):
    """按名字选中后删除；返回真正删掉的条数（并与预期核对）。"""
    names = [t.name for t in tracks]
    if not names:
        return 0
    before = len(camera_obj.tracks)
    n_sel = select_by_names(camera_obj, names)
    try:
        with bpy.context.temp_override(**ctx):
            bpy.ops.clip.delete_track()
    except Exception as e:
        log(f"delete_track FAILED: {e}")
        return 0
    after = len(camera_obj.tracks)
    deleted = before - after
    if deleted != n_sel:
        log(f"delete_tracks MISMATCH: selected={n_sel} deleted={deleted} "
            f"(before={before} after={after})")
    return deleted


def track_stats(camera_obj):
    tr = list(camera_obj.tracks)
    if not tr:
        return {"n": 0}
    lens = sorted(len(t.markers) for t in tr)
    errs = sorted(float(t.average_error) for t in tr)
    return {
        "n": len(tr),
        "min_len": lens[0], "median_len": lens[len(lens) // 2], "max_len": lens[-1],
        "median_err": round(errs[len(errs) // 2], 4), "max_err": round(errs[-1], 4),
    }


def frame_coverage(camera_obj, fstart, fend):
    """解算后逐帧统计：该帧有几台相机 / 有几条轨迹有 marker。"""
    cams = {}
    for cf in camera_obj.reconstruction.cameras:
        cams[int(cf.frame)] = float(cf.average_error)
    mk = {}
    for t in camera_obj.tracks:
        for m in t.markers:
            f = int(m.frame)
            mk[f] = mk.get(f, 0) + 1
    missing = [f for f in range(fstart, fend + 1) if f not in cams]
    # 连续缺口分段
    gaps = []
    if missing:
        s = p = missing[0]
        for f in missing[1:]:
            if f == p + 1:
                p = f
            else:
                gaps.append([s, p]); s = p = f
        gaps.append([s, p])
    vals = sorted(mk.get(f, 0) for f in range(fstart, fend + 1))
    return {
        "n_cameras": len(cams),
        "n_frames": fend - fstart + 1,
        "coverage": round(len(cams) / float(fend - fstart + 1), 4),
        "missing_gaps": sorted(gaps, key=lambda g: -(g[1] - g[0]))[:12],
        "n_gaps": len(gaps),
        "markers_per_frame_min": vals[0] if vals else 0,
        "markers_per_frame_median": vals[len(vals) // 2] if vals else 0,
        "markers_per_frame_max": vals[-1] if vals else 0,
    }


def write_json(outdir, tag, report):
    os.makedirs(outdir, exist_ok=True)
    p = os.path.join(outdir, f"{tag}_report.json")

    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (str, int, float, bool)) or o is None:
            return o
        return str(o)

    with open(p, "w", encoding="utf-8") as f:
        json.dump(clean(report), f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- 主流程

def main():
    a = parse_args()
    t0 = time.time()
    video = os.path.abspath(a["video"])
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)
    tag = a["tag"]

    report = {"video": video, "blender": bpy.app.version_string,
              "args": a, "steps": [], "ok": False}

    def step(name, **kv):
        report["steps"].append({"step": name, "t": round(time.time() - t0, 2), **kv})
        log(f"{name}: {kv}")

    scene = bpy.context.scene
    clip = bpy.data.movieclips.load(video)
    clip.filepath = video
    camera_obj = clip.tracking.objects.active
    tsets = clip.tracking.settings

    fps = a["fps"] or clip.fps or 24.0
    scene.render.fps = int(round(fps)); scene.render.fps_base = 1.0
    frame_start = clip.frame_start
    frame_end = clip.frame_start + clip.frame_duration - 1
    span = frame_end - frame_start + 1

    # ★★ 关键修复：求解器按**场景帧范围**工作。--factory-startup 的场景默认是 1..250，
    #    不设的话解算被硬截断在 250 帧（实测 n_cameras 恰好 = 250，且换任何跟踪参数都不变）。
    #    原版 track_camera2.py 也没设这一项。
    scene.frame_start = frame_start
    scene.frame_end = frame_end
    report["clip"] = {"size": list(clip.size), "fps": clip.fps,
                      "frame_start": frame_start, "frame_duration": clip.frame_duration,
                      "colorspace": clip.colorspace_settings.name}
    report["frame_range"] = [frame_start, frame_end]
    step("load_clip", **report["clip"])
    step("frame_range", start=frame_start, end=frame_end, span=span, fps=scene.render.fps)

    # ---- 跟踪器设置 ----
    tsets.default_pattern_size = a["pattern_size"]
    tsets.default_search_size = a["search_size"]
    tsets.default_motion_model = a["motion_model"]
    tsets.default_correlation_min = a["corr_min"]
    tsets.default_frames_limit = a["frames_limit"]
    tsets.use_default_brute = True
    tsets.default_pattern_match = a["pattern_match"]
    tsets.use_default_normalization = bool(a["normalize"])
    tsets.refine_intrinsics_focal_length = (a["focal_mode"] == "refine")
    tsets.refine_intrinsics_principal_point = bool(a["auto_distortion"])
    tsets.refine_intrinsics_radial_distortion = bool(a["auto_distortion"])
    tsets.refine_intrinsics_tangential_distortion = False
    tsets.use_tripod_solver = False
    if a["focal_mm"]:
        clip.tracking.camera.focal_length = a["focal_mm"]
    if a["keyframe_selection"] is not None:
        try:
            tsets.use_keyframe_selection = a["keyframe_selection"]
        except Exception as e:
            log(f"use_keyframe_selection set failed: {e}")
    step("settings", pattern=a["pattern_size"], search=a["search_size"],
         motion_model=a["motion_model"], corr_min=a["corr_min"],
         pattern_match=a["pattern_match"], normalize=a["normalize"],
         refine_focal=(a["focal_mode"] == "refine"), focal_init=a["focal_mm"],
         keyframe_selection=getattr(tsets, "use_keyframe_selection", None))

    ctx = clip_context.acquire(clip)
    if ctx is None:
        report["error"] = "cannot build CLIP_EDITOR context"
        write_json(outdir, tag, report); sys.exit(6)

    def call(op, **kw):
        try:
            with bpy.context.temp_override(**ctx):
                op(**kw)
            return None
        except Exception as e:
            return f"{type(e).__name__}: {e}"

    def goto(f):
        ctx["space_data"].clip_user.frame_current = f
        try:
            scene.frame_set(f)
        except Exception:
            pass

    try:
        # ==================== probe 模式 ====================
        if a["probe"]:
            thresholds = [float(x) for x in a["probe_thresholds"].split(",") if x.strip()]
            probe = []
            for th in thresholds:
                rows = []
                for f in range(frame_start, frame_end + 1, a["probe_step"]):
                    goto(f)
                    before = len(camera_obj.tracks)
                    err = call(bpy.ops.clip.detect_features, placement="FRAME",
                               margin=a["detect_margin"], threshold=th,
                               min_distance=a["detect_min_distance"])
                    new = list(camera_obj.tracks)[before:]
                    rows.append({"frame": f, "n": len(new), "err": err})
                    if new:
                        delete_tracks(camera_obj, new, ctx)
                    if len(camera_obj.tracks) != before:
                        log(f"probe cleanup leak: {before} -> {len(camera_obj.tracks)}")
                counts = [r["n"] for r in rows]
                zero = [r["frame"] for r in rows if r["n"] == 0]
                probe.append({
                    "threshold": th,
                    "total_detected": sum(counts),
                    "min": min(counts) if counts else 0,
                    "median": sorted(counts)[len(counts) // 2] if counts else 0,
                    "max": max(counts) if counts else 0,
                    "zero_frames": zero,
                    "rows": rows,
                })
                step(f"probe_th{th}", total=sum(counts),
                     median=sorted(counts)[len(counts) // 2] if counts else 0,
                     zero_count=len(zero), zero_frames=zero[:20])
            report["probe"] = probe
            report["ok"] = True
            report["elapsed_s"] = round(time.time() - t0, 2)
            write_json(outdir, tag, report)
            print(f"[T3] REPORT {os.path.join(outdir, tag + '_report.json')}")
            return

        # ==================== 播种计划 ====================
        lo = frame_start + a["anchor_margin"]
        hi = frame_end - a["anchor_margin"]
        if a["anchors"] and a["anchors"] > 1:
            anchors = sorted({int(round(lo + (hi - lo) * i / (a["anchors"] - 1)))
                              for i in range(a["anchors"])})
        else:
            stepf = max(1, a["anchor_step"])
            anchors = list(range(lo, hi + 1, stepf))
            if anchors and anchors[-1] != hi:
                anchors.append(hi)
        step("seed_plan", n_anchors=len(anchors), anchors=anchors)

        # ==================== Pass 0：密集播种 + 跟踪 ====================
        for idx, anc in enumerate(anchors):
            goto(anc)
            before = len(camera_obj.tracks)
            err = call(bpy.ops.clip.detect_features, placement="FRAME",
                       margin=a["detect_margin"], threshold=a["detect_threshold"],
                       min_distance=a["detect_min_distance"])
            new = list(camera_obj.tracks)[before:]

            if a["per_anchor"] and len(new) > a["per_anchor"]:
                new.sort(key=lambda t: float(t.weight), reverse=True)
                drop = new[a["per_anchor"]:]
                delete_tracks(camera_obj, drop, ctx)
                new = new[:a["per_anchor"]]

            select_by_names(camera_obj, [t.name for t in new])

            e_f = e_b = None
            if anc < frame_end:
                e_f = call(bpy.ops.clip.track_markers, backwards=False, sequence=True)
            if anc > frame_start:
                e_b = call(bpy.ops.clip.track_markers, backwards=True, sequence=True)
            if idx % 4 == 0 or idx == len(anchors) - 1:
                step(f"seed_{idx}", anchor=anc, added=len(new),
                     total=len(camera_obj.tracks), detect_error=err, fwd=e_f, bwd=e_b)

        step("pass0_done", **track_stats(camera_obj))

        # ==================== Pass 1：可选丢短轨迹 ====================
        if a["min_len"] > 0:
            short = [t for t in camera_obj.tracks if len(t.markers) < a["min_len"]]
            dropped = delete_tracks(camera_obj, short, ctx)
            step("pass1_drop_short", need=a["min_len"], dropped=dropped,
                 after=track_stats(camera_obj))

        if len(camera_obj.tracks) < 8:
            report["error"] = f"only {len(camera_obj.tracks)} tracks"
            report["elapsed_s"] = round(time.time() - t0, 2)
            write_json(outdir, tag, report); sys.exit(5)

        # ==================== Pass 2：第一遍解算 ====================
        for t in camera_obj.tracks:
            t.select = True
        err = call(bpy.ops.clip.solve_camera)
        recon = camera_obj.reconstruction
        cov1 = frame_coverage(camera_obj, frame_start, frame_end)
        step("pass2_solve1", error=err, valid=bool(recon.is_valid),
             err_px=round(float(recon.average_error), 4), **cov1)

        # ==================== Pass 3：clean_tracks ====================
        if a["clean"]:
            errs = sorted(float(t.average_error) for t in camera_obj.tracks)
            med = errs[len(errs) // 2] if errs else 0.0
            rel_cut = min(max(a["err_threshold"], med * a["err_mult"]), a["err_ceiling"])
            cb = call(bpy.ops.clip.clean_tracks, frames=a["min_len"] or 1,
                      error=rel_cut, action="DELETE_TRACK")
            step("pass3a_clean_tracks", op_error=cb, median_err=round(med, 4),
                 cut_px=round(rel_cut, 4), after=track_stats(camera_obj))
            if len(camera_obj.tracks) < 8:
                report["error"] = "too few tracks after clean"
                report["elapsed_s"] = round(time.time() - t0, 2)
                write_json(outdir, tag, report); sys.exit(5)

        # ==================== Pass 4：第二遍解算 ====================
        for t in camera_obj.tracks:
            t.select = True
        err = call(bpy.ops.clip.solve_camera)
        recon = camera_obj.reconstruction
        cam = clip.tracking.camera
        cov2 = frame_coverage(camera_obj, frame_start, frame_end)
        solve = {
            "is_valid": bool(recon.is_valid),
            "average_error_px": round(float(recon.average_error), 4),
            "n_cameras": len(recon.cameras),
            "focal_length_mm": round(float(cam.focal_length), 3),
            "focal_length_px": round(float(cam.focal_length_pixels), 2),
            "sensor_width": float(cam.sensor_width),
            "principal_point_px": [round(v, 3) for v in cam.principal_point_pixels],
            "k1": round(float(cam.k1), 6), "k2": round(float(cam.k2), 6),
            "k3": round(float(cam.k3), 6),
        }
        report["solve"] = solve
        report["coverage"] = cov2
        step("pass4_solve2", error=err, **solve)
        step("coverage", **cov2)

        # ---- 相机路径 CSV ----
        path = []
        for cf in recon.cameras:
            M = Matrix(cf.matrix)
            loc = M.to_translation(); rot = M.to_euler("XYZ")
            path.append({
                "frame": int(cf.frame),
                "loc_x": round(loc.x, 6), "loc_y": round(loc.y, 6), "loc_z": round(loc.z, 6),
                "rot_x_deg": round(math.degrees(rot.x), 6),
                "rot_y_deg": round(math.degrees(rot.y), 6),
                "rot_z_deg": round(math.degrees(rot.z), 6),
                "reproj_error_px": round(float(cf.average_error), 6),
            })
        csv_path = os.path.join(outdir, f"{tag}_camera_path.csv")
        if path:
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(path[0].keys()))
                w.writeheader(); w.writerows(path)
        report["camera_path_csv"] = csv_path if path else None

        if path:
            xs = [r["loc_x"] for r in path]; ys = [r["loc_y"] for r in path]
            zs = [r["loc_z"] for r in path]
            spanv = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
            report["motion"] = {"n_frames": len(path), "loc_span": round(spanv, 6),
                                "type": "static" if spanv < 1e-4 else "moving"}
            step("motion", **report["motion"])

        e = solve["average_error_px"]
        cov = cov2["coverage"]
        if not solve["is_valid"]:
            verdict = "FAIL"
        elif e > 1.0 or cov < 0.95:
            verdict = "REVIEW" if e <= 2.0 and cov >= 0.5 else "FAIL"
        else:
            verdict = "PASS" if e < 0.5 else "REVIEW"
        report["gate"] = {"verdict": verdict, "solve_error_px": e,
                          "coverage": cov, "n_tracks": len(camera_obj.tracks)}
        step("gate", **report["gate"])

        blend_path = os.path.join(outdir, f"{tag}_tracked.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        report["blend"] = blend_path
        report["ok"] = True

    finally:
        clip_context.release(ctx)

    report["elapsed_s"] = round(time.time() - t0, 2)
    write_json(outdir, tag, report)
    print(f"[T3] REPORT {os.path.join(outdir, tag + '_report.json')}")


main()
