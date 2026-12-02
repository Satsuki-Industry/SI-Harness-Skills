"""
标定步骤 验证（第 1 步）：把参考物体渲染成**透明背景**序列帧。

不接合成器、不接视频源——后台模式下 Blender 读 mp4 像素不可靠。
背景合成交给第 2 步 `composite_check.py`（PIL 逐像素，行为完全可预期）。

用法：
  blender --background <align.blend> \
    --python render_align_check.py -- \
    --outdir <目录> --frames 1,49,97 \
    [--engine CYCLES] [--samples 24] [--res 1280]
"""

import bpy
import sys
import os
import json
import addon_utils


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"outdir": None, "frames": None, "engine": "BLENDER_EEVEE", "samples": 24,
         "res": 1280, "tag": "aligncheck", "shadow": True}
    i = 0
    while i < len(argv):
        k = argv[i]
        if not k:
            i += 1
            continue
        if k == "--outdir": a["outdir"] = argv[i + 1]; i += 2
        elif k == "--frames": a["frames"] = argv[i + 1]; i += 2
        elif k == "--engine": a["engine"] = argv[i + 1]; i += 2
        elif k == "--samples": a["samples"] = int(argv[i + 1]); i += 2
        elif k == "--res": a["res"] = int(argv[i + 1]); i += 2
        elif k == "--tag": a["tag"] = argv[i + 1]; i += 2
        elif k == "--no-shadow": a["shadow"] = False; i += 1
        else: i += 1
    if not a["outdir"]:
        print("ARGS_ERROR: --outdir required"); sys.exit(2)
    return a


def log(m):
    print(f"[CHK] {m}", flush=True)


