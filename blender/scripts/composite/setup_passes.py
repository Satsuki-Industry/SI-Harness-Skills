"""
输出步骤 辅助通道配置：Z / 运动矢量 / 法线 / 位置 / 索引 / AO / Cryptomatte。

═══════════════════════════════════════════════════════════════
🔴 实测查清的 5.2 规则（都是实测，不是推断）
═══════════════════════════════════════════════════════════════
① `file_slots` 在 5.2 **不存在**，改叫 **`file_output_items`**
   新增：`node.file_output_items.new(socket_type, name)`，**加一项会同时长出同名输入插座**。

② **新建的 `CompositorNodeOutputFile` 只能设 `OPEN_EXR_MULTILAYER`**
   实测：`brna` 的 enum_items 列了 PNG/OPEN_EXR/JPEG/... 一大串，
   但**赋值全部失败**：
     `TypeError: enum "OPEN_EXR" not found in ('OPEN_EXR_MULTILAYER')`
   用户原有的 `File Output.002` 是 PNG —— 因为它是**从文件读进来的**，没经过赋值。
   → 所以：**新建节点一律是多通道 EXR**，想要 PNG 只能沿用已有节点。

③ **一个节点 = 一个文件**（多通道 EXR），多个 item 变成该文件里的**多层**
   实测 `PASSES_A.exr` 的头部明文含：
     `Z` / `NORMAL.Z` / `MOTION.Z` / `AO.R` `AO.G` `AO.B` `AO.A`
   → **层名就是通道名**，后期（Nuke / DaVinci / Fusion）可直接读层。

④ **两个节点的 `file_name` 相同会互相覆盖**
   实测两个节点都叫 `PASSES_A`，磁盘上只剩一个文件。
   → **每个节点必须用不同的 `file_name`**。

⑤ `socket_type` 决定层里的通道数：
   `FLOAT` → 单通道层（`Z`）；`VECTOR` → 3 通道（`NORMAL.X/Y/Z`）；`RGBA` → 4 通道。
   合法枚举：`FLOAT / INT / BOOLEAN / VECTOR / RGBA / ROTATION / ...`
   **没有 `VALUE`**（写 `"VALUE"` 直接 TypeError，实测踩过）。

═══════════════════════════════════════════════════════════════
🔴 Cycles 没有 Shadow 通道（别走错路）
═══════════════════════════════════════════════════════════════
实测 `view_layer.use_pass_shadow = True` **不会**长出任何 `Shadow` 插座
（那是 EEVEE 的通道）。本场景的接触阴影**已经在主 RGBA 的 alpha 里**：
`RGB = 0（纯黑）`、`alpha = 阴影强度` → source-over 即 `plate × (1 − alpha)`。

后期要单独调阴影浓度，两条路：
  A（零额外渲染，推荐）从 alpha 拆：轮廓内 alpha=1（产品本体），轮廓外即阴影强度。
  B（额外一趟渲染）产品网格 `visible_camera=False`（保留 `visible_shadow=True`）
    → catcher 渲染出**连产品底下都有**的纯阴影图。代价：序列帧时间翻倍。

═══════════════════════════════════════════════════════════════
产出
═══════════════════════════════════════════════════════════════
  <passdir>/passes_####.exr        多通道：Z / MOTION / NORMAL / POSITION / OBJIDX / AO
  <passdir>/Cryptomatte_####.exr   多通道：CryptoObject00.. / CryptoMaterial00..
  （主图的 PNG 透明序列帧仍由原有 `File Output.002` 出，本脚本不碰它）

用法：
  blender --background <in.blend> \
    --python setup_passes.py -- \
    --out <out.blend> --passdir <通道输出目录> \
    [--passes z,vector,normal,position,index,ao,crypto] \
    [--report r.json] [--test-render]
"""

import bpy
import json
import os
import re
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {"out": None, "passdir": None, "report": None, "test_render": False,
        "passes": "z,vector,normal,position,index,ao,crypto"}
