"""
修正色彩空间：**视频加载** 与 **渲染色彩管理** 都统一为 ACES 1.3

用户 2026-09-23 明确要求
------------------------
> "我色彩管理里面设的是标准。那视频加载和色彩管理里面都应该是 aces1.3。
>  另外，不要搞不一样的设置，你的设置应该和我常用的渲染参数一致。"

两个独立设置，取值应一致：

| 设置 | 位置 | 目标值 |
|---|---|---|
| 视频加载色彩空间 | `clip.colorspace_settings.name` | `ACES 1.3 sRGB` |
| 渲染视图变换 | `scene.view_settings.view_transform` | `ACES 1.3` |

我此前犯过的两类错误：
- 把 `view_transform` 擅自改成 `Standard`
- 把 `clip.colorspace_settings` 擅自改成 `sRGB`

**两者都是"另搞一套设置"，违反用户要求。**

用法：
  blender --background <blend> \
    --python fix_colorspace.py -- \
    [--video-colorspace "ACES 1.3 sRGB"] [--view-transform "ACES 1.3"] \
    [--save <输出blend>] [--dry]
"""

import bpy
import os
import sys


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"video_colorspace": "ACES 1.3 sRGB", "view_transform": "ACES 1.3",
         "save": None, "dry": False}
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k:
            i += 1
            continue
        if k == "--video-colorspace": a["video_colorspace"] = argv[i + 1]; i += 2
        elif k == "--view-transform": a["view_transform"] = argv[i + 1]; i += 2
        elif k == "--save": a["save"] = argv[i + 1]; i += 2
        elif k == "--dry": a["dry"] = True; i += 1
        else: i += 1
    return a


def log(m):
    print(f"[FIX] {m}", flush=True)


def main():
    a = parse_args()
    sc = bpy.context.scene

    # ---------- 修正 1：视频加载色彩空间 ----------
    log("=== 修正 1：视频加载色彩空间 ===")
    changed = 0
    for c in bpy.data.movieclips:
        old = c.colorspace_settings.name
        if old == a["video_colorspace"]:
            log(f"  clip {c.name}: 已是 {old!r}，无需改")
            continue
        if not a["dry"]:
            try:
                c.colorspace_settings.name = a["video_colorspace"]
            except Exception as e:
                log(f"  clip {c.name}: 设置失败 {e}"); continue
        log(f"  clip {c.name}: {old!r} -> {a['video_colorspace']!r}")
        changed += 1

    for im in bpy.data.images:
        if im.source not in ("MOVIE", "SEQUENCE"):
            continue
        old = im.colorspace_settings.name
        if old == a["video_colorspace"]:
            continue
        if not a["dry"]:
            try:
                im.colorspace_settings.name = a["video_colorspace"]
            except Exception as e:
                log(f"  image {im.name}: 设置失败 {e}"); continue
        log(f"  image {im.name}: {old!r} -> {a['video_colorspace']!r}")
        changed += 1
    log(f"  共修改 {changed} 处")

    # ---------- 修正 2：渲染视图变换 ----------
    log("=== 修正 2：渲染视图变换（view_transform）===")
    avail = [i.identifier for i in
             bpy.types.ColorManagedViewSettings.bl_rna
             .properties["view_transform"].enum_items] \
        if hasattr(bpy.types, "ColorManagedViewSettings") else []
    cur = sc.view_settings.view_transform
    log(f"  当前: {cur!r} | 目标: {a['view_transform']!r}")
    if avail:
        log(f"  可用视图变换: {avail}")
    if cur == a["view_transform"]:
        log("  已是目标值，无需改")
    elif not a["dry"]:
        try:
            sc.view_settings.view_transform = a["view_transform"]
            log(f"  已改为 {sc.view_settings.view_transform!r}")
        except Exception as e:
            log(f"  设置失败: {e}")

    log("=== 修正后状态 ===")
    for c in bpy.data.movieclips:
        log(f"  clip colorspace : {c.colorspace_settings.name!r}")
    log(f"  view_transform  : {sc.view_settings.view_transform!r}")
    log(f"  look            : {sc.view_settings.look!r}")
    log(f"  display_device  : {sc.display_settings.display_device!r}")
    log(f"  engine          : {sc.render.engine}")

    if a["save"] and not a["dry"]:
        p = os.path.abspath(a["save"])
        bpy.ops.wm.save_as_mainfile(filepath=p)
        log(f"已保存 -> {p} (存在: {os.path.exists(p)})")
    log("DONE")


main()
