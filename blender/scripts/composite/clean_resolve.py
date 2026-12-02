"""
clean_resolve.py —— 按"上一次解的逐轨迹误差"剔除坏轨迹后重解

⚠️ 认识论警告（skill 与外部复核都强调过）：
   用**失败解**的误差去清洗是循环论证 —— 解本身错了，误差排序就没有意义。
   只有在**已经有一个可用的解**（本项目 V1_4 = 2.97 px）时，
   用它来剔除**极端离群轨迹**（几十 px 那种）才是合理的。
   本脚本会把清洗前后的指标一起打印出来，便于判断是否真的改善。

用法：
  blender --background <tracked.blend> --python clean_resolve.py -- \
      --outdir <目录> --tag c1 --drop-over 5.0 [--reframe 1,380]
"""

import bpy
import sys
import os
import json
from mathutils import Matrix


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"outdir": None, "tag": "clean", "drop_over": None, "reframe": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--outdir": a["outdir"] = argv[i + 1]; i += 2
        elif argv[i] == "--tag": a["tag"] = argv[i + 1]; i += 2
        elif argv[i] == "--drop-over": a["drop_over"] = float(argv[i + 1]); i += 2
        elif argv[i] == "--reframe":
            a["reframe"] = [int(x) for x in argv[i + 1].split(",")]; i += 2
        else: i += 1
    if not a["outdir"] or a["drop_over"] is None:
        print("ARGS_ERROR: --outdir / --drop-over required"); sys.exit(2)
    return a


def main():
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)

    _here = os.path.dirname(os.path.abspath(__file__))
    for _p in (_here, os.path.expanduser(r"<生效库>/blender/scripts/composite")):
        if os.path.exists(os.path.join(_p, "clip_context.py")):
            sys.path.insert(0, _p)
            break
    import clip_context

    clip = bpy.data.movies if False else bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    before_n = len(obj.tracks)
    before_err = float(obj.reconstruction.average_error) \
        if obj.reconstruction.is_valid else None

    ctx = clip_context.acquire(clip)
    if ctx is None:
        print("[CLR] cannot build clip context"); sys.exit(3)

    try:
        # ---- 按名字剔除坏轨迹（绝不用 id()）----
        victims = [t.name for t in obj.tracks
                   if float(t.average_error) > a["drop_over"]]
        names = set(victims)
        for t in obj.tracks:
            t.select = t.name in names
        with bpy.context.temp_override(**ctx):
            bpy.ops.clip.delete_track()
        after_n = len(obj.tracks)
        print(f"[CLR] drop err>{a['drop_over']}: {before_n} -> {after_n} "
              f"(selected {len(names)}, deleted {before_n - after_n})", flush=True)

        # ---- 清旧解 ----
        with bpy.context.temp_override(**ctx):
            bpy.ops.clip.clear_solution()
        n_cam0 = len(obj.reconstruction.cameras)
        print(f"[CLR] cleared old solution: cameras={n_cam0}", flush=True)
        if n_cam0 != 0:
            print("[CLR] FATAL: clear_solution 未生效"); sys.exit(6)

        # ---- 限制窗口：mute 窗口外 marker ----
        if a["reframe"]:
            lo, hi = a["reframe"]
            n_muted = 0
            for t in obj.tracks:
                for m in t.markers:
                    if not (lo <= int(m.frame) <= hi):
                        m.mute = True
                        n_muted += 1
            print(f"[CLR] muted {n_muted} out-of-window markers", flush=True)

        for t in obj.tracks:
            t.select = True
        err = None
        try:
            with bpy.context.temp_override(**ctx):
                bpy.ops.clip.solve_camera()
        except Exception as e:
            err = f"{type(e).__name__}: {e}"

        recon = obj.reconstruction
        if err is not None or len(recon.cameras) == 0:
            print("[CLR] FAIL " + json.dumps(
                {"solve_exception": err, "n_cameras": len(recon.cameras)},
                ensure_ascii=False), flush=True)
            sys.exit(7)

        cams = sorted(int(cf.frame) for cf in recon.cameras)
        per = sorted(float(cf.average_error) for cf in recon.cameras)
        res = {
            "tag": a["tag"], "drop_over": a["drop_over"],
            "tracks_before": before_n, "tracks_after": after_n,
            "err_before": before_err,
            "global_average": round(float(recon.average_error), 4),
            "n_cameras": len(cams),
            "cam_range": [cams[0], cams[-1]],
            "per_camera_median": round(per[len(per) // 2], 4),
            "per_camera_max": round(per[-1], 4),
        }
        print("[CLR] " + json.dumps(res, ensure_ascii=False), flush=True)
        with open(os.path.join(outdir, f"{a['tag']}_summary.json"), "w",
                  encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, f"{a['tag']}.blend"))
        print(f"[CLR] saved {a['tag']}.blend", flush=True)
    finally:
        clip_context.release(ctx)


main()
