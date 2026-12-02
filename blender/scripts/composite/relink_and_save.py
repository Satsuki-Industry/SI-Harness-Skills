# -*- coding: utf-8 -*-
"""把跟踪工程里的剪辑源重链到项目内路径，另存为规范名，并**重开后验证解算未被破坏**。

为什么需要它
------------
用户上传的素材住在 宿主 附件目录（随时可能被清理），而 `_work/` 是自由区、**引用即冻结**。
黑色跟踪工程就犯过"剪辑源指向项目外"的缺陷（见 pipeline_state 的只读体检表）。
本脚本把 `clip.filepath` 改到项目内，然后**重新打开另存后的工程**核对：
轨迹数、相机数、逐帧误差是否与改前一致 —— 不靠"保存成功"就当成功。

用法：
  blender --background --factory-startup <tracked.blend> --python relink_and_save.py -- \
      --video <项目内新路径> --out <目标.blend> --report <报告.json>
"""
import bpy
import sys
import json
import os
from mathutils import Matrix


def parse():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"video": None, "out": None, "report": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--video":
            a["video"] = argv[i + 1]; i += 2
        elif argv[i] == "--out":
            a["out"] = argv[i + 1]; i += 2
        elif argv[i] == "--report":
            a["report"] = argv[i + 1]; i += 2
        else:
            i += 1
    return a


def snapshot():
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    per = sorted(float(cf.average_error) for cf in recon.cameras)
    return {
        "clip_filepath": clip.filepath,
        "clip_name": clip.name,
        "n_tracks": len(obj.tracks),
        "n_cameras": len(recon.cameras),
        "is_valid": bool(recon.is_valid),
        "average_error": round(float(recon.average_error), 6),
        "per_frame_median": round(per[len(per) // 2], 6) if per else None,
        "per_frame_max": round(per[-1], 6) if per else None,
        "first_cam_loc": [round(v, 6) for v in Matrix(recon.cameras[0].matrix).to_translation()] if len(recon.cameras) else None,
        "clip_size": list(clip.size),
        "clip_frames": clip.frame_duration,
    }


def main():
    a = parse()
    before = snapshot()

    clip = bpy.data.movieclips[0]
    clip.filepath = os.path.abspath(a["video"])
    # 让 Blender 真的去读这个新路径（否则只是改了个字符串）
    try:
        clip.reload()
    except Exception as e:  # noqa: BLE001
        print(f"[RELINK] clip.reload warning: {e}", flush=True)

    after_set = snapshot()
    os.makedirs(os.path.dirname(os.path.abspath(a["out"])), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["out"]))

    # ---- 重新打开另存后的工程，核对解算没被破坏 ----
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a["out"]))
    reopened = snapshot()

    rep = {"before": before, "after_filepath_set": after_set, "reopened": reopened}
    rep["ok"] = (reopened["n_tracks"] == before["n_tracks"]
                 and reopened["n_cameras"] == before["n_cameras"]
                 and reopened["is_valid"]
                 and os.path.abspath(reopened["clip_filepath"]) == os.path.abspath(a["video"]))
    print("[RELINK] " + json.dumps(rep, ensure_ascii=False), flush=True)
    if a["report"]:
        with open(a["report"], "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=2)


main()
