"""
analyze_track_error.py —— 轨迹误差 vs 深度分桶

用途：解算某一段误差特别高时，判断是"近处点烂"还是"远处点烂"，
还是"少数坏轨迹"拖累。这决定该去重选点还是换路线。

用法：
  blender --background <tracked.blend> --python analyze_track_error.py -- \
      [--out j.json] [--frames-lo 51] [--frames-hi 175]
"""

import bpy
import sys
import json
from mathutils import Matrix


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    out = None
    flo, fhi = 51, 175
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            out = argv[i + 1]; i += 2
        elif argv[i] == "--frames-lo":
            flo = int(argv[i + 1]); i += 2
        elif argv[i] == "--frames-hi":
            fhi = int(argv[i + 1]); i += 2
        else:
            i += 1

    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    cams = sorted(((int(cf.frame), Matrix(cf.matrix).to_translation())
                   for cf in recon.cameras), key=lambda x: x[0])
    if not cams:
        print("[ATE] no cameras"); sys.exit(8)
    cam_centroid = sum((c[1] for c in cams), start=cams[0][1] * 0) / len(cams)

    rows = []
    for t in obj.tracks:
        if not t.has_bundle:
            continue
        frames = [int(m.frame) for m in t.markers if not m.mute]
        if not frames:
            continue
        d = (t.bundle - cam_centroid).length
        # 该轨迹是否触及坏块
        in_bad = any(flo <= f <= fhi for f in frames)
        rows.append({"name": t.name, "err": float(t.average_error),
                     "dist": float(d), "len": len(frames),
                     "fmin": min(frames), "fmax": max(frames),
                     "touches_bad": in_bad})

    if not rows:
        print("[ATE] no bundled tracks"); sys.exit(8)

    errs = sorted(r["err"] for r in rows)
    n = len(errs)

    def q(a, p):
        return a[min(len(a) - 1, int(len(a) * p))]

    # 深度分桶
    ds = sorted(r["dist"] for r in rows)
    edges = [q(ds, p) for p in (0.2, 0.4, 0.6, 0.8)]
    buckets = []
    prev = -1e18
    for e in edges + [1e18]:
        sel = [r for r in rows if prev < r["dist"] <= e]
        if sel:
            se = sorted(r["err"] for r in sel)
            buckets.append({
                "dist_range": [round(max(prev, 0), 4), round(e, 4)
                               if e < 1e17 else "inf"],
                "n_tracks": len(sel),
                "err_median": round(se[len(se) // 2], 4),
                "err_p90": round(q(se, 0.9), 4),
                "err_max": round(se[-1], 4),
            })
        prev = e

    res = {
        "blend": bpy.data.filepath,
        "n_bundled_tracks": n,
        "bad_block": [flo, fhi],
        "track_error_px": {
            "median": round(q(errs, 0.5), 4),
            "p75": round(q(errs, 0.75), 4),
            "p90": round(q(errs, 0.9), 4),
            "p99": round(q(errs, 0.99), 4),
            "max": round(errs[-1], 4),
            "n_over_1": sum(1 for e in errs if e > 1),
            "n_over_2": sum(1 for e in errs if e > 2),
            "n_over_5": sum(1 for e in errs if e > 5),
            "n_over_20": sum(1 for e in errs if e > 20),
        },
        "depth_buckets": buckets,
        "touches_bad_block": {
            "n": sum(1 for r in rows if r["touches_bad"]),
            "err_median": round(sorted(r["err"] for r in rows
                                       if r["touches_bad"])[
                max(0, sum(1 for r in rows if r["touches_bad"]) // 2)], 4)
            if any(r["touches_bad"] for r in rows) else None,
            "err_median_others": round(sorted(r["err"] for r in rows
                                              if not r["touches_bad"])[
                max(0, sum(1 for r in rows if not r["touches_bad"]) // 2)], 4)
            if any(not r["touches_bad"] for r in rows) else None,
        },
        "worst_10_tracks": sorted(rows, key=lambda r: -r["err"])[:10],
    }
    print("[ATE] " + json.dumps(res, ensure_ascii=False, default=str), flush=True)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2, default=str)


main()
