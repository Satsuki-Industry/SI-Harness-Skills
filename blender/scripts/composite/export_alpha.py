"""
输出步骤 之 1：导出透明背景序列帧（当前可用版本）

背景
----
本文件（`product_placed_v1.blend`）的合成组 `Tracking Setup.003` **已经是正确状态**：

    Render Layers.Image -> Group Output.Image
    Render Layers.Image -> Viewer.Image
    Render Layers.Image -> File Output.002._####

即 `Render Layers` 直连输出，`Alpha Over.001` 已被绕过。
**不需要（也不应该）再改接线** —— 保持原样即可得到透明输出。

实测（2026-09-23 21:08）：
  以该状态渲染第 13 帧 → 透明占比 91.7%，alpha 范围 [0, 255] ✅

因此本脚本只做三件事：
  1. 把 File Output 节点的 `directory` 指向 outdir、`file_name` 设为指定前缀
     （**产物由该节点写出，不走 `render.filepath`**）
  2. 确保 `film_transparent=True`
  3. 渲染指定帧

⚠️ **必须用 CYCLES**（决定性实测，2026-09-23）
--------------------------------------------
同一场景、同一合成器接线、同一帧，只换引擎：

  | 引擎    | 透明占比 | alpha 范围 |
  |---------|----------|------------|
  | CYCLES  | **91.69%** ✅ | [0, 255] |
  | EEVEE   | **0.00%** ❌  | [255, 255] |

**EEVEE 在这个场景下会给出完全不透明的 alpha**，即使 `film_transparent=True`
且合成器已直连 Render Layers。这与我在别处（干净场景）测到的
"EEVEE 能出透明"矛盾，但本场景的事实就是如此 —— **以实测为准**。

我此前反复失败，正是因为一直用 EEVEE 做"快速测试"。**教训：不能用"更快的引擎"
代替目标引擎做验证；引擎本身就是一个变量。**

⚠️ 关键纪律（血泪教训）
------------------------
· **产物在 File Output 节点的目录里**，不在 `scene.render.filepath`。
  检查产物前必须先读节点的 `directory` / `file_name`。
· 该节点会**覆盖**同名旧文件。渲染前脚本会自动备份旧产物到 `_backup_old/`，
  但仍需警惕（本人已毁掉一张参考帧两次）。
· 本文件 CYCLES 1920×1080 单帧约 6 分钟；测试用 `--res 25` 可降到约 1 分钟。

用法：
  blender --background <placed.blend> \
    --python export_alpha.py -- \
    --outdir <目录> --tag v1 \
    [--frames 1-97|1,49,97] [--res 100] [--prefix product]
  # 引擎固定 CYCLES，不要用 --engine EEVEE 导出正式产物
"""

import bpy
import os
import sys
import json
import shutil
import time


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"outdir": None, "tag": "v1", "frames": None, "res": 100,
         "engine": None, "prefix": "product", "backup": True, "gpu": "OPTIX"}
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k:
            i += 1
            continue
        if k == "--outdir": a["outdir"] = argv[i + 1]; i += 2
        elif k == "--tag": a["tag"] = argv[i + 1]; i += 2
        elif k == "--frames": a["frames"] = argv[i + 1]; i += 2
        elif k == "--res": a["res"] = int(argv[i + 1]); i += 2
        elif k == "--engine": a["engine"] = argv[i + 1]; i += 2
        elif k == "--prefix": a["prefix"] = argv[i + 1]; i += 2
        elif k == "--gpu": a["gpu"] = argv[i + 1]; i += 2
        elif k == "--no-backup": a["backup"] = False; i += 1
        else: i += 1
    if not a["outdir"]:
        print("ARGS_ERROR: --outdir required"); sys.exit(2)
    return a


def log(m):
    print(f"[A] {m}", flush=True)


def configure_gpu(device_type="OPTIX", log=None):
    """启用 GPU 渲染。

    ⚠️ 血泪教训（2026-09-23）：用 `--factory-startup` 启动会加载**默认偏好**，
    其中 Cycles 是 `device=CPU` / `compute_device_type=NONE` / **0 个设备**。
    实测同一帧：
        · 用户 GUI（偏好 OptiX + RTX 5070 Ti）≈ 1 分钟
        · 我的 --factory-startup（纯 CPU）    ≈ 6 分钟
    **差 6 倍**，而我因此白等了半小时、还误判成"这场景渲染就是慢"。

    解法：显式配置偏好里的计算设备，不必放弃 --factory-startup 的干净环境。
    返回 (device, gpu_name) 供报告。
    """
    try:
        import addon_utils
        addon_utils.enable("cycles", default_set=True, persistent=True)
    except Exception as e:
        if log:
            log(f"启用 cycles 失败: {e}")
        return None, None
    try:
        prefs = bpy.context.preferences.addons.get("cycles")
        if not prefs:
            return None, None
        cp = prefs.preferences
        # 按优先级尝试后端
        order = [device_type] if device_type else []
        for cand in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            if cand not in order:
                order.append(cand)
        for cand in order:
            try:
                cp.compute_device_type = cand
            except Exception:
                continue
            try:
                cp.get_devices()
            except Exception:
                pass
            gpus = [d for d in cp.devices if d.type != "CPU"]
            if gpus:
                for d in cp.devices:
                    d.use = (d.type != "CPU")     # 只用 GPU
                bpy.context.scene.cycles.device = "GPU"
                if log:
                    log(f"GPU 已启用: 后端={cand} 设备={[d.name for d in gpus]}")
                return cand, gpus[0].name
        # 全部失败 → 退回 CPU
        bpy.context.scene.cycles.device = "CPU"
        if log:
            log("未找到可用 GPU，回退 CPU（会非常慢）")
        return "CPU", None
    except Exception as e:
        if log:
            log(f"GPU 配置失败: {e}")
        return None, None


