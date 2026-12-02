"""
输出步骤 合成器输出配置（可复用，幂等）。

背景：用户原始工程 `Tracking Setup.003` 的连线是

    Movie Clip -> Movie Distortion -> Scale ----+
                                                 +--> Alpha Over.001 --> Group Output
    Render Layers.Image -------------------------+                   --> Viewer
                                                                     --> File Output.002

即 `File Output` 拿的是 **Alpha Over 的结果**（视频+产品，不透明）。

修 alpha 时改成了 `Render Layers.Image -> File Output`（**透明背景**），
但那次改动只在运行时生效、没落盘，也没验证。

三种模式：
  transparent  只有透明：File Output + Group Output 都接 Render Layers.Image
               → 出图是"产品+阴影 over 透明"，后期自己叠视频
  composite    只有合成：保持用户的 Alpha Over 结构
               → 出图已经把视频背景合进去（不透明）
  both（推荐） File Output  <- Render Layers.Image   （透明序列帧，用于后期）
               Group Output <- Alpha Over.001.Image （Blender 里 F12 直接看合成效果）
               Alpha Over.001.Foreground <- Render Layers.Image （恢复用户的原连线）

用法：
  blender --background <in.blend> \
    --python setup_compositor.py -- --mode both --out <out.blend> [--report r.json]
"""

import bpy
import json
import os
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {"mode": "both", "out": None, "report": None}
i = 0
while i < len(argv):
    if argv[i] == "--mode":
        opts["mode"] = argv[i + 1]; i += 2
    elif argv[i] == "--out":
        opts["out"] = argv[i + 1]; i += 2
    elif argv[i] == "--report":
        opts["report"] = argv[i + 1]; i += 2
    else:
        i += 1

if opts["mode"] not in ("transparent", "composite", "both"):
    print(f"ARGS_ERROR: --mode 只能是 transparent/composite/both，收到 {opts['mode']!r}")
    sys.exit(2)

log_lines = []


def log(m):
    print(f"[CMP] {m}", flush=True)
    log_lines.append(m)


# ---- 硬断言：blend 真的打开了 ----
if not bpy.data.filepath:
    print("[CMP] FATAL: 没有打开 .blend —— <blend> 必须放在 `--` 之前"); sys.exit(4)

sc = bpy.context.scene
cg = getattr(sc, "compositing_node_group", None)
if cg is None:
    print("[CMP] FATAL: 该场景没有 compositing_node_group"); sys.exit(4)
log(f"blend = {bpy.data.filepath}")
log(f"节点组 = {cg.name}   模式 = {opts['mode']}")

nt = cg


def dump(tag):
    log(f"--- 连线({tag}) ---")
    for l in nt.links:
        log(f"    {l.from_node.name}.{l.from_socket.name} -> "
            f"{l.to_node.name}.{l.to_socket.name}")


def by_type(t):
    return [n for n in nt.nodes if n.type == t]


rl = by_type("R_LAYERS")
ao = by_type("ALPHAOVER")
outs = by_type("OUTPUT_FILE") + by_type("COMPOSITE") + by_type("GROUP_OUTPUT")
viewers = by_type("VIEWER")

log(f"Render Layers = {[n.name for n in rl]}")
log(f"Alpha Over    = {[n.name for n in ao]}")
log(f"输出节点      = {[(n.name, n.type) for n in outs]}")
log(f"Viewer        = {[n.name for n in viewers]}")

if not rl:
    print("[CMP] FATAL: 没有 Render Layers 节点"); sys.exit(4)
rl = rl[0]

dump("改动前")

group_out = by_type("GROUP_OUTPUT")
file_out = by_type("OUTPUT_FILE")
comp_out = by_type("COMPOSITE")

if opts["mode"] == "composite" and not ao:
    print("[CMP] FATAL: composite 模式需要 Alpha Over 节点，但没找到"); sys.exit(4)


def disconnect(node, socket_name=None):
    n = 0
    for sock in node.inputs:
        if socket_name and sock.name != socket_name:
            continue
        for l in list(sock.links):
            nt.links.remove(l)
            n += 1
    return n


def connect_image(node):
    """把 rl.Image 接到该节点第一个 enabled 的 RGBA 输入"""
    for sock in node.inputs:
        if sock.type == "RGBA" and sock.enabled:
            nt.links.new(rl.outputs["Image"], sock)
            return sock.name
    return None


changes = []

# --- 统一先清掉所有输出/Viewer 上的连线，再从零重连（幂等）---
for n in outs + viewers:
    k = disconnect(n)
    if k:
        changes.append(f"断开 {n.name} 的 {k} 条输入")

if opts["mode"] == "transparent":
    for n in outs + viewers:
        s = connect_image(n)
        if s:
            changes.append(f"{rl.name}.Image -> {n.name}.{s}")
    if ao:
        changes.append(f"（Alpha Over {ao[0].name} 保留但不参与输出）")