i = 0
while i < len(argv):
    k = argv[i]
    if k == "--out":
        opts["out"] = argv[i + 1]; i += 2
    elif k == "--passdir":
        opts["passdir"] = argv[i + 1]; i += 2
    elif k == "--report":
        opts["report"] = argv[i + 1]; i += 2
    elif k == "--passes":
        opts["passes"] = argv[i + 1]; i += 2
    elif k == "--test-render":
        opts["test_render"] = True; i += 1
    else:
        i += 1

log_lines = []


def log(m):
    print(f"[PS] {m}", flush=True)
    log_lines.append(m)


if not bpy.data.filepath:
    print("[PS] FATAL: 没有打开 .blend —— <blend> 必须放在 `--` 之前"); sys.exit(4)

sc = bpy.context.scene
vl = sc.view_layers[0]
cg = getattr(sc, "compositing_node_group", None)
if cg is None:
    print("[PS] FATAL: 没有 compositing_node_group"); sys.exit(4)
log(f"blend = {bpy.data.filepath}")
log(f"节点组 = {cg.name}  引擎 = {sc.render.engine}")

want = {s.strip() for s in opts["passes"].split(",") if s.strip()}

# ⚠️ 通道体积实测（2026-09-24，1920x1080）
#   每通道 = 1920*1080*4B = **8.29 MB**
#     passes.exr      15 通道（Z1+MOTION3+NORMAL3+POSITION3+OBJIDX1+AO4）= 实测 118.8 MB
#     Cryptomatte.exr 24 通道（6 层 x RGBA4）       = 实测 190.0 MB
#   → 单帧 ~320 MB；97 帧 **约 31 GB**。渲染前先想清楚要哪些通道。
#
# ⚠️ 实测证伪：**降 `pass_cryptomatte_depth` 不能减少层数**。
#   实测 depth = 6 / 4 / 2 时 Render Layers 始终是 3 级 6 个 Crypto 插座
#   （只是插座顺序变了）→ 层数不受该设置影响。
#   真正省空间的开关是**按类型关掉**：`crypto`（object+material）/ `crypto_obj` / `crypto_mat`。
#   实测：object 单独 = 3 层 12 通道 ≈ 100 MB/帧；全关则完全不出该文件。

# key -> (view_layer 开关, Render Layers 插座名, 层名, socket_type, 说明)
PASS_DEFS = {
    "z":        ("use_pass_z", "Depth", "Z", "FLOAT",
                 "深度。32 位浮点，远近跨度大"),
    "vector":   ("use_pass_vector", "Vector", "MOTION", "VECTOR",
                 "运动矢量。**有负值**，必须浮点"),
    "normal":   ("use_pass_normal", "Normal", "NORMAL", "VECTOR",
                 "法线。**有负值**，必须浮点"),
    "position": ("use_pass_position", "Position", "POSITION", "VECTOR",
                 "世界位置。数值范围远超 0-1"),
    "index":    ("use_pass_object_index", "Object Index", "OBJIDX", "FLOAT",
                 "物体索引（整数值，浮点容器无损）"),
    "matindex": ("use_pass_material_index", "Material Index", "MATIDX", "FLOAT",
                 "材质索引"),
    "ao":       ("use_pass_ambient_occlusion", "Ambient Occlusion", "AO", "RGBA",
                 "环境光遮蔽"),
    "mist":     ("use_pass_mist", "Mist", "MIST", "FLOAT", "雾"),
}
CRYPTO_DEFS = {
    "object":   ("use_pass_cryptomatte_object", "CryptoObject"),
    "material": ("use_pass_cryptomatte_material", "CryptoMaterial"),
    "asset":    ("use_pass_cryptomatte_asset", "CryptoAsset"),
}

report = {"blend": bpy.data.filepath, "want": sorted(want), "enabled": [],
          "skipped": [], "nodes": []}

# ---------------- 1. 开通道 ----------------
want_crypto = set()
if "crypto" in want:
    want_crypto = {"object", "material"}