def main():
    t0 = time.time()
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)
    report = {"args": a, "steps": []}

    def step(name, **kv):
        report["steps"].append({"step": name, "t": round(time.time() - t0, 1), **kv})
        log(f"{name}: {kv}")

    scene = bpy.context.scene
    r = scene.render

    if a["frames"]:
        if "-" in a["frames"]:
            fs, fe = a["frames"].split("-")
            fl = list(range(int(fs), int(fe) + 1))
        else:
            fl = [int(x) for x in a["frames"].split(",") if x.strip()]
    else:
        fl = list(range(scene.frame_start, scene.frame_end + 1))
    step("frames", n=len(fl), first=fl[0], last=fl[-1])

    # ---- 检查合成组状态（只报告，不改接线）----
    cg = getattr(scene, "compositing_node_group", None)
    wiring = []
    if cg:
        for l in cg.links:
            wiring.append(f"{l.from_node.name}.{l.from_socket.name}"
                          f"->{l.to_node.name}.{l.to_socket.name}")
    go = next((n for n in cg.nodes if n.type == "GROUP_OUTPUT"), None) if cg else None
    go_src = [l.from_node.name for l in go.inputs["Image"].links] if go else []
    step("compositor_state", group=cg.name if cg else None,
         group_output_source=go_src, ok=("Render Layers" in go_src))
    if cg and "Render Layers" not in go_src:
        log("⚠️ 警告：Group Output 的输入不是 Render Layers，"
            "输出可能不含透明通道！")

    # ---- File Output 节点：指向 outdir ----
    fileout_nodes = [n for n in (cg.nodes if cg else []) if n.type == "OUTPUT_FILE"]
    if not fileout_nodes:
        log("⚠️ 合成组里没有 File Output 节点，产物将只在 render.filepath")
    for n in fileout_nodes:
        old_dir, old_name = n.directory, n.file_name
        # 备份该目录里已有的同名产物（避免覆盖参考帧）
        if a["backup"] and old_dir:
            absold = bpy.path.abspath(old_dir)
            if os.path.isdir(absold):
                bdir = os.path.join(outdir, "_backup_old")
                os.makedirs(bdir, exist_ok=True)
                cnt = 0
                for f in os.listdir(absold):
                    if f.lower().endswith((".png", ".exr")):
                        src = os.path.join(absold, f)
                        dst = os.path.join(bdir, f)
                        if not os.path.exists(dst):
                            shutil.copy2(src, dst)
                            cnt += 1
                step("backed_up_old", dir=absold, n=cnt, to=bdir)
        n.directory = outdir
        n.file_name = a["prefix"]
        try:
            n.format.file_format = "PNG"
            n.format.color_mode = "RGBA"
        except Exception:
            pass
        step("file_output_set", node=n.name, old_dir=old_dir, old_name=old_name,
             new_dir=outdir, new_name=a["prefix"])

    # ---- 渲染设置 ----
    # ⚠️ 透明输出只在 CYCLES 下成立（见文件头实测表）。
    #    默认强制 CYCLES；若显式传 --engine EEVEE 会给出警告。
    if a["engine"]:
        if a["engine"].upper() != "CYCLES":
            log(f"⚠️ 警告：本场景在 {a['engine']} 下 alpha 全为 255（不透明）；"
                f"正式产物请用 CYCLES")
        try:
            r.engine = a["engine"]
        except Exception as e:
            log(f"引擎切换失败: {e}")
    else:
        try:
            import addon_utils
            addon_utils.enable("cycles", default_set=True, persistent=True)
            r.engine = "CYCLES"
        except Exception as e:
            log(f"启用 CYCLES 失败: {e}")

    # ---- GPU 配置（关键：--factory-startup 默认是纯 CPU，慢 6 倍）----
    if r.engine == "CYCLES":
        backend, gpu = configure_gpu(a.get("gpu", "OPTIX"), log)
        step("gpu_config", backend=backend, device=gpu,
             cycles_device=str(getattr(scene.cycles, "device", "N/A")))
    r.film_transparent = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    if a["res"] != 100:
        r.resolution_percentage = a["res"]
    step("render_settings", engine=r.engine, ft=r.film_transparent,
         res_pct=r.resolution_percentage,
         resolution=[r.resolution_x, r.resolution_y])

    # ---- 渲染 ----
    rendered = []
    for f in fl:
        scene.frame_set(f)
        ts = time.time()
        bpy.ops.render.render(write_still=True)
        rendered.append({"frame": f, "seconds": round(time.time() - ts, 1)})
        log(f"  frame {f} 完成，耗时 {rendered[-1]['seconds']}s")
    step("rendered", n=len(rendered), total_s=round(time.time() - t0, 1))

    # ---- 清点产物（以 File Output 目录为准）----
    prods = []
    for f in sorted(os.listdir(outdir)):
        if f.lower().endswith((".png", ".exr")):
            p = os.path.join(outdir, f)
            prods.append({"file": f, "kb": round(os.path.getsize(p) / 1024, 1)})
    step("products", dir=outdir, n=len(prods), files=prods[:20])

    report["ok"] = True
    report["note"] = ("产物在 File Output 节点的 directory（已指向 outdir），"
                      "**不是** scene.render.filepath")
    with open(os.path.join(outdir, f"export_alpha_{a['tag']}_report.json"),
              "w", encoding="utf-8") as fp:
        json.dump(report, fp, ensure_ascii=False, indent=2)
    log(f"DONE -> {outdir}")


main()