def main():
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    seq = os.path.join(outdir, "alpha")
    os.makedirs(seq, exist_ok=True)
    report = {"args": a, "steps": []}

    # ⚠️ 必须在所有 read_factory_settings / open_mainfile 之后重新取 scene。
    #    实测踩坑（2026-09-23）：`bpy.ops.wm.read_factory_settings()` 会**销毁**
    #    旧的 Scene 对象；若在它之前缓存了 `scene = bpy.context.scene` 再使用，
    #    渲染会作用在已销毁的 scene 上 → 输出全黑且 alpha 恒为 1，
    #    看起来像"物体没渲染进去"，实际是渲染对象已失效。
    scene = bpy.context.scene
    clip = bpy.data.movieclips[0] if bpy.data.movieclips else None
    W, H = (clip.size[0], clip.size[1]) if clip else (1920, 1080)

    if a["frames"]:
        frames = [int(x) for x in a["frames"].split(",") if x.strip()]
    else:
        frames = [scene.frame_start,
                  (scene.frame_start + scene.frame_end) // 2,
                  scene.frame_end]

    r = scene.render
    if a["engine"] in ("CYCLES",):
        try:
            addon_utils.enable("cycles", default_set=True, persistent=True)
        except Exception as e:
            log(f"cycles 启用失败: {e}")
        try:
            r.engine = "CYCLES"
            scene.cycles.samples = a["samples"]
            scene.cycles.use_denoising = True
            scene.cycles.device = "CPU"
        except Exception as e:
            log(f"Cycles 设置失败，回退 EEVEE: {e}")
            r.engine = "BLENDER_EEVEE"
    else:
        # ⚠️ 实测（2026-09-23，Blender 5.2.2 LTS Steam 版）：
        # 该构建下 **Cycles 在 --background 渲染出全黑帧**（EEVEE 正常）。
        # 验证用途用 EEVEE 足够且快得多，因此默认 EEVEE。
        r.engine = a["engine"]
    # EEVEE 采样/阴影
    try:
        scene.eevee.taa_render_samples = max(16, a["samples"])
    except Exception:
        pass
    r.resolution_x, r.resolution_y = W, H
    pct = int(round(100 * a["res"] / max(W, H)))
    r.resolution_percentage = max(10, min(100, pct))
    r.film_transparent = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "8"

    # ⚠️ 必须关掉合成器！
    # 实测踩坑：Blender 默认启动文件的 Scene 自带 `use_nodes=True` 的空合成器，
    # 渲染结果会被它吞掉 → 输出**全黑 RGB + alpha 全 255**（看起来像"物体没渲染"）。
    try:
        scene.use_nodes = False
        log("已关闭场景合成器（use_nodes=False）")
    except Exception as e:
        log(f"关闭合成器失败: {e}")
    # 视图变换用 Standard：避免 AgX/Filmic 把暗部压成纯黑，方便判读
    try:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
        scene.view_settings.exposure = 0.0
        log("视图变换 = Standard")
    except Exception as e:
        log(f"设置视图变换失败: {e}")

    # 补光：解算场景默认只有一盏点光，物体容易太暗
    if not bpy.data.objects.get("__CHECK_SUN__"):
        sd = bpy.data.lights.new("__CHECK_SUN__", type="SUN")
        sd.energy = 5.0
        sd.angle = 0.2
        so = bpy.data.objects.new("__CHECK_SUN__", sd)
        scene.collection.objects.link(so)
        so.rotation_euler = (0.7, 0.2, -0.6)
        w = scene.world
        if w and w.use_nodes:
            for n in w.node_tree.nodes:
                if n.type == "BACKGROUND":
                    n.inputs["Strength"].default_value = 1.5
                    n.inputs["Color"].default_value = (0.25, 0.27, 0.30, 1.0)
        log("已补一盏太阳光 + 提高世界环境光强度")

    log(f"engine={r.engine} {r.resolution_x}x{r.resolution_y}@{r.resolution_percentage}% "
        f"transparent={r.film_transparent}")

    # 先无条件清掉文件里可能残留的阴影承接面，再按开关决定是否新建。
    # ⚠️ 实测踩坑：残留的阴影面会把 alpha 铺满整帧（EEVEE 下尤其明显），
    #    导致合成时看不到视频背景。
    for o in [x for x in bpy.data.objects if x.name.startswith("__SHADOW_CATCHER__")]:
        bpy.data.objects.remove(o, do_unlink=True)
        log(f"清除残留阴影承接面 {o.name}")

    sc = None
    if a["shadow"]:
        bpy.ops.mesh.primitive_plane_add(size=50, location=(0, 0, 0))
        sc = bpy.context.active_object
        sc.name = "__SHADOW_CATCHER__"
        root = bpy.data.objects.get("__TRACK_ROOT__")
        if root:
            from mathutils import Matrix
            sc.parent = root
            sc.matrix_parent_inverse = Matrix.Identity(4)
        try:
            sc.is_shadow_catcher = True
            log("已加阴影承接面（is_shadow_catcher=True）")
        except Exception as e:
            log(f"is_shadow_catcher 不可用: {e}")
        bpy.context.view_layer.update()
    else:
        log("不加阴影承接面（只渲物体，保证 alpha 干净）")

    # 报告场景里用于验证的物体
    objs = []
    for o in bpy.data.objects:
        if o.type in ("MESH",) and (o.name.startswith("__") or "REF" in o.name):
            ws = o.matrix_world.to_scale()
            objs.append({"name": o.name, "world_size": [round(v, 5) for v in ws],
                         "world_loc": [round(v, 5) for v in o.matrix_world.to_translation()]})
    report["reference_objects"] = objs

    rendered = []
    for f in frames:
        scene.frame_set(f)
        scene.render.filepath = os.path.join(seq, f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        p = os.path.join(seq, f"f{f:04d}.png")
        rendered.append({"frame": f, "file": p, "exists": os.path.exists(p),
                         "size": os.path.getsize(p) if os.path.exists(p) else 0})
        log(f"frame {f} -> {p}")
    report["rendered"] = rendered
    report["alpha_dir"] = seq

    with open(os.path.join(outdir, f"{a['tag']}_alpha_report.json"), "w",
              encoding="utf-8") as fp:
        json.dump(report, fp, ensure_ascii=False, indent=2)
    log("DONE")


main()
