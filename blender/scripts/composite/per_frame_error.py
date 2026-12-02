"""
per_frame_error.py —— 逐帧相机重投影误差分布（判门必用）

为什么必须看逐帧
----------------
`reconstruction.average_error` 是**全局平均**：
- 同一批轨迹，整片一起解 → 68.5 px（烂）；只在窗口内解 → 1.65 px（好）。
- 实测还出现过"627/627 帧全覆盖、100% 覆盖"，而逐帧拆开只有前 50 帧 ~2 px，
  其余 100–180 px。**覆盖率不等于解算正确，全局平均会把坏段落摊平。**

口径说明（重要，别误读）
------------------------
本脚本读的是 `MovieReconstructedCamera.average_error`，即
**"每帧的平均重投影误差"这个量在帧间的中位/最大**，
**不是**"每帧里所有 marker 误差的中位"。两者不是一回事。

健康门不要用相机步长
--------------------
⚠️ **不要用 `step_median > 0` 之类的固定位移阈值当健康门**：
SfM 的尺度是任意的，纯旋转/静止素材的零位移**本来就是正确答案**。
判门用本脚本的逐帧误差 + 留出点 + 几何检查；步长只作诊断。

用法：
  blender --background <tracked.blend> --python per_frame_error.py -- \
      [--out <json>] [--window <lo,hi>] [--max-px 2.0]

退出码：0 = 有相机且已产出报告；8 = 没有任何相机（FAIL，不算通过）
"""

import bpy
import sys
import json


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    out = None
    win = None
    max_px = 2.0
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            out = argv[i + 1]; i += 2
        elif argv[i] == "--window":
            win = [int(x) for x in argv[i + 1].split(",")]; i += 2
        elif argv[i] == "--max-px":
            max_px = float(argv[i + 1]); i += 2
        else:
            i += 1

    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction

    per = {}
    for cf in recon.cameras:
        per[int(cf.frame)] = float(cf.average_error)

    # 每帧的有效 marker 数（注意：这是"有没有观测"，不是"解对不对"）
    mk = {}
    for t in obj.tracks:
        for m in t.markers:
            if not m.mute:
                f = int(m.frame)
                mk[f] = mk.get(f, 0) + 1

    fstart = clip.frame_start
    fend = clip.frame_start + clip.frame_duration - 1
    lo, hi = (win if win else [fstart, fend])
    lo = max(lo, fstart); hi = min(hi, fend)

    if not per:
        res = {"blend": bpy.data.filepath, "status": "FAIL",
               "reason": "reconstruction 里没有任何相机",
               "requested_window": [lo, hi]}
        print("[PFE] " + json.dumps(res, ensure_ascii=False), flush=True)
        if out:
            with open(out, "w", encoding="utf-8") as f:
                json.dump(res, f, ensure_ascii=False, indent=2)
        sys.exit(8)

    vals = sorted(per.values())
    in_win = [f for f in range(lo, hi + 1) if f in per]
    missing = [f for f in range(lo, hi + 1) if f not in per]

    # 连续超限段
    over = [f for f in in_win if per[f] > max_px]
    runs = []
    if over:
        s = p = over[0]
        for f in over[1:]:
            if f == p + 1:
                p = f
            else:
                runs.append([s, p]); s = p = f
        runs.append([s, p])
    runs.sort(key=lambda r: -(r[1] - r[0]))

    def pct(arr, q):
        return arr[min(len(arr) - 1, int(len(arr) * q))] if arr else None

    span = hi - lo + 1
    mkvals = sorted(mk.get(f, 0) for f in range(lo, hi + 1))

    res = {
        "blend": bpy.data.filepath,
        "status": "OK",
        "requested_window": [lo, hi],
        "n_cameras_total": len(per),
        "cam_range": [min(per), max(per)],
        "n_cameras_in_window": len(in_win),
        "window_span": span,
        "coverage_in_window": round(len(in_win) / float(span), 4),
        # ⚠️ 口径：这是"每帧平均重投影误差"的跨帧统计
        "per_camera_error_px": {
            "min": round(vals[0], 4),
            "p25": round(pct(vals, 0.25), 4),
            "median": round(pct(vals, 0.5), 4),
            "p75": round(pct(vals, 0.75), 4),
            "p95": round(pct(vals, 0.95), 4),
            "max": round(vals[-1], 4),
            "global_average": round(float(recon.average_error), 4),
        },
        "threshold_px": max_px,
        "frames_over_threshold": len(over),
        "frames_over_threshold_runs": runs[:20],
        "missing_frames": missing[:400],
        "missing_count": len(missing),
        "markers_per_frame_min": mkvals[0] if mkvals else 0,
        "markers_per_frame_median": mkvals[len(mkvals) // 2] if mkvals else 0,
        "per_frame": [{"frame": f, "error_px": round(per[f], 6),
                       "markers": mk.get(f, 0)} for f in in_win],
        "note": "per_camera_error_px 是'每帧平均重投影误差'的跨帧统计，"
                "不是'每帧内 marker 误差中位'。缺相机帧是 FAIL/待补，不是 0 误差。"
                "不要用相机步长当健康门。",
    }
    print("[PFE] " + json.dumps({k: v for k, v in res.items() if k != "per_frame"},
                                ensure_ascii=False), flush=True)
    step = 25
    print("[PFE] 每 25 帧：mean / max（相机重投影误差 px）", flush=True)
    for s in range(lo, hi + 1, step):
        e = min(hi, s + step - 1)
        seg = [per[f] for f in range(s, e + 1) if f in per]
        if not seg:
            print(f"[PFE]   {s:>4}-{e:<4} (无相机)", flush=True)
            continue
        m = sum(seg) / len(seg)
        print(f"[PFE]   {s:>4}-{e:<4} mean={m:>9.3f} max={max(seg):>9.3f} "
              f"{'#' * min(60, int(m))}", flush=True)

    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)


main()
