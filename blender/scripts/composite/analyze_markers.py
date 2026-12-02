"""
analyze_markers.py —— 逐帧 marker 覆盖诊断

用途：解算只覆盖了片子的一段时，找出“到底哪几帧几乎没有点”。
track3.py 的报告只给了 min/median/max，看不出缺口位置。

用法：
  blender --background <tracked.blend> --python analyze_markers.py -- [--out <json>]
"""

import bpy
import sys
import os
import json


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    out = None
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            out = argv[i + 1]; i += 2
        else:
            i += 1

    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    fstart = clip.frame_start
    fend = clip.frame_start + clip.frame_duration - 1

    per_frame = {}
    for t in obj.tracks:
        for m in t.markers:
            f = int(m.frame)
            per_frame[f] = per_frame.get(f, 0) + 1

    cams = set(int(cf.frame) for cf in obj.reconstruction.cameras)

    counts = [(f, per_frame.get(f, 0)) for f in range(fstart, fend + 1)]
    vals = sorted(c for _, c in counts)
    res = {
        "blend": bpy.data.filepath,
        "n_tracks": len(obj.tracks),
        "n_cameras": len(cams),
        "markers_min": vals[0], "markers_p5": vals[len(vals) // 20],
        "markers_median": vals[len(vals) // 2], "markers_max": vals[-1],
        "frames_below_8": [f for f, c in counts if c < 8],
        "frames_below_20": [f for f, c in counts if c < 20],
        "cam_range": [min(cams), max(cams)] if cams else None,
    }

    # 每 25 帧一桶，看分布
    buckets = []
    step = 25
    for s in range(fstart, fend + 1, step):
        e = min(fend, s + step - 1)
        seg = [per_frame.get(f, 0) for f in range(s, e + 1)]
        buckets.append({"range": [s, e], "min": min(seg),
                        "median": sorted(seg)[len(seg) // 2], "max": max(seg),
                        "n_cam": sum(1 for f in range(s, e + 1) if f in cams)})
    res["buckets_25"] = buckets

    print("[AM] " + json.dumps({k: v for k, v in res.items() if k != "buckets_25"},
                              ensure_ascii=False), flush=True)
    print("[AM] buckets (range, min, median, max, n_cam):", flush=True)
    for b in buckets:
        print(f"[AM]   {b['range'][0]:>4}-{b['range'][1]:<4} "
              f"min={b['min']:<5} med={b['median']:<5} max={b['max']:<5} "
              f"cam={b['n_cam']}/{b['range'][1] - b['range'][0] + 1}", flush=True)

    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)


main()
