"""
export_path.py —— 从已解算的 .blend 导出相机路径 CSV + 汇总摘要

用法：
  blender --background <tracked.blend> --python export_path.py -- \
      --out <csv路径> [--json <json路径>]
"""

import bpy
import sys
import os
import csv
import json
import math
from mathutils import Matrix


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    out = json_out = None
    i = 0
    while i < len(argv):
        if argv[i] == "--out": out = argv[i + 1]; i += 2
        elif argv[i] == "--json": json_out = argv[i + 1]; i += 2
        else: i += 1
    if not out:
        print("ARGS_ERROR: --out required"); sys.exit(2)

    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    if not recon.is_valid or len(recon.cameras) == 0:
        print("[EXP] invalid reconstruction"); sys.exit(3)

    rows = []
    for cf in recon.cameras:
        M = Matrix(cf.matrix)
        loc = M.to_translation()
        rot = M.to_euler("XYZ")
        rows.append({
            "frame": int(cf.frame),
            "loc_x": round(loc.x, 6), "loc_y": round(loc.y, 6), "loc_z": round(loc.z, 6),
            "rot_x_deg": round(math.degrees(rot.x), 6),
            "rot_y_deg": round(math.degrees(rot.y), 6),
            "rot_z_deg": round(math.degrees(rot.z), 6),
            "reproj_error_px": round(float(cf.average_error), 6),
        })
    rows.sort(key=lambda r: r["frame"])

    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    errs = sorted(r["reproj_error_px"] for r in rows)
    steps = []
    for a, b in zip(rows, rows[1:]):
        d = math.sqrt((b["loc_x"] - a["loc_x"]) ** 2 + (b["loc_y"] - a["loc_y"]) ** 2 +
                      (b["loc_z"] - a["loc_z"]) ** 2)
        steps.append(d)
    steps.sort()

    summary = {
        "blend": bpy.data.filepath,
        "n_cameras": len(rows),
        "frame_range": [rows[0]["frame"], rows[-1]["frame"]],
        "focal_length_mm": round(float(clip.tracking.camera.focal_length), 3),
        "sensor_width": float(clip.tracking.camera.sensor_width),
        "ground_truth_scale": "无（解算尺度是任意的；未做世界尺度标定）",
        "reproj_error_px": {
            "global_average": round(float(recon.average_error), 4),
            "per_camera_median": round(errs[len(errs) // 2], 4),
            "per_camera_max": round(errs[-1], 4),
        },
        "camera_step_per_frame": {
            "median": round(steps[len(steps) // 2], 6) if steps else None,
            "max": round(steps[-1], 6) if steps else None,
        },
        "track_count": len(obj.tracks),
    }
    print("[EXP] " + json.dumps(summary, ensure_ascii=False), flush=True)
    if json_out:
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"[EXP] wrote {out}", flush=True)


main()