if "crypto_obj" in want:
    want_crypto.add("object")
if "crypto_mat" in want:
    want_crypto.add("material")
if "crypto_asset" in want:
    want_crypto.add("asset")

log("=== 开启 View Layer 通道 ===")
enabled = []
for key in sorted(want):
    if key == "crypto":
        continue
    d = PASS_DEFS.get(key)
    if d is None:
        log(f"  ⚠️ 未知通道 {key!r}，跳过"); report["skipped"].append(key); continue
    attr, sock, layer, stype, why = d
    if not hasattr(vl, attr):
        log(f"  ⚠️ {key}: view_layer 没有 {attr}，跳过"); report["skipped"].append(key); continue
    old = getattr(vl, attr)
    setattr(vl, attr, True)
    enabled.append({"pass": key, "attr": attr, "socket": sock, "layer": layer,
                    "socket_type": stype, "was": bool(old), "why": why})
    log(f"  [OK] {key:<8} {attr}: {old} -> True   -> 插座 {sock!r} -> 层 {layer!r} ({stype})")

for ck in sorted(want_crypto):
    attr, base = CRYPTO_DEFS[ck]
    if not hasattr(vl, attr):
        log(f"  ⚠️ crypto.{ck}: 没有 {attr}"); continue
    old = getattr(vl, attr)
    setattr(vl, attr, True)
    log(f"  [OK] crypto.{ck:<9} {attr}: {old} -> True")
if want_crypto:
    log(f"  Cryptomatte 层级 pass_cryptomatte_depth = {vl.pass_cryptomatte_depth}")
report["enabled"] = enabled
report["crypto"] = sorted(want_crypto)

# ---------------- 2. 校验插座 ----------------
bpy.context.view_layer.update()
rl = next((n for n in cg.nodes if n.type == "R_LAYERS"), None)
if rl is None:
    log("FATAL: 找不到 Render Layers 节点"); sys.exit(4)
sock_names = [o.name for o in rl.outputs]
log(f"=== Render Layers 插座 ({len(sock_names)}) ===")
log("  " + ", ".join(sock_names))

checks = []


def check(name, ok, detail):
    checks.append({"name": name, "pass": bool(ok), "detail": detail})
    log(f"[{'OK ' if ok else 'NG '}] {name}: {detail}")


missing = [e["socket"] for e in enabled if e["socket"] not in sock_names]
check("所有请求的通道插座都已出现", not missing,
      f"缺失 {missing}" if missing else f"{len(enabled)} 个通道全部就绪")
crypto_sockets = []
if want_crypto:
    for ck in sorted(want_crypto):
        base = CRYPTO_DEFS[ck][1]
        n_lv = (int(vl.pass_cryptomatte_depth) + 1) // 2
        crypto_sockets += [f"{base}{i:02d}" for i in range(n_lv)]
    miss_c = [s for s in crypto_sockets if s not in sock_names]
    check("Cryptomatte 插座齐全", not miss_c,
          f"缺失 {miss_c}" if miss_c else f"{crypto_sockets}")
report["crypto_level_sockets"] = [s for s in sock_names if "Crypto" in s]
check("确认 Cycles 无 Shadow 通道（阴影在主图 alpha 里）",
      "Shadow" not in sock_names,
      "实测 use_pass_shadow=True 不产生 Shadow 插座；"
      "接触阴影已在主 RGBA 的 alpha（RGB=0, alpha=阴影强度）")

# ---------------- 3. 建节点 ----------------
passdir = os.path.abspath(opts["passdir"]) if opts["passdir"] else None
if passdir is None:
    print("[PS] FATAL: 需要 --passdir"); sys.exit(2)
os.makedirs(passdir, exist_ok=True)

for n in list(cg.nodes):
    if n.name.startswith("__PASS_"):
        log(f"  移除旧通道节点 {n.name}")
        cg.nodes.remove(n)

created = []


