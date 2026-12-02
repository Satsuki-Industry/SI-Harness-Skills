"""
输出步骤 之 2：**纯色背景抠像**导出（不依赖 alpha 的可靠方案）

为什么走这条路
--------------
实测（2026-09-23）在本素材的场景里，`film_transparent=True` **无法得到透明背景**：
  · 断开合成器的"视频背景"连线 —— 无效（输出仍是纯白不透明）
  · EEVEE / CYCLES 都无效
  · 关 World / 关阴影承接面 / 换色彩管理 / 换色深 —— 全部无效
  · 但曝光调整**确实生效** → 渲染管线本身正常，只是背景落在了不透明像素上

`Render Result` 在 `--background` 下读不到像素（has_data=False），
无法进一步确认 alpha 是渲染层就没有、还是合成器写盘时被填掉。

**因此换一条不依赖 alpha 的路径**：输出**纯色背景**（默认饱和绿），
在后期用抠像键出。这条路的好处：
  · 不依赖任何 alpha/透明度行为，行为完全可预期
  · 边缘质量通常比 PNG alpha 更好（有 1px 过渡可用于去溢色）
  · 产品是深色/金属时尤其稳

用法：
  blender --background <placed.blend> \
    --python export_solid_bg.py -- \
    --outdir <目录> --tag v1 [--frames 1-97] [--key-color 0,1,0] [--res 100]
"""

import bpy
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"outdir": None, "tag": "v1", "frames": None, "res": 100,
         "key_color": "0,1,0", "engine": "BLENDER_EEVEE",
         "prefix": "key_", "hide_bg_objects": True}
    i = 0
    while len(argv) > i:
        k = argv[i]
        if not k:
            i += 1
            continue
        if k == "--outdir": a["outdir"] = argv[i + 1]; i += 2
        elif k == "--tag": a["tag"] = argv[i + 1]; i += 2
        elif k == "--frames": a["frames"] = argv[i + 1]; i += 2
        elif k == "--res": a["res"] = int(argv[i + 1]); i += 2
        elif k == "--key-color": a["key_color"] = argv[i + 1]; i += 2
        elif k == "--engine": a["engine"] = argv[i + 1]; i += 2
        elif k == "--prefix": a["prefix"] = argv[i + 1]; i += 2
        elif k == "--keep-bg": a["hide_bg_objects"] = False; i += 1
        else: i += 1
    if not a["outdir"]:
        print("ARGS_ERROR: --outdir required"); sys.exit(2)
    return a


def log(m):
    print(f"[K] {m}", flush=True)


def remove_video_bg_from_compositor(scene):
    """把合成组里"视频作背景"的链路摘掉（保留产品叠加逻辑）。"""
    cg = getattr(scene, "compositing_node_group", None)
    if cg is None:
        return 0
    nt = cg.node_tree if hasattr(cg, "node_tree") else cg
    n = 0
    for ao in [x for x in nt.nodes if x.type == "ALPHAOVER"]:
        for sock in ao.inputs:
            if sock.name == "Background" or sock == ao.inputs[1]:
                for l in list(sock.links):
                    nt.links.remove(l); n += 1
    for mn in [x for x in nt.nodes if x.type in ("MOVIECLIP", "MOVIEDISTORTION")]:
        mn.mute = True
    return n


def main():
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    seq = os.path.join(outdir, "product_key")
    os.makedirs(seq, exist_ok=True)
    report = {"args": a, "steps": []}

    def step(name, **kv):
        report["steps"].append({"step": name, **kv})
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

    # 渲染设置：不透明、纯色背景
    try:
        if a["engine"] == "CYCLES":
            import addon_utils
            addon_utils.enable("cycles", default_set=True, persistent=True)
            r.engine = "CYCLES"
            scene.cycles.samples = 64
        else:
            r.engine = a["engine"]
    except Exception as e:
        log(f"引擎设置失败: {e}")
    r.resolution_percentage = a["res"]
    r.film_transparent = False              # 关键：不要透明，要纯色
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"     # 不需要 alpha
    r.image_settings.color_depth = "8"

    # 背景纯色：直接改 World 的 Background 颜色
    key = [float(v) for v in a["key_color"].split(",")]
    w = scene.world
    if w is None:
        w = bpy.data.worlds.new("KeyWorld"); scene.world = w
    w.use_nodes = True
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = w.node_tree.nodes.new("ShaderNodeBackground")
    # 若上游接了环境贴图，断掉，确保是纯色
    for l in list(bg.inputs["Color"].links):
        w.node_tree.links.remove(l)
    bg.inputs["Color"].default_value = (key[0], key[1], key[2], 1.0)
    bg.inputs["Strength"].default_value = 1.0
    step("key_background", color=key, strength=1.0)

    # 断开合成器的视频背景
    n = remove_video_bg_from_compositor(scene)
    step("compositor_video_removed", links_removed=n)

    # 可选：隐藏场景里的背景板/承接面（它们会挡住纯色背景）
    hidden = []
    if a["hide_bg_objects"]:
        for o in scene.objects:
            if o.type != "MESH":
                continue
            ln = o.name.lower()
            if any(k in ln for k in ("ground", "shadow", "桌面", "地面", "环境", "plane")):
                o.hide_render = True
                hidden.append(o.name)
    step("bg_objects_hidden", hidden=hidden)

    rendered = []
    for f in fl:
        scene.frame_set(f)
        scene.render.filepath = os.path.join(seq, f"{a['prefix']}{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        p = os.path.join(seq, f"{a['prefix']}{f:04d}.png")
        rendered.append({"frame": f, "file": p, "exists": os.path.exists(p)})
    step("rendered", n=len(rendered), all_exist=all(x["exists"] for x in rendered))

    report["output_dir"] = seq
    report["ok"] = True
    with open(os.path.join(outdir, f"export_key_{a['tag']}_report.json"),
              "w", encoding="utf-8") as fp:
        json.dump(report, fp, ensure_ascii=False, indent=2)
    log(f"DONE -> {seq}")


main()
