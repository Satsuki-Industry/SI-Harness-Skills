"""
solve_window.py —— 只解算指定帧窗口内的轨迹（用于分段诊断/分段解算）

动机
----
对 VID_20260127_183127.mp4 实测：整段一起解算时，求解器从第 1 帧贪心生长，
撞到第 326-450 帧的“低对比度重复纹理纯平面”段就停住（覆盖到 362-377 帧），
后面 451-627 帧明明有 49-159 个/帧的好点，却永远轮不到。

本脚本回答一个关键问题：**把窗口内的轨迹单独拿出来解，这一段自己是不是好的？**
如果是，就可以走“分段精解 + 短桥接”的路线。

用法：
  blender --background <tracked.blend> --python solve_window.py -- \
      --start 460 --end 627 --outdir <目录> --tag segB
"""

import bpy
import sys
import os
import json
import math
from mathutils import Matrix, Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"start": None, "end": None, "outdir": None, "tag": "seg",
         "kf_a": None, "kf_b": None, "auto_keyframes": False,
         "no_strict": False, "scene_full": False}
    i = 0
    while i < len(argv):
        k, v = argv[i], (argv[i + 1] if i + 1 < len(argv) else None)
        if k == "--start": a["start"] = int(float(v)); i += 2
        elif k == "--end": a["end"] = int(float(v)); i += 2
        elif k == "--outdir": a["outdir"] = v; i += 2
        elif k == "--tag": a["tag"] = v; i += 2
        elif k == "--kf-a": a["kf_a"] = int(float(v)); i += 2
        elif k == "--kf-b": a["kf_b"] = int(float(v)); i += 2
        elif k == "--tripod": a["tripod"] = True; i += 1
        elif k == "--auto-keyframes": a["auto_keyframes"] = True; i += 1
        elif k == "--no-strict": a["no_strict"] = True; i += 1
        elif k == "--scene-full": a["scene_full"] = True; i += 1
        else: i += 1
    if a["start"] is None or a["end"] is None or not a["outdir"]:
        print("ARGS_ERROR: --start/--end/--outdir required"); sys.exit(2)
    return a


def log(m):
    print(f"[WIN] {m}", flush=True)