elif opts["mode"] == "composite":
    a = ao[0]
    # 恢复 Alpha Over 的前景 = Render Layers，背景 = 视频链
    for l in list(a.inputs["Foreground"].links):
        nt.links.remove(l)
    nt.links.new(rl.outputs["Image"], a.inputs["Foreground"])
    changes.append(f"{rl.name}.Image -> {a.name}.Foreground")
    if not a.inputs["Background"].is_linked:
        log("⚠️ Alpha Over.Background 没有连线 —— 合成结果里不会有视频背景")
    for n in outs + viewers:
        for sock in n.inputs:
            if sock.type == "RGBA" and sock.enabled:
                nt.links.new(a.outputs["Image"], sock)
                changes.append(f"{a.name}.Image -> {n.name}.{sock.name}")
                break

else:  # both
    a = ao[0] if ao else None
    if a:
        for l in list(a.inputs["Foreground"].links):
            nt.links.remove(l)
        nt.links.new(rl.outputs["Image"], a.inputs["Foreground"])
        changes.append(f"{rl.name}.Image -> {a.name}.Foreground")
    # File Output 拿透明原图
    for n in file_out + comp_out:
        s = connect_image(n)
        if s:
            changes.append(f"{rl.name}.Image -> {n.name}.{s}  (透明序列帧)")
    # Group Output / Viewer 拿合成图（Blender 里直接看效果）
    for n in group_out + viewers:
        if a:
            for sock in n.inputs:
                if sock.type == "RGBA" and sock.enabled:
                    nt.links.new(a.outputs["Image"], sock)
                    changes.append(f"{a.name}.Image -> {n.name}.{sock.name}  (合成预览)")
                    break
        else:
            s = connect_image(n)
            if s:
                changes.append(f"{rl.name}.Image -> {n.name}.{s}")

for c in changes:
    log(f"  · {c}")
dump("改动后")

# ---- 校验 ----
checks = []


def check(name, ok, detail):
    checks.append({"name": name, "pass": bool(ok), "detail": detail})
    log(f"[{'OK ' if ok else 'NG '}] {name}: {detail}")


fo = by_type("OUTPUT_FILE")
if opts["mode"] in ("transparent", "both"):
    ok = True
    for n in fo:
        srcs = {l.from_node.name for s in n.inputs for l in s.links}
        if rl.name not in srcs:
            ok = False
    check("File Output 直连 Render Layers（保住透明 alpha）", ok,
          f"{[n.name for n in fo]} 来源={ {l.from_node.name for n in fo for s in n.inputs for l in s.links} }")
else:
    check("File Output 接 Alpha Over（已合成视频）",
          all(any(l.from_node.type == "ALPHAOVER" for s in n.inputs for l in s.links)
              for n in fo),
          f"{[n.name for n in fo]}")
if opts["mode"] in ("transparent", "both"):
    check("film_transparent=True（透明导出前提）",
          bool(sc.render.film_transparent), str(sc.render.film_transparent))
    check("输出格式 RGBA",
          sc.render.image_settings.color_mode == "RGBA" and
          sc.render.image_settings.file_format == "PNG",
          f"{sc.render.image_settings.file_format}/{sc.render.image_settings.color_mode}")
check("引擎 = CYCLES（EEVEE 出不了透明 alpha）",
      sc.render.engine == "CYCLES", sc.render.engine)

n_pass = sum(1 for c in checks if c["pass"])
verdict = "PASS" if n_pass == len(checks) else "FAIL"
log(f"=== 校验 {verdict} ({n_pass}/{len(checks)}) ===")

# ---- 落盘 + 重新打开验证（之前就是漏了这步）----
if opts["out"]:
    out = os.path.abspath(opts["out"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out):
        os.replace(out, out + ".bak")
        log(f"已备份旧的 -> {os.path.basename(out)}.bak")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    log(f"已保存 {out} ({os.path.getsize(out)/1048576:.1f} MB)")

    bpy.ops.wm.open_mainfile(filepath=out)
    sc2 = bpy.context.scene
    cg2 = getattr(sc2, "compositing_node_group", None)
    log(f"--- 重新打开验证：节点组 = {cg2.name if cg2 else None} ---")
    if cg2:
        for l in cg2.links:
            log(f"    {l.from_node.name}.{l.from_socket.name} -> {l.to_node.name}.{l.to_socket.name}")
        fo2 = [n for n in cg2.nodes if n.type == "OUTPUT_FILE"]
        rl2 = [n for n in cg2.nodes if n.type == "R_LAYERS"]
        ok = bool(fo2 and rl2) and all(
            any(l.from_node == rl2[0] for s in n.inputs for l in s.links)
            for n in fo2) if opts["mode"] in ("transparent", "both") else bool(fo2)
        log(f"[{'OK ' if ok else 'NG '}] 重新打开后连线仍正确: {ok}")
        checks.append({"name": "重新打开后连线仍正确", "pass": bool(ok), "detail": str(ok)})

if opts["report"]:
    with open(opts["report"], "w", encoding="utf-8") as f:
        json.dump({"mode": opts["mode"], "changes": changes, "checks": checks,
                   "log": log_lines}, f, ensure_ascii=False, indent=2)
    log(f"报告 -> {opts['report']}")
log("DONE")