def mk_node(name, file_name, label, y_off):
    """建一个多通道 EXR 输出节点。
    ⚠️ 新建节点**只能**是 OPEN_EXR_MULTILAYER（赋值别的格式会 TypeError），
       所以不尝试改格式，直接用它默认的多通道 EXR。"""
    nd = cg.nodes.new("CompositorNodeOutputFile")
    nd.name = name
    nd.label = label
    nd.directory = passdir
    nd.file_name = file_name        # ★ 每个节点必须不同，否则互相覆盖
    nd.location = (rl.location.x, rl.location.y + y_off)
    fmt = nd.format.file_format
    if fmt != "OPEN_EXR_MULTILAYER":
        log(f"  ⚠️ {name} 的节点格式是 {fmt}，预期 OPEN_EXR_MULTILAYER")
    return nd


main_fo = [n for n in cg.nodes if n.type == "OUTPUT_FILE" and not n.name.startswith("__PASS_")]
y_base = -400 if main_fo else -100

# --- 节点 A：多通道 passes ---
items_a = []
if enabled:
    nd = mk_node("__PASS_EXR__", "passes",
                 "辅助通道（多通道 EXR：Z/运动矢量/法线/位置/索引/AO）", y_base)
    for e in enabled:
        nd.file_output_items.new(e["socket_type"], e["layer"])
        cg.links.new(rl.outputs[e["socket"]], nd.inputs[e["layer"]])
        items_a.append({"layer": e["layer"], "socket": e["socket"],
                        "socket_type": e["socket_type"]})
        log(f"  __PASS_EXR__: 层 {e['layer']:<9} <- {e['socket']!r} ({e['socket_type']})")
    for it in list(nd.file_output_items):
        if it.name not in {x["layer"] for x in items_a}:
            nd.file_output_items.remove(it)
    created.append({"node": nd.name, "file_name": "passes",
                    "format": "OPEN_EXR_MULTILAYER", "items": items_a})

# --- 节点 B：Cryptomatte ---
if want_crypto and crypto_sockets:
    nd = mk_node("__PASS_CRYPTO__", "Cryptomatte", "Cryptomatte（多通道 EXR）",
                 y_base - 400)
    items_c = []
    for s in crypto_sockets:
        nd.file_output_items.new("RGBA", s)
        cg.links.new(rl.outputs[s], nd.inputs[s])
        items_c.append({"layer": s, "socket": s, "socket_type": "RGBA"})
        log(f"  __PASS_CRYPTO__: 层 {s} <- {s}")
    for it in list(nd.file_output_items):
        if it.name not in {x["layer"] for x in items_c}:
            nd.file_output_items.remove(it)
    created.append({"node": nd.name, "file_name": "Cryptomatte",
                    "format": "OPEN_EXR_MULTILAYER", "items": items_c})

report["nodes"] = created
check("通道节点已建立", len(created) > 0,
      f"{[(c['node'], c['file_name'], len(c['items'])) for c in created]}")
names = [c["file_name"] for c in created]
check("各节点 file_name 互不相同（否则互相覆盖）",
      len(names) == len(set(names)), f"{names}")
check("主图 File Output 未被动过",
      all(any(l.from_node == rl for s in n.inputs for l in s.links) for n in main_fo),
      f"{[n.name for n in main_fo]} file_format="
      f"{[n.format.file_format for n in main_fo]}")

# ---------------- 4. 落盘 + 重开验证 ----------------
out = os.path.abspath(opts["out"]) if opts["out"] else None
if out:
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out):
        os.replace(out, out + ".bak")
        log(f"已备份旧的 -> {os.path.basename(out)}.bak")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    log(f"已保存 {out} ({os.path.getsize(out)/1048576:.1f} MB)")
    bpy.ops.wm.open_mainfile(filepath=out)
    # ⚠️ 重新打开会摧毁旧 Scene，引用必须全部换新
    sc = bpy.context.scene
    cg = getattr(sc, "compositing_node_group", None)
    rl = next((n for n in cg.nodes if n.type == "R_LAYERS"), None)
    vl = sc.view_layers[0]
    fo2 = [n for n in cg.nodes if n.type == "OUTPUT_FILE"]
    log(f"--- 重新打开: 节点 {[(n.name, n.format.file_format) for n in fo2]} ---")
    for n in fo2:
        if n.name.startswith("__PASS_"):
            log(f"    {n.name}: file_name={n.file_name!r} "
                f"层={[i.name for i in n.file_output_items]}")
    n_ok = len([n for n in fo2 if n.name.startswith("__PASS_")]) == len(created)
    check("重新打开后通道节点仍在", n_ok,
          f"{len([n for n in fo2 if n.name.startswith('__PASS_')])}/{len(created)}")

