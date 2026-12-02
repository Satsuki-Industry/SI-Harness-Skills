# -*- coding: utf-8 -*-
"""按**画面证据**把轨迹归属到承载面（箱盖顶面），只用这些点定承载面。

为什么需要
----------
沙漠段实测：点云里混着**沙地 / 箱体远壁 / 箱盖面**三张**近似平行**面，
纯几何判据（整片拟合、z 间隙切层、取最上层平面）**全都分不开**。
但画面里边界很清楚：**箱盖远边是一条横贯画面的强直线**（`detect_box_top.py` 检出）。

规则：在**边界帧**上，轨迹的画面 y 必须**在该 x 处的远边线之下**（含 margin），
才判为"箱盖面上的点"。可选再要求它在若干帧后仍在画面内。

用法：
  blender --background <tracked.blend> --python attribute_surface.py -- \
      --boundary <box_top_f1.json> --out <目标.blend> [--report r.json] \
      [--frame 1] [--margin 8] [--min-tracks 6] [--min-spread 0.20] \
      [--depression 6,70] [--save]
"""
import bpy
import sys
import os
import json
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plane_fit
from mathutils import Matrix, Vector


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"boundary": None, "out": None, "report": None, "frame": 1, "margin": 8.0,
         "min_tracks": 6, "min_spread": 0.20, "depression": "6,70", "save": False}
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--boundary":
            a["boundary"] = argv[i + 1]; i += 2
        elif k == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif k == "--report":
            a["report"] = argv[i + 1]; i += 2
        elif k == "--frame":
            a["frame"] = int(argv[i + 1]); i += 2
        elif k == "--margin":
            a["margin"] = float(argv[i + 1]); i += 2
        elif k == "--min-tracks":
            a["min_tracks"] = int(argv[i + 1]); i += 2
        elif k == "--min-spread":
            a["min_spread"] = float(argv[i + 1]); i += 2
        elif k == "--depression":
            a["depression"] = argv[i + 1]; i += 2
        elif k == "--save":
            a["save"] = True; i += 1
        else:
            i += 1
    return a


def main():
    a = parse_args()
    if not a["out"]:
        a["out"] = bpy.data.filepath
    dep_lo, dep_hi = [float(x) for x in a["depression"].split(",")]

    bd = json.load(open(a["boundary"], encoding="utf-8"))
    mb = bd["main_boundary"]
    x1, y1, x2, y2 = mb["x1"], mb["y1"], mb["x2"], mb["y2"]
    if x2 < x1:
        x1, y1, x2, y2 = x2, y2, x1, y1

    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    W, H = int(clip.size[0]), int(clip.size[1])
    f = a["frame"]

    def y_edge(x):
        t = 0.0 if x2 == x1 else (x - x1) / (x2 - x1)
        return y1 + t * (y2 - y1)

    tracks = [t for t in obj.tracks if getattr(t, "has_bundle", False)]
    keep, drop = [], []
    for t in tracks:
        m = next((mm for mm in t.markers if int(round(mm.frame)) == f), None)
        if m is None:
            drop.append([t.name, None, None]); continue
        u = m.co[0] * W
        v = (1.0 - m.co[1]) * H
        ye = y_edge(min(max(u, x1), x2))
        if v > ye + a["margin"]:
            keep.append(t)
        else:
            drop.append([t.name, round(u, 1), round(v, 1)])

    for t in obj.tracks:
        t.select = False
    for t in keep:
        t.select = True

    pts = [t.bundle.copy() for t in keep]
    rep = {"blend": bpy.data.filepath, "boundary": a["boundary"], "frame": f,
           "margin": a["margin"], "n_boundary_line":
               [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
           "n_tracks_total": len(tracks), "n_selected": len(keep),
           "selected": [t.name for t in keep], "dropped": drop}
    if len(pts) >= 4:
        fit = plane_fit.fit_plane(pts)
        ex = sorted(fit["extents"], reverse=True)
        cf1 = next(c for c in recon.cameras if int(c.frame) == f)
        M1 = Matrix(cf1.matrix)
        view = (M1.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        nn = fit["normal"].normalized()
        if (M1.to_translation() - fit["centroid"]).dot(nn) < 0:
            nn = -nn
        cos_vn = abs(max(-1.0, min(1.0, view.dot(nn))))
        dep = 90.0 - math.degrees(math.acos(cos_vn))
        perp = abs((M1.to_translation() - fit["centroid"]).dot(nn))
        spread = ex[1] / max(ex[0], 1e-9)
        rep["plane"] = {"n": len(pts), "planarity": round(fit["planarity_ratio"], 6),
                        "spread_pc2_over_pc1": round(spread, 6),
                        "extents": [round(v, 6) for v in fit["extents"]],
                        "normal_recon": [round(v, 6) for v in nn],
                        "depression_deg": round(dep, 4),
                        "camera_perp_dist_over_span": round(perp / max(ex[0], 1e-9), 4)}
        rep["checks"] = {"enough_tracks": len(keep) >= a["min_tracks"],
                         "spread_2d_enough": spread >= a["min_spread"],
                         "camera_looks_at_plane": dep_lo <= dep <= dep_hi}
    else:
        rep["checks"] = {"enough_tracks": False}

    print("[ATTR] " + json.dumps(rep, ensure_ascii=False, indent=1), flush=True)
    if a["report"]:
        with open(a["report"], "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if a["save"]:
        if not all(rep.get("checks", {}).values()):
            print("[ATTR] FAIL：自检未过 ⇒ 不保存", flush=True); sys.exit(9)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["out"]))
        print("[ATTR] saved -> " + os.path.abspath(a["out"]), flush=True)


main()
