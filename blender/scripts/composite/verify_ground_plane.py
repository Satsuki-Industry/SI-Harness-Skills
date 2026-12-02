# -*- coding: utf-8 -*-
"""把**定向后世界的 z=0 地面**投回某一帧，判断"定向是否真的对上了可见的地面"。

这是对 `orient_world_axis` 的**独立语义验证**：
若地面平面与可见地面一致，投出的网格会贴在可见地面上（近处稀、远处密，且落在画面下部）；
若定向错了（例如平面擦着视轴），网格会**几乎挤成一条横线**或跑到天上。

用法：
  blender --background <oriented.blend> --python verify_ground_plane.py -- \
      --frame 1 --plate <该帧的原始图.png> --out <输出图.png> [--extent 20] [--n 13]
"""
import bpy
import sys
import os
import json
import math

try:
    import cv2
    import numpy as np
except Exception:  # noqa: BLE001
    cv2 = None
    np = None
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"frame": 1, "plate": None, "out": None, "extent": 20.0, "n": 13,
         "dump_json": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--frame":
            a["frame"] = int(argv[i + 1]); i += 2
        elif argv[i] == "--plate":
            a["plate"] = argv[i + 1]; i += 2
        elif argv[i] == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif argv[i] == "--extent":
            a["extent"] = float(argv[i + 1]); i += 2
        elif argv[i] == "--n":
            a["n"] = int(argv[i + 1]); i += 2
        elif argv[i] == "--dump-json":
            a["dump_json"] = argv[i + 1]; i += 2
        else:
            i += 1
    return a


def main():
    a = parse_args()
    sc = bpy.context.scene
    cam = sc.camera
    clip = bpy.data.movieclips[0]
    W, H = int(clip.size[0]), int(clip.size[1])
    sc.frame_set(a["frame"])
    bpy.context.view_layer.update()
    C = cam.matrix_world.to_translation()
    view = (cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()

    n = a["n"]
    e = a["extent"]
    proj, hit = [], 0
    for i in range(n):
        for j in range(n):
            x = -e + 2 * e * i / (n - 1)
            y = -e + 2 * e * j / (n - 1)
            P = Vector((x, y, 0.0))
            co = world_to_camera_view(sc, cam, P)
            if co.z <= 0:
                continue
            u, v = co.x * W, (1.0 - co.y) * H
            proj.append((u, v))
            if 0 <= u < W and 0 <= v < H:
                hit += 1

    ys = [p[1] for p in proj]
    rep = {
        "frame": a["frame"], "n_grid": n, "extent": e,
        "projected_points": len(proj), "in_frame": hit,
        "proj_y_min": round(min(ys), 1) if ys else None,
        "proj_y_max": round(max(ys), 1) if ys else None,
        "proj_y_span": round(max(ys) - min(ys), 1) if ys else None,
        "camera_height_above_ground": round(C.z, 6),
        "camera_pos": [round(v, 4) for v in C],
        "view_dir": [round(v, 4) for v in view],
        "view_depression_deg": round(math.degrees(math.acos(
            max(-1.0, min(1.0, (-view).dot(Vector((0, 0, 1))))))), 4),
    }
    print("[GVERIFY] " + json.dumps(rep, ensure_ascii=False), flush=True)

    if a["dump_json"]:
        with open(a["dump_json"], "w", encoding="utf-8") as fh:
            json.dump({"frame": a["frame"], "size": [W, H], "report": rep,
                       "grid_px": [[round(u, 2), round(v, 2)] for u, v in proj]}, fh,
                      ensure_ascii=False)
        print("[GVERIFY] 投影点已 dump -> " + os.path.abspath(a["dump_json"]), flush=True)
    if cv2 is None:
        print("[GVERIFY] 没有 cv2，只出数值", flush=True)
    if a["plate"] and a["out"] and cv2 is not None:
        img = cv2.imdecode(np.fromfile(a["plate"], dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            print("[GVERIFY] 读不到 --plate", flush=True)
        else:
            for (u, v) in proj:
                cv2.circle(img, (int(round(u)), int(round(v))), 5, (0, 0, 255), -1,
                           cv2.LINE_AA)
            cv2.putText(img, f"ground z=0 grid ({n}x{n}, +/-{e:g})  "
                             f"view depression {rep['view_depression_deg']:.2f} deg",
                        (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2,
                        cv2.LINE_AA)
            ok, buf = cv2.imencode(".png", img)
            with open(a["out"], "wb") as fh:
                fh.write(buf.tobytes())
            print("[GVERIFY] 图 -> " + os.path.abspath(a["out"]), flush=True)


main()