# ---------------- 5. 试渲 + 用 EXR 头部验证层名 ----------------
if opts["test_render"]:
    log("=== 试渲（低分辨率/低采样，只为验证层真的写进去了）===")
    r = sc.render
    old = (r.resolution_x, r.resolution_y, r.resolution_percentage)
    old_s = sc.cycles.samples
    r.resolution_x, r.resolution_y, r.resolution_percentage = 320, 180, 100
    sc.cycles.samples = 8
    sc.cycles.use_denoising = False
    try:
        import addon_utils
        addon_utils.enable("cycles", default_set=True, persistent=True)
        cp = bpy.context.preferences.addons["cycles"].preferences
        for cand in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                cp.compute_device_type = cand
            except Exception:
                continue
            try:
                cp.get_devices()
            except Exception:
                pass
            if [d for d in cp.devices if d.type != "CPU"]:
                for d in cp.devices:
                    d.use = (d.type != "CPU")
                sc.cycles.device = "GPU"
                break
    except Exception as e:
        log(f"  GPU 配置跳过: {e}")
    sc.frame_set(13)
    import time
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    log(f"  试渲完成 {time.time() - t0:.1f}s")

    exrs = []
    for root, _, fs in os.walk(passdir):
        for f in fs:
            if f.lower().endswith(".exr"):
                p = os.path.join(root, f)
                exrs.append((os.path.relpath(p, passdir), os.path.getsize(p), p))
    for rel, sz, _ in sorted(exrs):
        log(f"    产出 {rel}  ({sz/1024:.1f} KB)")
    check("试渲产出了 EXR 通道文件", len(exrs) > 0, f"{len(exrs)} 个")

    # ★ 用 EXR 头部明文验证层名 —— 不依赖任何图像库
    for c in created:
        want_layers = {it["layer"] for it in c["items"]}
        hit, allstr = set(), []
        for rel, _, p in exrs:
            if not os.path.basename(rel).startswith(c["file_name"]):
                continue
            with open(p, "rb") as fh:
                head = fh.read(262144)
            allstr = sorted({s.decode("ascii", "ignore")
                             for s in re.findall(rb"[ -~]{2,40}", head)})
            joined = " | ".join(allstr)
            for L in want_layers:
                if re.search(rf"(^|[^A-Za-z0-9_]){re.escape(L)}(\.|[^A-Za-z0-9_]|$)",
                             joined):
                    hit.add(L)
        miss = sorted(want_layers - hit)
        check(f"{c['file_name']}.exr 的层名可验证", not miss,
              f"命中 {sorted(hit)}" + (f"，缺失 {miss}" if miss else ""))
        report.setdefault("exr_header_strs", {})[c["file_name"]] = allstr[:60]
    r.resolution_x, r.resolution_y, r.resolution_percentage = old
    sc.cycles.samples = old_s

n_pass = sum(1 for c in checks if c["pass"])
verdict = "PASS" if n_pass == len(checks) else "FAIL"
log(f"=== 通道配置校验: {verdict} ({n_pass}/{len(checks)}) ===")
report["checks"] = checks
report["verdict"] = verdict
report["passdir"] = passdir
report["log"] = log_lines

if opts["report"]:
    with open(opts["report"], "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    log(f"报告 -> {opts['report']}")
log("DONE")