def main():
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)

    # clip_context 与本脚本同目录（安装到 skill 后也是）；再兜底到宿主 skill 目录，
    # 避免硬编码路径在另一侧安装时失效。
    _here = os.path.dirname(os.path.abspath(__file__))
    for _p in (_here, os.path.join(_here, "..", "scripts"),
               os.path.expanduser(r"<生效库>/blender/scripts/composite")):
        if os.path.exists(os.path.join(_p, "clip_context.py")):
            sys.path.insert(0, _p)
            break
    import clip_context

    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    fstart = clip.frame_start
    fend = clip.frame_start + clip.frame_duration - 1
    lo = max(fstart, a["start"])
    hi = min(fend, a["end"])

    # ★ 关键：求解器按**场景帧范围**工作。--factory-startup 默认是 1..250，
    #   不设的话会被硬截断在 250 帧（实测 n_cam 恰好 = 250）。
    #   窗口解算时应把场景范围设成**请求的窗口本身**（原先设成整段素材范围是不对的）。
    sc = bpy.context.scene
    if a.get("scene_full"):
        sc.frame_start, sc.frame_end = fstart, fend
    else:
        sc.frame_start, sc.frame_end = lo, hi
    sc.render.fps = int(round(clip.fps or 30))
    log(f"scene frame range set to {sc.frame_start}..{sc.frame_end} "
        f"(clip range {fstart}..{fend}, requested window {lo}..{hi})")

    ctx = clip_context.acquire(clip)
    if ctx is None:
        log("cannot build clip context"); sys.exit(3)

    try:
        # ---- 删掉窗口外的轨迹（按名字选中，绝不用 id()）----
        victims = []
        for t in obj.tracks:
            frames = [int(m.frame) for m in t.markers]
            if not frames or max(frames) < lo or min(frames) > hi:
                victims.append(t.name)
        before = len(obj.tracks)
        names = set(victims)
        n_sel = 0
        for t in obj.tracks:
            t.select = t.name in names
            n_sel += 1 if t.select else 0
        with bpy.context.temp_override(**ctx):
            bpy.ops.clip.delete_track()
        after = len(obj.tracks)
        log(f"window=[{lo},{hi}] tracks {before} -> {after} "
            f"(selected {n_sel}, deleted {before - after})")

        # ★ 严格隔离：跨窗口轨迹的**窗口外 marker 仍然活着**，会把窗口外的观测
        #   带进解算。用 mute 静音掉，否则"窗口解算"并不严格。
        n_muted = 0
        if a.get("no_strict"):
            log("strict isolation DISABLED: out-of-window markers left live")
        else:
            for t in obj.tracks:
                for m in t.markers:
                    if not (lo <= int(m.frame) <= hi):
                        m.mute = True
                        n_muted += 1
            log(f"muted {n_muted} out-of-window markers (strict isolation)")

        if after < 8:
            log("too few tracks in window"); sys.exit(5)

        # ★ P0（第二复核轮）：**先清旧解**。不清的话算子失败后
        #   `reconstruction` 仍保留上一次的解，脚本会把它当新结果报出去
        #   —— 实测 `07_recheck/segA_strict_window.json` 就报了
        #   `is_valid=True, cam_range 1-627`，而那次求解其实抛了异常。
        try:
            with bpy.context.temp_override(**ctx):
                bpy.ops.clip.clear_solution()
        except Exception as e:
            log(f"clear_solution FAILED: {e}")
        n_cam_before = len(obj.reconstruction.cameras)
        log(f"cleared old solution: cameras={n_cam_before} "
            f"valid={bool(obj.reconstruction.is_valid)}")
        if n_cam_before != 0:
            log("FATAL: clear_solution 后相机数不为 0，无法保证结果是新的")
            sys.exit(6)

        # ---- 解算 ----
        tsets = clip.tracking.settings
        if a.get("tripod"):
            # 纯旋转（三脚架）求解器：相机只转不平移时，普通运动恢复结构
            # 因为无视差而退化，必须切到这个求解器。
            tsets.use_tripod_solver = True
            log("use_tripod_solver = True")
        else:
            tsets.use_tripod_solver = False

        # ★★ use_keyframe_selection 的真实语义（Blender 5.2 官方文档原文）：
        #      "Automatically select keyframes when solving camera/object motion"
        #      —— True = **自动选帧**；False = 用 tracking_object.keyframe_a/b。
        #    新加载 clip 实例的 a/b 是 1 / 30（注意：RNA 类型元数据里默认是 0，
        #    两者别混）。窗口解算时若不改，求解器会去锚第 1、30 帧，
        #    窗口里那两帧没有点 → 直接报
        #    "At least 8 common tracks on both keyframes are needed"。
        #    所以：钉住关键帧 = 设 a/b 且把 use_keyframe_selection 置 **False**。
        have_a, have_b = a["kf_a"] is not None, a["kf_b"] is not None
        if have_a != have_b:
            log("FATAL: --kf-a / --kf-b 必须成对给出（只给一个会静默退回自动扫描）")
            sys.exit(2)
        if a.get("auto_keyframes"):
            tsets.use_keyframe_selection = True
            log("keyframes: AUTO (use_keyframe_selection=True)")
        else:
            if have_a:
                kfa, kfb = a["kf_a"], a["kf_b"]
                if not (lo <= kfa <= hi and lo <= kfb <= hi):
                    log(f"FATAL: 指定的关键帧 a={kfa} b={kfb} 不在窗口 "
                        f"[{lo},{hi}] 内"); sys.exit(2)
                src = "explicit"
            else:
                # ★ 挑关键帧的判据：求解器要的是**在 a 和 b 上都出现**的公共轨迹。
                #   实测取 64/292（相距 228 帧）直接报 "At least 8 common tracks"；
                #   500/530（相距 30 帧）有 550 条公共轨迹。
                #   ⚠️ 但第二复核轮指出：**公共数最多 ≠ 最佳帧对**。
                #   550 条重复沟槽点不如 30 条唯一角点。这里只把"公共数最多"
                #   当**候选发生器**，并把全部候选记进报告，由人按唯一性/空间
                #   分布/视差挑选。同时避免"同分只取先枚举的 15 帧间隔"的偏置。
                frames_of = {}
                for t in obj.tracks:
                    s = set(int(m.frame) for m in t.markers
                            if lo <= int(m.frame) <= hi and not m.mute)
                    if s:
                        frames_of[t.name] = s
                cands = []
                for gap in (10, 15, 20, 25, 30, 40, 50, 70, 100):
                    if hi - lo + 1 <= gap:
                        continue
                    for f in range(lo, hi - gap + 1):
                        n = sum(1 for s in frames_of.values()
                                if f in s and (f + gap) in s)
                        if n >= 8:
                            cands.append((n, f, f + gap, gap))
                if not cands:
                    log("no keyframe pair with >=8 common tracks in window")
                    sys.exit(5)
                cands.sort(key=lambda c: (-c[0], c[3], c[1]))
                best_n, kfa, kfb, gap = cands[0]
                src = (f"auto candidate by max common tracks = {best_n} "
                       f"(gap {gap}, {len(frames_of)} tracks in window)")
                cand_top = [{"n_common": c[0], "a": c[1], "b": c[2], "gap": c[3]}
                            for c in cands[:12]]
                log(f"keyframe candidates (top 12): {cand_top}")
            obj.keyframe_a = kfa
            obj.keyframe_b = kfb
            tsets.use_keyframe_selection = False
            log(f"keyframes PINNED: a={kfa} b={kfb}  [{src}]  "
                f"use_keyframe_selection=False")
        for t in obj.tracks:
            t.select = True
        err = None
        try:
            with bpy.context.temp_override(**ctx):
                bpy.ops.clip.solve_camera()
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
        recon = obj.reconstruction

        # ★ P0（第二复核轮）：**求解失败/空解必须响亮 FAIL**，不能把旧解或空解
        #   当结果报出去。clear_solution 已保证起点为空，这里的相机数就是本次的。
        if err is not None or len(recon.cameras) == 0:
            res = {"window": [lo, hi], "status": "FAIL",
                   "solve_exception": err,
                   "n_cameras": len(recon.cameras),
                   "note": "求解失败或未产生相机；未保存 .blend，也未输出任何误差/步长"
                           "指标（避免把旧解当新结果）"}
            log("FAIL " + json.dumps(res, ensure_ascii=False))
            with open(os.path.join(outdir, f"{a['tag']}_window.json"), "w",
                      encoding="utf-8") as fh:
                json.dump(res, fh, ensure_ascii=False, indent=2)
            sys.exit(7)

        cams = {}
        for cf in recon.cameras:
            cams[int(cf.frame)] = float(cf.average_error)
        in_win = [f for f in range(lo, hi + 1) if f in cams]
        missing = [f for f in range(lo, hi + 1) if f not in cams]

        # 相机位移步长：按**实际帧间隔**归一，且只在窗口内统计。
        # ⚠️ 第二复核轮：这个量**不能**当通用健康门 —— SfM 尺度任意、
        #   纯旋转/静止时零位移本来就正确。这里只作诊断记录，原始浮点不四舍五入。
        ordered = sorted(((int(cf.frame), Matrix(cf.matrix).to_translation())
                          for cf in recon.cameras), key=lambda x: x[0])
        steps = sorted((l2 - l1).length / float(f2 - f1)
                       for (f1, l1), (f2, l2) in zip(ordered, ordered[1:])
                       if f2 > f1 and lo <= f1 and f2 <= hi)

        # 尺度归一化诊断：首相机到 bundle 点的中位距离（仅诊断，非门）
        depth_med = None
        if ordered:
            ds = sorted((Vector(t.bundle) - ordered[0][1]).length
                        for t in obj.tracks if t.has_bundle)
            if ds:
                depth_med = ds[len(ds) // 2]

        res = {
            "window": [lo, hi], "status": "OK", "solve_exception": err,
            "is_valid": bool(recon.is_valid),
            "average_error_px": round(float(recon.average_error), 4),
            "n_tracks": after,
            "n_cameras_in_window": len(in_win),
            "window_span": hi - lo + 1,
            "coverage_in_window": round(len(in_win) / float(hi - lo + 1), 4),
            "cam_range": [min(cams), max(cams)] if cams else None,
            "missing_count": len(missing),
            "missing_frames": missing[:200],
            "step_per_frame_median": steps[len(steps) // 2] if steps else None,
            "step_per_frame_p90": steps[int(len(steps) * 0.9)] if steps else None,
            "step_per_frame_max": steps[-1] if steps else None,
            "depth_median_from_first_cam": depth_med,
            "step_normalized_median": (steps[len(steps) // 2] / depth_med
                                       if steps and depth_med else None),
            "note": "step_* 不是健康门（SfM 尺度任意；纯旋转/静止零位移本就正确）。"
                    "门判定请用 per_frame_error.py 的逐帧误差。",
        }
        log(json.dumps(res, ensure_ascii=False, default=float))

        with open(os.path.join(outdir, f"{a['tag']}_window.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=2)
        blend = os.path.join(outdir, f"{a['tag']}.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        log(f"saved {blend}")
    finally:
        clip_context.release(ctx)


main()
