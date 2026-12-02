"""
渲染参数一致性校验

把当前 .blend 的设置与「用户常用渲染参数」（`00_SPEC/02-用户常用渲染参数.json`）
逐项对比，报告差异。

`project-conventions` v1.5 起该文件在 `00_SPEC/`；**迁移前的老项目在 `00_docs/`** ——
用 `--spec` 显式指定，不要写死。

为什么需要
----------
用户 2026-09-23 明确要求：**Agent 的设置应与用户常用渲染参数一致，
不要另搞一套**。我此前多次擅自改动（view_transform → Standard、
clip colorspace → sRGB、漏配 OptiX GPU），每次都导致返工。

本脚本是那条纪律的**机器执行**：产出 .blend 前后各跑一次。

用法：
  blender --background <blend> \
    --python check_consistency.py -- \
    --spec 00_SPEC/02-用户常用渲染参数.json \
    [--json-out <报告路径>]
"""

import bpy
import json
import os
import sys


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"spec": None, "json_out": None}
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k:
            i += 1
            continue
        if k == "--spec": a["spec"] = argv[i + 1]; i += 2
        elif k == "--json-out": a["json_out"] = argv[i + 1]; i += 2
        else: i += 1
    if not a["spec"]:
        print("ARGS_ERROR: --spec required"); sys.exit(2)
    return a


def log(m):
    print(f"[C] {m}", flush=True)


