"""
跟踪步骤：相机跟踪（v2 · 带轨迹筛选）

与 v1 (track_camera.py) 的区别
------------------------------
v1 的失败教训（真实 AI 视频实测，2026-09-23）：
  · 手工 14 点 → solve_error 0.41 px
  · v1 自动 101 点 → solve_error 12.68 px，相机路径长度是手工的 11.8 倍
  根因不是"点不够"，而是"点不对"：
    1. 轨迹长度两极化（中位 66、最短 1），碎片轨迹污染解算；
    2. `clean_tracks` 在**解算前**执行时 average_error 全为 0，等于没筛；
    3. 用未解算的 average_error 给轨迹排序 = 选出最差的点。

本脚本按"两遍解算"实现正确的筛选顺序（对应 Blender 跟踪设置里的
Clean Tracks 能力）：

  Pass 0  播种 + 跟踪（多锚点）
  Pass 1  【按轨迹长度】删除没有全程跟踪到的轨迹
  Pass 2  解算（第一遍，只为得到重投影误差）
  Pass 3  【按重投影误差】删除异常轨迹（clean_tracks + 手动双重保险）
  Pass 4  解算（第二遍，终版）

用法：
  blender --background --python track_camera2.py -- \
      --video <mp4> --outdir <目录> \

      [--anchors 8] [--max-tracks 150] \
      [--detect-threshold 0.3] [--detect-min-distance 40] \
      [--min-coverage 0.9] [--err-threshold 1.0] \
      [--focal-mm 24] [--focal-mode fixed|refine] \
      [--auto-distortion] [--tag v2]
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
import addon_utils
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clip_context
from tracking_seed_plan import seed_limit
from tracking_contract import SCHEMA, fresh_solve, frame_gate, sha256, write_json as atomic_json

# ---------------------------------------------------------------- 参数

def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {
        "video": None, "outdir": None, "fps": None, "tag": "v2", "run_id": None,
        "anchors": 8, "max_tracks": 150,
        "seed_budget": "legacy",  # opt-in balanced global cap, no minimum per-anchor overshoot
        "solver_keyframes": "legacy",  # auto explicitly enables keyframe selection
        "solve_model": "perspective",  # tripod is a conditional rotation-only model

        # 播种策略。默认 = 用户手工流程的做法（单末帧 + 只向后跟），
        # 实测 0.4572 px，优于多锚点前后向的 0.6947 px。
        # 置 --anchors >1 且显式 --seed-at auto --seed-direction auto 可切回多锚点。
        "seed_mode": "single",    # single|multi
        "seed_at": "auto",        # auto|first|last
        "seed_direction": "backward",  # auto|forward|backward|both
        "detect_region": None,   # "x0,y0,x1,y1"（**左上原点像素**）；只在该矩形内保留检出
        "detect_threshold": 0.3, "detect_min_distance": 40, "detect_margin": 8,
        "min_coverage": 0.95,     # 轨迹必须覆盖多少比例的帧范围（实测 0.98 最佳）
        "err_threshold": 1.0,     # 重投影误差相对阈值下限（px）
        "err_mult": 2.0,          # 相对中位误差的倍数（主要判据，实测 2.0 最佳）
        "err_ceiling": 30.0,      # 误差绝对上限（px），兜底
        "use_manual_err": False,  # ⚠️ 自算重投影误差当前有 bug（算出 ~1081px），默认关闭
        "focal_mm": None, "focal_mode": "fixed", "auto_distortion": False,
        "keep_ratio": 0.0,        # >0 时按误差排序只保留该比例的轨迹
        # ---- 跟踪器参数（原版写死；实测在难素材上**这几项是决定性的**：
        #      627 帧手持素材上 —— Affine 8.29 px / Perspective 105 px /
        #      PREV_FRAME 116 px（覆盖看似 99.8%，实为混叠错误，清洗救不回来）----
        "pattern_size": 21,
        "search_size": 71,
        "corr_min": 0.75,
        "motion_model": "LocRotScale",   # LocRotScale|Loc|LocRot|Affine|Perspective
        "pattern_match": "KEYFRAME",     # KEYFRAME|PREV_FRAME|KEYFRAME_NORM|...
    }
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--video": a["video"] = argv[i + 1]; i += 2
        elif k == "--outdir": a["outdir"] = argv[i + 1]; i += 2
        elif k == "--fps": a["fps"] = float(argv[i + 1]); i += 2
        elif k == "--tag": a["tag"] = argv[i + 1]; i += 2
        elif k == "--run-id": a["run_id"] = argv[i + 1]; i += 2
        elif k == "--anchors": a["anchors"] = int(argv[i + 1]); i += 2
        elif k == "--seed-budget": a["seed_budget"] = argv[i + 1]; i += 2
        elif k == "--solver-keyframes": a["solver_keyframes"] = argv[i + 1]; i += 2
        elif k == "--solve-model": a["solve_model"] = argv[i + 1]; i += 2
        elif k == "--seed-at": a["seed_at"] = argv[i + 1]; i += 2
        elif k == "--seed-mode": a["seed_mode"] = argv[i + 1]; i += 2
        elif k == "--seed-direction": a["seed_direction"] = argv[i + 1]; i += 2
        elif k == "--detect-region":
            a["detect_region"] = [float(x) for x in argv[i + 1].split(",")]; i += 2
        elif k == "--max-tracks": a["max_tracks"] = int(argv[i + 1]); i += 2
        elif k == "--detect-threshold": a["detect_threshold"] = float(argv[i + 1]); i += 2
        elif k == "--detect-min-distance": a["detect_min_distance"] = int(float(argv[i + 1])); i += 2
        elif k == "--detect-margin": a["detect_margin"] = int(float(argv[i + 1])); i += 2
        elif k == "--min-coverage": a["min_coverage"] = float(argv[i + 1]); i += 2
        elif k == "--err-threshold": a["err_threshold"] = float(argv[i + 1]); i += 2
        elif k == "--err-mult": a["err_mult"] = float(argv[i + 1]); i += 2
        elif k == "--err-ceiling": a["err_ceiling"] = float(argv[i + 1]); i += 2
        elif k == "--keep-ratio": a["keep_ratio"] = float(argv[i + 1]); i += 2
        elif k == "--focal-mm": a["focal_mm"] = float(argv[i + 1]); i += 2
        elif k == "--focal-mode": a["focal_mode"] = argv[i + 1]; i += 2
        elif k == "--pattern-size": a["pattern_size"] = int(float(argv[i + 1])); i += 2
        elif k == "--search-size": a["search_size"] = int(float(argv[i + 1])); i += 2
        elif k == "--corr-min": a["corr_min"] = float(argv[i + 1]); i += 2
        elif k == "--motion-model": a["motion_model"] = argv[i + 1]; i += 2
        elif k == "--pattern-match": a["pattern_match"] = argv[i + 1]; i += 2
        elif k == "--auto-distortion": a["auto_distortion"] = True; i += 1
        elif k == "--use-manual-err": a["use_manual_err"] = True; i += 1
        else: i += 1
    if not a["video"] or not a["outdir"]:
        print("ARGS_ERROR: --video / --outdir required"); sys.exit(2)
    if (a["seed_budget"] not in ("legacy", "balanced")
            or a["solver_keyframes"] not in ("legacy", "auto")
            or a["solve_model"] not in ("perspective", "tripod")
            or a["max_tracks"] < 0 or a["anchors"] < 1):
        print("ARGS_ERROR: invalid seed budget, solver initialization or model"); sys.exit(2)
    return a

def log(m):
    print(f"[T2] {m}", flush=True)

# ---------------------------------------------------------------- 轨迹统计与删除

def track_stats(camera_obj):
    tr = list(camera_obj.tracks)
    if not tr:
        return {"n": 0}
    lens = sorted(len(t.markers) for t in tr)
    errs = sorted(float(t.average_error) for t in tr)
    return {
        "n": len(tr),
        "n_selected": sum(1 for t in tr if t.select),
        "min_len": lens[0], "median_len": lens[len(lens) // 2], "max_len": lens[-1],
        "median_err": round(errs[len(errs) // 2], 4), "max_err": round(errs[-1], 4),
    }

def select_by_names(camera_obj, names):
    """按**轨迹名**选中。返回真正被选中的条数。

    ⚠️🔴 绝对不能用 `id(track)` 匹配（实测事故，2026-09-24，627 帧手持素材）：
       bpy 集合元素**每次访问都会重建包装对象**，CPython 会复用已释放对象的地址，
       所以 `id(t) in ids` 的结果完全是乱的 —— 实测想删 10 条却选中了 **78/78** 条。
       后果是 `clip.delete_track()` **静默失效**：报告里写 `dropped=68`，
       但实际轨迹数仍是 189，**脚本不报错**。
       于是轨迹长度筛选、`--max-tracks` 配额**全部形同虚设**。

    正确做法：按**名字**匹配（轨迹名唯一）。实测选中 10 条 → 精确删除 10 条
    （对照实验见 `03_tests/test_delete.py`：同一次运行里跑两种匹配方式再比对实际删除数）。
    """
    names = set(names)
    n = 0
    for t in camera_obj.tracks:
        sel = t.name in names
        t.select = sel
        if sel:
            n += 1
    return n

def delete_tracks(camera_obj, tracks, ctx):
    """按名字选中后删除。**返回真正删掉的条数**（不是预期条数）。

    Blender 5.2.2 的 `MovieTrackingTracks` **没有 `remove()`**
    （实测 API 只有 active/find/foreach_get/foreach_set/get/items/keys/new/rvalues），
    只能设对 `select` 后走 `bpy.ops.clip.delete_track()`。

    ⚠️ 删除**必须核对实效**：它静默失效过一次（见 `select_by_names`）。
       这里以"删前 / 删后条数差"作为返回值，不一致就**响亮报警** ——
       因为一旦筛选失效，后续所有筛选与门判定都建在沙子上。
    """
    names = [t.name for t in tracks]
    if not names:
        return 0
    n_sel = select_by_names(camera_obj, names)
    n_before = len(camera_obj.tracks)
    try:
        with bpy.context.temp_override(**ctx):
            bpy.ops.clip.delete_track()
    except Exception as e:
        log(f"delete_track FAILED: {e}")
        return 0
    n_after = len(camera_obj.tracks)
    n_del = n_before - n_after
    if n_del != n_sel:
        log(f"⚠️ delete_track 实效不符：选中 {n_sel} 条，实际删除 {n_del} 条 "
            f"（{n_before} -> {n_after}）—— 轨迹筛选可能已失效，结论不可信！")
    return n_del

def markers_bbox(track):
    """轨迹的 (xmin, xmax, ymin, ymax)，用于判断碎片轨迹是否在角落。"""
    xs = [m.co.x for m in track.markers]
    ys = [m.co.y for m in track.markers]
    return min(xs), max(xs), min(ys), max(ys)

# ---------------------------------------------------------------- 手动重投影误差

def manual_reprojection_errors(clip, camera_obj):
    """在 Blender 没给出 average_error 时，自己算每帧每点的重投影误差。

    做法：用解算出的相机矩阵把 3D bundle 投到图像平面，与 marker 实际位置比较。
    这是判定"异常标记"最直接的依据。
    """
    recon = camera_obj.reconstruction
    if not recon.is_valid or len(recon.cameras) == 0:
        return {}, None

    w, h = clip.size
    fx_px = float(clip.tracking.camera.focal_length_pixels)
    cx, cy = clip.tracking.camera.principal_point_pixels
    cx = w * 0.5 + cx
    cy = h * 0.5 - cy
    # Blender 传感器宽度与画幅比例决定像素焦距；focal_length_pixels 已含此换算
    cam_mats = {}
    for cf in recon.cameras:
        cam_mats[int(cf.frame)] = Matrix(cf.matrix)

    per_track = {}
    all_errs = []
    for t in camera_obj.tracks:
        if not t.has_bundle:
            continue
        B = t.bundle
        for m in t.markers:
            M = cam_mats.get(int(m.frame))
            if M is None:
                continue
            # 相机空间
            P = M @ B
            if P.z >= -1e-6:      # 在相机背后
                continue
            u = fx_px * (P.x / -P.z) + cx
            v = cy - fx_px * (P.y / -P.z)
            # marker.co 是归一化坐标（0..1），y 自下而上
            mx = m.co.x * w
            my = (1.0 - m.co.y) * h
            e = math.hypot(u - mx, v - my)
            per_track.setdefault(t.name, []).append(e)
            all_errs.append(e)

    summary = {}
    for name, errs in per_track.items():
        errs.sort()
        summary[name] = {
            "n": len(errs),
            "median": round(errs[len(errs) // 2], 4),
            "p90": round(errs[min(len(errs) - 1, int(len(errs) * 0.9))], 4),
            "max": round(errs[-1], 4),
        }
    all_errs.sort()
    overall = None
    if all_errs:
        overall = {
            "n_markers": len(all_errs),
            "median": round(all_errs[len(all_errs) // 2], 4),
            "p90": round(all_errs[min(len(all_errs) - 1, int(len(all_errs) * 0.9))], 4),
            "mean": round(sum(all_errs) / len(all_errs), 4),
        }
    return summary, overall

# ---------------------------------------------------------------- 主流程

def main():
    a = parse_args()
    t0 = time.time()
    video = os.path.abspath(a["video"])
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)
    tag = a["tag"]

    report = {"schema": SCHEMA, "run_id": a["run_id"], "input_sha256": sha256(video),
              "video": video, "blender": bpy.app.version_string,
              "args": a, "steps": [], "ok": False}

    def step(name, **kv):
        report["steps"].append({"step": name, "t": round(time.time() - t0, 2), **kv})
        log(f"{name}: {kv}")

    try:
        addon_utils.enable("cycles", default_set=True, persistent=True)
    except Exception:
        pass

    scene = bpy.context.scene
    clip = bpy.data.movieclips.load(video)
    clip.filepath = video
    camera_obj = clip.tracking.objects.active
    tsets = clip.tracking.settings

    report["clip"] = {"size": list(clip.size), "fps": clip.fps,
                      "frame_start": clip.frame_start,
                      "frame_duration": clip.frame_duration,
                      "colorspace": clip.colorspace_settings.name}
    step("load_clip", **report["clip"])

    fps = a["fps"] or clip.fps or 24.0
    scene.render.fps = int(round(fps)); scene.render.fps_base = scene.render.fps / fps

    # 🔴 渲染分辨率 / 像素宽高比 **也对齐到 clip**（2026-09-30 补）。
    #   理由：新建场景会继承**用户 startup** 的分辨率（本机是 4500×4500 的通用默认），
    #   而合成交付必须与素材**同规格** —— 不同步的话渲染层与素材对不上。
    #   ⚠️ 这属于"**起手就对**"：脚本自己对齐，就不要指望事后审计去发现
    #   （分辨率等于基线时审计**不会报差异**，但那个值对本项目是错的）。
    scene.render.resolution_x = int(clip.size[0])
    scene.render.resolution_y = int(clip.size[1])
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = 1.0
    scene.render.pixel_aspect_y = 1.0
    report["resolution"] = [int(scene.render.resolution_x),
                            int(scene.render.resolution_y)]
    step("resolution", **{"x": int(scene.render.resolution_x),
                          "y": int(scene.render.resolution_y),
                          "percentage": int(scene.render.resolution_percentage)})

    frame_start = clip.frame_start
    frame_end = clip.frame_start + clip.frame_duration - 1
    span = frame_end - frame_start + 1

    # 同步交付与跟踪时间轴；求解观测由启用 marker 决定，scene 范围不是隔离手段。
    scene.frame_start = frame_start
    scene.frame_end = frame_end
    report["frame_range"] = [frame_start, frame_end]
    report["scene_frame_range"] = [int(scene.frame_start), int(scene.frame_end)]
    step("frame_range", start=frame_start, end=frame_end, span=span,
         fps=scene.render.fps, applied=[int(scene.frame_start), int(scene.frame_end)])

    # 断言交付时间轴覆盖 clip。
    if scene.frame_start > frame_start or scene.frame_end < frame_end:
        log(f"FATAL: 场景帧范围 {int(scene.frame_start)}..{int(scene.frame_end)} "
            f"未覆盖 clip {frame_start}..{frame_end} —— 时间轴不一致，中止")
        sys.exit(6)

    # ---- 跟踪设置（默认对齐手工跟踪成果；可由命令行覆盖）----
    # ⚠️ 实测：难素材上 motion_model 与 pattern_match 的影响**远大于**其他参数。
    #    627 帧手持素材：LocRotScale 跟不住 → 需试 Affine / Perspective；
    #    PREV_FRAME 能让轨迹"活下来"但会**锁到隔壁重复纹理**（混叠），
    #    覆盖看似 99.8% 而误差 116 px —— **覆盖率高不代表解算对**。
    tsets.default_pattern_size = int(a["pattern_size"])
    tsets.default_search_size = int(a["search_size"])
    tsets.default_motion_model = a["motion_model"]
    tsets.default_correlation_min = float(a["corr_min"])
    # 实测（探针）：`MovieTrackingSettings.default_pattern_match`，枚举
    # ['KEYFRAME', 'PREV_FRAME']；逐轨迹上也有 `pattern_match`。
    # ⚠️ PREV_FRAME 在**重复纹理**段落会产生混叠（整周期错位），慎用。
    if hasattr(tsets, "default_pattern_match"):
        tsets.default_pattern_match = a["pattern_match"]
    else:
        log(f"⚠️ 本版本没有 default_pattern_match，忽略 --pattern-match "
            f"{a['pattern_match']!r}")
    tsets.use_default_brute = True
    tsets.default_frames_limit = 0
    tsets.refine_intrinsics_focal_length = (a["focal_mode"] == "refine")
    tsets.refine_intrinsics_principal_point = bool(a["auto_distortion"])
    tsets.refine_intrinsics_radial_distortion = bool(a["auto_distortion"])
    tsets.refine_intrinsics_tangential_distortion = False
    tsets.use_tripod_solver = (a["solve_model"] == "tripod")
    if a["solver_keyframes"] == "auto":
        tsets.use_keyframe_selection = True
    report["solver_initialization"] = {
        "keyframe_mode": a["solver_keyframes"],
        "use_keyframe_selection": bool(tsets.use_keyframe_selection),
        "model": a["solve_model"],
        "limits": "Rotation-only solutions do not recover depth; legacy preserves existing initialization."}
    if a["focal_mm"]:
        clip.tracking.camera.focal_length = a["focal_mm"]
    step("settings", pattern=int(a["pattern_size"]), search=int(a["search_size"]),
         motion_model=a["motion_model"], corr_min=float(a["corr_min"]),
         pattern_match=a["pattern_match"],
         refine_focal=(a["focal_mode"] == "refine"), focal_init=a["focal_mm"])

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

    try:
        # ================= Pass 0：播种 + 跟踪 =================
        # 人工经验（用户手工流程，2026-09-23）：
        #   推进镜头里，**首帧的很多内容会逐渐跑出画面**，从首帧播种必然产出
        #   大量"跟到一半就丢"的短命轨迹。
        #   → 正确做法是**在镜头末帧播种，然后只向后跟踪**：
        #     末帧可见的内容在整个片段里都可见，轨迹天然覆盖全程。
        #   `--seed-at last --seed-direction backward` 即复现该做法。
        span_frames = span
        multi = (a["seed_mode"] == "multi")
        if multi:
            n_anchors = max(1, a["anchors"])
            anchors = ([frame_start] if n_anchors == 1 else
                       sorted({frame_start + round((span_frames - 1) * i / (n_anchors - 1))
                               for i in range(n_anchors)}))
            plan = [(anc, "both") for anc in anchors]
        else:
            at = a["seed_at"]
            if at == "auto":
                # 未指定位置时按方向推断：向后跟就从末帧播，向前跟就从首帧播
                at = "first" if a["seed_direction"] == "forward" else "last"
            anchor = frame_start if at == "first" else frame_end
            d = a["seed_direction"]
            if d == "auto":
                d = "backward" if at == "last" else "forward"
            plan = [(anchor, d)]
        step("seed_plan", mode=("multi" if multi else "single"),
             plan=[{"anchor": p[0], "direction": p[1]} for p in plan])

        for idx, (anc, direction) in enumerate(plan):
            if seed_limit(a["seed_budget"], a["max_tracks"], len(plan), idx, len(camera_obj.tracks)) == 0:
                step(f"seed_budget_{idx}", mode=a["seed_budget"], quota=0, retained=0,
                     total=len(camera_obj.tracks), skipped=True)
                continue
            ctx["space_data"].clip_user.frame_current = anc
            before = len(camera_obj.tracks)
            err = call(bpy.ops.clip.detect_features, placement="FRAME",
                       margin=a["detect_margin"], threshold=a["detect_threshold"],
                       min_distance=a["detect_min_distance"])
            new_tracks = list(camera_obj.tracks)[before:]

            # 🔴 检出区域限定（2026-09-30 加，沙段实测需求）：
            #   全画面检出时，某些素材上**被稳定跟踪的是背景/边缘**（沙段：箱盖远边那条竖边），
            #   而真正要的承载面（箱盖平面）上点太少 ⇒ 承载面拟合不出来。
            #   这里在**播种帧**按像素矩形筛掉区域外的检出，等效于"只在区域内检出"。
            #   ⚠️ 区域用**左上原点**像素给出；marker.co.y 是**自下而上**（重投影判决 0.753 px 证实），
            #      所以换算成左上原点必须 `(1 - co.y) * H`。
            if a["detect_region"]:
                rx0, ry0, rx1, ry1 = a["detect_region"]
                _W, _H = int(clip.size[0]), int(clip.size[1])
                out_of_region = []
                for t in new_tracks:
                    m = next((mm for mm in t.markers if int(round(mm.frame)) == anc), None)
                    if m is None:
                        out_of_region.append(t)
                        continue
                    u = m.co[0] * _W
                    v_top = (1.0 - m.co[1]) * _H
                    if not (rx0 <= u <= rx1 and ry0 <= v_top <= ry1):
                        out_of_region.append(t)
                if out_of_region:
                    delete_tracks(camera_obj, out_of_region, ctx)
                new_tracks = list(camera_obj.tracks)[before:]
                step(f"detect_region_{idx}", anchor=anc,
                     region=a["detect_region"],
                     dropped_out_of_region=len(out_of_region),
                     kept=len(new_tracks))

            # 只跟踪本轮新点；并限制总量
            for t in camera_obj.tracks:
                t.select = False
            for t in new_tracks:
                t.select = True

            keep = seed_limit(a["seed_budget"], a["max_tracks"], len(plan), idx, before)
            if keep is not None and len(new_tracks) > keep:
                # Weight is a deterministic tie-breaker, not a measured contrast score.
                new_tracks.sort(key=lambda t: float(t.weight), reverse=True)
                expected = len(new_tracks) - keep
                actual = delete_tracks(camera_obj, new_tracks[keep:], ctx)
                if actual != expected:
                    raise RuntimeError("seed budget deletion was not applied")
                new_tracks = list(camera_obj.tracks)[before:]
                for t in camera_obj.tracks:
                    t.select = False
                for t in new_tracks:
                    t.select = True
            if a["seed_budget"] == "balanced" and a["max_tracks"] and len(camera_obj.tracks) > a["max_tracks"]:
                raise RuntimeError("balanced seed budget exceeded global cap")
            step(f"seed_budget_{idx}", mode=a["seed_budget"], quota=keep,
                 retained=len(new_tracks), total=len(camera_obj.tracks))

            e_f = e_b = None
            if direction in ("forward", "both"):
                e_f = call(bpy.ops.clip.track_markers, backwards=False, sequence=True)
            if direction in ("backward", "both"):
                e_b = call(bpy.ops.clip.track_markers, backwards=True, sequence=True)
            step(f"seed_{idx}", anchor=anc, direction=direction,
                 added=len(new_tracks), total=len(camera_obj.tracks),
                 detect_error=err, fwd=e_f, bwd=e_b)

        step("pass0_done", **track_stats(camera_obj))

        # ============ Pass 1：删除"没有全程跟踪到"的轨迹 ============
        # 用户要求：把没有全程跟踪到的标记删掉。
        need = max(2, int(round(span * a["min_coverage"])))
        short = [t for t in camera_obj.tracks if len(t.markers) < need]
        dropped_short = delete_tracks(camera_obj, short, ctx)
        step("pass1_drop_short", need_frames=need, dropped=dropped_short,
             after=track_stats(camera_obj))
        if len(camera_obj.tracks) < 8:
            report["error"] = f"only {len(camera_obj.tracks)} tracks after length filter"
            report["failure_kind"] = "solver_failure"
            write_json(outdir, tag, report); sys.exit(5)

        # ============ Pass 2：第一遍解算（为了拿到重投影误差）============
        for t in camera_obj.tracks:
            t.select = True
        with bpy.context.temp_override(**ctx):
            recon = fresh_solve(bpy.ops.clip, camera_obj)
        step("pass2_solve1", error=None, valid=bool(recon.is_valid),
             err_px=round(float(recon.average_error), 4),
             cameras=len(recon.cameras))

        # ============ Pass 3：删除异常轨迹 ============
        stats_before = track_stats(camera_obj)

        # Blender 的 average_error 在解算后才有值，且**分布是相对的**：
        # 若整体解算就有 14 px，绝对阈值 1.0 px 会把所有轨迹删光（实测踩过）。
        # 因此一律用**相对阈值**：相对中位误差的倍数。
        errs = sorted(float(t.average_error) for t in camera_obj.tracks)
        med = errs[len(errs) // 2] if errs else 0.0
        rel_cut = max(a["err_threshold"], med * a["err_mult"])
        # 同时用一个绝对上限兜底（避免 median 极大时放行烂点）
        rel_cut = min(rel_cut, a["err_ceiling"])

        cb = call(bpy.ops.clip.clean_tracks, frames=need,
                  error=rel_cut, action="DELETE_TRACK")
        step("pass3a_clean_tracks", op_error=cb, frames=need,
             median_err=round(med, 4), cut_px=round(rel_cut, 4),
             before=stats_before, after=track_stats(camera_obj))

        # 3b/3c. 自算重投影误差 —— ⚠️ **当前有 bug**
        # 实测在真实素材上算出中位数 ~1081 px（应为 <1 px），坐标系换算未修正。
        # 因此**默认关闭**；Blender 内建的 average_error 已被验证可信
        # （与用户手工跟踪成果同量级），筛选以 pass3a 为准。
        # 保留此路径供后续修正后启用：--use-manual-err
        outliers = []
        per_track, overall = (None, None)
        if a["use_manual_err"]:
            per_track, overall = manual_reprojection_errors(clip, camera_obj)
            step("pass3b_manual_err", overall=overall)
            for t in camera_obj.tracks:
                s = per_track.get(t.name) if per_track else None
                if s is None:
                    continue
                # 相对阈值：与 pass3a 同口径
                if s["p90"] > rel_cut or s["median"] > rel_cut * 0.6:
                    outliers.append(t)
            if outliers:
                delete_tracks(camera_obj, outliers, ctx)
            step("pass3c_drop_outliers", dropped=len(outliers),
                 after=track_stats(camera_obj))
        else:
            step("pass3b_manual_err", skipped=True,
                 reason="自算重投影误差待修正，已改用 Blender average_error")

        # 3d. 可选：按误差排序只保留最好的比例
        if a["keep_ratio"] and 0 < a["keep_ratio"] < 1:
            tr = sorted(camera_obj.tracks, key=lambda t: float(t.average_error))
            keep_n = max(8, int(len(tr) * a["keep_ratio"]))
            delete_tracks(camera_obj, tr[keep_n:], ctx)
            step("pass3d_keep_ratio", ratio=a["keep_ratio"], kept=keep_n,
                 after=track_stats(camera_obj))

        if len(camera_obj.tracks) < 8:
            report["error"] = f"only {len(camera_obj.tracks)} tracks after outlier filter"
            report["failure_kind"] = "solver_failure"
            write_json(outdir, tag, report); sys.exit(5)

        # ============ Pass 4：第二遍解算（终版）============
        for t in camera_obj.tracks:
            t.select = True
        with bpy.context.temp_override(**ctx):
            recon = fresh_solve(bpy.ops.clip, camera_obj)
        cam = clip.tracking.camera
        solve = {
            "is_valid": bool(recon.is_valid),
            "average_error_px": round(float(recon.average_error), 4),
            "n_cameras": len(recon.cameras),
            "focal_length_mm": round(float(cam.focal_length), 3),
            "focal_length_px": round(float(cam.focal_length_pixels), 2),
            "sensor_width": float(cam.sensor_width),
            "principal_point_px": [round(v, 3) for v in cam.principal_point_pixels],
            "distortion_model": cam.distortion_model,
            "k1": round(float(cam.k1), 6), "k2": round(float(cam.k2), 6),
            "k3": round(float(cam.k3), 6),
            "scale": float(camera_obj.scale),
        }
        report["solve"] = solve
        step("pass4_solve2", error=None, **solve)

        # ---- 逐帧重投影误差（**门必须看这个，不能只看全局平均**）----
        # ⚠️🔴 实测教训（2026-09-24，627 帧手持素材）：
        #   `reconstruction.average_error` 是**全局平均**，而
        #   **"相机数量 / 覆盖率"不等于"解算正确"**：
        #     全片一起解 → 报 627 台相机、**100% 覆盖**、average_error 64.6 px；
        #     逐帧拆开看 → **只有前 50 帧 ~2 px，其余 100–180 px**。
        #     即"覆盖 100%"是**假的**。
        #   同一批轨迹只解窗口 [1,380]：逐帧中位 1.65 px（好）。
        #   另一个坑：求解器会被**退化段**（低纹理平面 / 无视差纯旋转）**毒化**，
        #   连本来能解对的前段也一起算坏 —— 所以"分段窗口解算"往往是唯一出路
        #   （见 scripts/solve_window.py）。
        per_frame = sorted((int(cf.frame), float(cf.average_error))
                           for cf in recon.cameras)
        report["per_frame"] = [{"frame": f, "error_px": e} for f, e in per_frame]
        checked_gate = frame_gate(per_frame, frame_start, frame_end, solve["is_valid"])
        if not checked_gate["frame_ids_valid"]:
            raise RuntimeError("invalid frame IDs or non-finite per-frame errors")
        if per_frame:
            vals = sorted(v for _, v in per_frame)
            report["per_frame_error"] = {
                "n_cameras": len(vals),
                "frame_first": per_frame[0][0],
                "frame_last": per_frame[-1][0],
                "median_px": round(vals[len(vals) // 2], 4),
                "p75_px": round(vals[len(vals) * 3 // 4], 4),
                "max_px": round(vals[-1], 4),
                "frames_over_1px": sum(1 for v in vals if v > 1.0),
                "frames_over_2px": sum(1 for v in vals if v > 2.0),
            }
            step("pass4_per_frame_error", **report["per_frame_error"])
        else:
            report["per_frame_error"] = None
            step("pass4_per_frame_error", n_cameras=0)

        # ⚠️ 自算重投影误差有 bug（算出 ~1070px），仅在显式开启时才输出，
        # 避免污染报告。筛选与门判定一律用 Blender 内建的 average_error。
        if a["use_manual_err"]:
            per_track2, overall2 = manual_reprojection_errors(clip, camera_obj)
            report["manual_reproj"] = overall2
            step("pass4_manual_err", overall=overall2)
        else:
            overall2 = None
            step("pass4_manual_err", skipped=True)

        # ---- 导出相机路径 ----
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

        # 运动摘要
        if path:
            xs = [r["loc_x"] for r in path]; ys = [r["loc_y"] for r in path]
            zs = [r["loc_z"] for r in path]
            spanv = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
            report["motion"] = {"n_frames": len(path), "loc_span": round(spanv, 6),
                                "type": "static" if spanv < 1e-4 else "moving"}
            step("motion", **report["motion"])

        # ---- 门（**逐帧**判定；全局平均只作参考）----
        # 判定依据是**逐帧**误差中位 + 最大 + 真实覆盖，**不是**全局平均。
        # 理由见上面 `per_frame_error` 的注释：全局平均 + 覆盖率会给出**假 PASS**。
        e = solve["average_error_px"]
        pf = report.get("per_frame_error") or {}
        n_cam = pf.get("n_cameras", len(recon.cameras))
        cov = n_cam / max(1, span)          # 有相机的帧占比（**不等于**解算正确）
        med = pf.get("median_px", e)
        mx = pf.get("max_px", e)
        verdict = checked_gate["verdict"]
        report["gate"] = {
            "verdict": verdict,
            "per_frame_median_px": round(med, 4),      # ← 门判定依据（≤ 1 px）
            "per_frame_max_px": round(mx, 4),
            "global_average_error_px": e,              # ← **仅供参考，不作判定**
            "n_cameras": n_cam, "frame_span": span,
            "coverage_pct": round(cov * 100, 2),
            "n_tracks": len(camera_obj.tracks),
            "min_coverage": a["min_coverage"],
            "err_mult": a["err_mult"],
            "missing_frames": checked_gate["missing_frames"],
            "frame_ids_valid": checked_gate["frame_ids_valid"],
            "note": ("判定依据是逐帧误差；覆盖率高不等于解算对。"
                     "若 FAIL/REVIEW，先跑 scripts/per_frame_error.py 看逐帧分布，"
                     "再用 scripts/solve_window.py 在好窗口内单独解算"),
        }
        step("gate", **report["gate"])

        # ---- 落盘 ----
        blend_path = os.path.join(outdir, f"{tag}_tracked.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        report["blend"] = blend_path
        report["ok"] = True

    except Exception as exc:
        report.update(ok=False, error=f"{type(exc).__name__}: {exc}",
                      gate={"verdict": "FAIL"}, elapsed_s=round(time.time() - t0, 2))
        report.pop("blend", None)
        write_json(outdir, tag, report)
        raise
    finally:
        clip_context.release(ctx)

    report["elapsed_s"] = round(time.time() - t0, 2)
    write_json(outdir, tag, report)
    print(f"[T2] REPORT {os.path.join(outdir, tag + '_report.json')}")

def write_json(outdir, tag, report):
    os.makedirs(outdir, exist_ok=True)
    p = os.path.join(outdir, f"{tag}_report.json")

    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, float) and not math.isfinite(o):
            return None
        if isinstance(o, (str, int, float, bool)) or o is None:
            return o
        return str(o)

    atomic_json(p, clean(report))

main()