def main():
    a = parse_args()
    sp = os.path.abspath(a["spec"])
    with open(sp, encoding="utf-8") as f:
        spec = json.load(f)

    sc = bpy.context.scene
    diffs = []      # (分类, 项, 期望, 实际)
    checked = 0

    def cmp(cat, item, expect, actual):
        nonlocal checked
        checked += 1
        same = False
        try:
            if isinstance(expect, float) or isinstance(actual, float):
                same = abs(float(expect) - float(actual)) < 1e-6
            else:
                same = (expect == actual)
        except Exception:
            same = False
        if not same:
            diffs.append({"category": cat, "item": item,
                          "expected": expect, "actual": actual})

    # ---- 色彩管理 ----
    cm = spec.get("colour_management", {})
    if "view_transform" in cm:
        cmp("色彩管理", "view_transform", cm["view_transform"],
            sc.view_settings.view_transform)
    if "look" in cm:
        cmp("色彩管理", "look", cm["look"], sc.view_settings.look)
    if "exposure" in cm:
        cmp("色彩管理", "exposure", cm["exposure"], sc.view_settings.exposure)
    if "gamma" in cm:
        cmp("色彩管理", "gamma", cm["gamma"], sc.view_settings.gamma)
    if "display_device" in cm:
        cmp("色彩管理", "display_device", cm["display_device"],
            sc.display_settings.display_device)
    if "sequencer_colorspace" in cm:
        try:
            cmp("色彩管理", "sequencer_colorspace",
                cm["sequencer_colorspace"],
                sc.sequencer_colorspace_settings.name)
        except Exception:
            pass
    # 视频加载色彩空间（每个 clip 都查）
    if "video_load_colorspace" in cm:
        if not bpy.data.movieclips:
            diffs.append({"category": "色彩管理", "item": "video_load_colorspace",
                          "expected": cm["video_load_colorspace"],
                          "actual": "(无 MovieClip)"})
            checked += 1
        for c in bpy.data.movieclips:
            cmp("色彩管理", f"clip[{c.name}].colorspace",
                cm["video_load_colorspace"], c.colorspace_settings.name)

    # ---- 引擎 / GPU ----
    re_ = spec.get("render_engine", {})
    if "engine" in re_:
        cmp("引擎", "engine", re_["engine"], sc.render.engine)
    if sc.render.engine == "CYCLES":
        if "device" in re_:
            cmp("引擎", "cycles.device", re_["device"],
                str(getattr(sc.cycles, "device", "N/A")))
        if "compute_device_type" in re_:
            prefs = bpy.context.preferences.addons.get("cycles")
            actual = (prefs.preferences.compute_device_type if prefs else "N/A")
            cmp("引擎", "compute_device_type", re_["compute_device_type"], actual)

    # ---- 采样 ----
    for k, v in spec.get("cycles_sampling", {}).items():
        if k.startswith("_"):
            continue
        if hasattr(sc.cycles, k):
            cmp("采样", f"cycles.{k}", v, getattr(sc.cycles, k))

    # ---- 光程 ----
    for k, v in spec.get("cycles_bounces", {}).items():
        if k.startswith("_"):
            continue
        if hasattr(sc.cycles, k):
            cmp("光程", f"cycles.{k}", v, getattr(sc.cycles, k))

    # ---- 高级 ----
    for k, v in spec.get("cycles_advanced", {}).items():
        if k.startswith("_"):
            continue
        if hasattr(sc.cycles, k):
            cmp("高级", f"cycles.{k}", v, getattr(sc.cycles, k))

    # ---- 输出 ----
    ro = spec.get("render_output", {})
    if "resolution" in ro:
        cmp("输出", "resolution_x", ro["resolution"][0], sc.render.resolution_x)
        cmp("输出", "resolution_y", ro["resolution"][1], sc.render.resolution_y)
    if "resolution_percentage" in ro:
        cmp("输出", "resolution_percentage", ro["resolution_percentage"],
            sc.render.resolution_percentage)
    # ⚠️ fps 不在这里比 —— 见下面的"时序"段。
    #    fps **不是跨项目偏好**，而是"必须等于源素材 clip 的 fps"的逐项目不变量。
    #    用户原始工程写着 60，而 clip 是 24 fps（Camera Solver 按帧号取数据所以
    #    位置能对上，但按 60 fps 出片会让动作快 2.5 倍）。
    #    用户 2026-09-24 确认改为 24。这个比较必须对着 clip 做，不是对着规范做。
    if "film_transparent" in ro:
        cmp("输出", "film_transparent", ro["film_transparent"],
            sc.render.film_transparent)

    # ---- 时序：必须与源素材 clip 一致（逐项目不变量）----
    # 帧范围同理：必须覆盖整个 clip，否则整段导出会缺帧
    clips = list(bpy.data.movieclips)
    if clips:
        cl = clips[0]
        if cl.fps:
            cmp("时序", "scene.fps == clip.fps", float(cl.fps), float(sc.render.fps))
        if cl.frame_duration:
            cmp("时序", "frame_start", 1, sc.frame_start)
            cmp("时序", "frame_end", int(cl.frame_duration), sc.frame_end)
    else:
        print("[C] （场景里没有 movieclip，跳过时序检查）")

    # ---- World ----
    wspec = spec.get("world", {})
    w = sc.world
    if wspec and w and w.use_nodes:
        bgs = [n for n in w.node_tree.nodes if n.type == "BACKGROUND"]
        if "background_strength" in wspec and bgs:
            cmp("World", "background_strength", wspec["background_strength"],
                round(float(bgs[0].inputs["Strength"].default_value), 6))
        if "env_texture" in wspec:
            envs = [n for n in w.node_tree.nodes if n.type == "TEX_ENVIRONMENT"]
            actual = envs[0].image.name if (envs and envs[0].image) else None
            cmp("World", "env_texture", wspec["env_texture"], actual)

    # ---- 报告 ----
    log(f"检查项 {checked} 个 | 差异 {len(diffs)} 处")
    if diffs:
        log("=== 与用户常用参数不一致 ===")
        for d in diffs:
            log(f"  [{d['category']}] {d['item']}: "
                f"期望={d['expected']!r} 实际={d['actual']!r}")
        log("→ 按 00_SPEC/02-用户常用渲染参数.json 统一，不要另搞一套")
    else:
        log("✅ 全部一致")

    out = {"blend": bpy.data.filepath, "spec": sp, "checked": checked,
           "n_diffs": len(diffs), "diffs": diffs,
           "verdict": "CONSISTENT" if not diffs else "INCONSISTENT"}

    # 环境性差异单独归类：这些存在**偏好**里，不在 .blend 内。
    # 用 --factory-startup 启动时必然与用户偏好不同，
    # 但这不代表 .blend 文件本身不一致（渲染前显式配 GPU 即可）。
    ENV_ITEMS = {"compute_device_type"}
    env_diffs = [d for d in diffs if d["item"] in ENV_ITEMS]
    file_diffs = [d for d in diffs if d["item"] not in ENV_ITEMS]
    out["file_level_diffs"] = file_diffs
    out["env_level_diffs"] = env_diffs
    out["verdict"] = ("CONSISTENT" if not file_diffs
                      else "INCONSISTENT")

    if env_diffs:
        log("=== 环境性差异（存在偏好里，不在 .blend 内）===")
        for d in env_diffs:
            log(f"  [{d['category']}] {d['item']}: "
                f"期望={d['expected']!r} 实际={d['actual']!r}")
        log("  → 这是 --factory-startup 加载默认偏好所致；"
            "渲染脚本会在渲染前显式配置 GPU，不影响产物质量")

    log(f"文件级差异: {len(file_diffs)} 处 | 环境级差异: {len(env_diffs)} 处")
    log(f"结论: {out['verdict']}")
    if file_diffs:
        log("=== 与用户常用参数不一致（文件级，需修）===")
        for d in file_diffs:
            log(f"  [{d['category']}] {d['item']}: "
                f"期望={d['expected']!r} 实际={d['actual']!r}")
        log("→ 按 00_SPEC/02-用户常用渲染参数.json 统一，不要另搞一套")
    elif not env_diffs:
        log("✅ 全部一致")

    if a["json_out"]:
        with open(a["json_out"], "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        log(f"报告 -> {a['json_out']}")
    log("DONE")


main()
