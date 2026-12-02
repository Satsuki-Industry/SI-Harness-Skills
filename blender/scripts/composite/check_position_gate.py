"""
🔴 位置门：拿目标工程与**基准工程**逐物体比对世界包围盒。

═══════════════════════════════════════════════════════════════
为什么需要这道门（2026-09-24 事故）
═══════════════════════════════════════════════════════════════
落地与光照步骤 曾把产品**沿 Y 水平平移了 9.174 cm**（up 轴误判成 Y；在 Z-up 世界里
Y 是水平方向，所以产品**不会浮起来**，仍然稳稳贴在桌上、阴影也正常）。

结果：**光照门照样测出 PASS（5/5）**，我看合成图也觉得"挺自然"，
**是靠人肉比对用户原始工程才发现的**。

> 光照门能证明"阴影和明度对"，**证明不了"东西在正确的位置"**。
> 所以需要这道独立的位置门。

═══════════════════════════════════════════════════════════════
用法
═══════════════════════════════════════════════════════════════
  blender --background <目标.blend> \
    --python check_position_gate.py -- \
    --baseline <基准.blend> --report <报告.json> [--tol 1e-4] \
    [--allow-move "__P9_GROUND__"] [--objects-only "Example_Product_Root.001"]

为什么目标走命令行位置、基准走参数：
  `bpy.ops.wm.open_mainfile` 会**摧毁当前场景**，
  所以必须**先**把目标的所有包围盒量出来存成纯数据，**再**打开基准比对。

比对内容：每个同名物体的
  · 世界包围盒 min/max 三个轴
  · 顶点数（粗查几何有没有被换掉）
并报告新增/缺失的物体。
"""

import bpy
import json
import os
import sys

from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {"baseline": None, "report": None, "tol": 1e-4,
        "allow_move": "", "objects_only": ""}
i = 0
while i < len(argv):
    k = argv[i]
    if k == "--baseline":
        opts["baseline"] = argv[i + 1]; i += 2
    elif k == "--report":
        opts["report"] = argv[i + 1]; i += 2
    elif k == "--tol":
        opts["tol"] = float(argv[i + 1]); i += 2
    elif k == "--allow-move":
        opts["allow_move"] = argv[i + 1]; i += 2
    elif k == "--objects-only":
        opts["objects_only"] = argv[i + 1]; i += 2
    else:
        i += 1

if not opts["baseline"]:
    print("ARGS_ERROR: --baseline required"); sys.exit(2)
if not bpy.data.filepath:
    print("[PG] FATAL: 没有打开目标 .blend —— <目标.blend> 必须放在 `--` 之前")
    sys.exit(4)

log_lines = []


def log(m):
    print(f"[PG] {m}", flush=True)
    log_lines.append(m)


TARGET = bpy.data.filepath
BASELINE = os.path.abspath(opts["baseline"])
if not os.path.exists(BASELINE):
    log(f"FATAL: 基准工程不存在: {BASELINE}"); sys.exit(4)


def snapshot(tag):
    """量出当前场景所有可测物体的世界包围盒。返回纯数据。"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    types = {}
    for ob in bpy.context.scene.objects:
        pts = []
        try:
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            if me is not None and len(me.vertices):
                M = ob.matrix_world
                pts = [M @ v.co for v in me.vertices]
                ev.to_mesh_clear()
        except Exception:
            pts = []
        types[ob.name] = ob.type
        if not pts:
            continue
        out[ob.name] = {
            "min": [min(p[j] for p in pts) for j in range(3)],
            "max": [max(p[j] for p in pts) for j in range(3)],
            "n_verts": len(pts),
        }
    # 产品族：带子物体的 EMPTY（控制根）及其全部后代
    # ⚠️ 不能靠名字前缀猜（`Plane.001` 是竖直背板，不是产品零件）
    fam = set()
    for ob in bpy.context.scene.objects:
        if ob.type == "EMPTY" and ob.children:
            fam.add(ob.name)
            fam |= {c.name for c in ob.children_recursive}
    fam &= set(out)
    log(f"{tag}: 可测物体 {len(out)} / 场景物体 {len(bpy.context.scene.objects)}；"
        f"产品族 {len(fam)} 个（控制根 {[o.name for o in bpy.context.scene.objects if o.type == 'EMPTY' and o.children]}）")
    return out, types, fam


# ---------- 1. 先量目标（必须在 open_mainfile 之前）----------
tgt, tgt_types, tgt_fam = snapshot("目标")

# ---------- 2. 打开基准再量 ----------
bpy.ops.wm.open_mainfile(filepath=BASELINE)
base, base_types, base_fam = snapshot("基准")

# ---------- 3. 比对 ----------
tol = opts["tol"]
allow = {s.strip() for s in opts["allow_move"].split(",") if s.strip()}
only = {s.strip() for s in opts["objects_only"].split(",") if s.strip()}
if only:
    tgt = {k: v for k, v in tgt.items() if k in only}
    base = {k: v for k, v in base.items() if k in only}

common = sorted(set(tgt) & set(base))
added = sorted(set(tgt) - set(base))
removed = sorted(set(base) - set(tgt))

log(f"共同物体 {len(common)}；目标新增 {len(added)}；目标缺失 {len(removed)}")
if added:
    log(f"  目标新增: {added}")
if removed:
    log(f"  目标缺失: {removed}")

log("")
log(f"{'物体':<26}{'Δmin':>10}{'Δmax':>10}{'最大位移':>12}  判定")
rows = []
moved = []
for name in common:
    t, b = tgt[name], base[name]
    d = [max(abs(t["min"][j] - b["min"][j]),
             abs(t["max"][j] - b["max"][j])) for j in range(3)]
    dmax = max(d)
    ax = "XYZ"[d.index(dmax)]
    ok = dmax <= tol or name in allow
    verts_ok = (t["n_verts"] == b["n_verts"])
    flag = "OK" if (ok and verts_ok) else ("跳过(白名单)" if name in allow else "移动了")
    if not ok:
        moved.append({"object": name, "axis": ax, "max_delta_m": round(dmax, 6),
                      "delta_xyz": [round(v, 6) for v in d],
                      "n_verts_target": t["n_verts"], "n_verts_baseline": b["n_verts"],
                      "whitelisted": name in allow})
    if dmax > 1e-7 or not verts_ok:
        log(f"{name:<26}{d[0]:>10.6f}{d[1]:>10.6f}{d[2]:>10.6f}{dmax:>12.6f}  {flag} ({ax})")

if not moved:
    log("  （所有共同物体的包围盒都在容差内，无位移）")

# ---------- 4. 结论 ----------
real_moves = [m for m in moved if not m["whitelisted"]]
checks = []


def check(name, ok, detail):
    checks.append({"name": name, "pass": bool(ok), "detail": detail})
    log(f"[{'OK ' if ok else 'NG '}] {name}: {detail}")


check("无物体被意外移动", len(real_moves) == 0,
      f"移动 {len(real_moves)} 个" + (
          f": {[(m['object'], m['axis'], m['max_delta_m']) for m in real_moves[:6]]}"
          if real_moves else ""))
check("无物体缺失", len(removed) == 0, f"缺失 {removed}" if removed else "无")
check("顶点数未变（几何未被替换）",
      all(tgt[n]["n_verts"] == base[n]["n_verts"] for n in common),
      "全部一致" if all(tgt[n]["n_verts"] == base[n]["n_verts"] for n in common)
      else "有物体顶点数不同")

# 关键轴：产品在 up 轴（Z）上的底面必须一致（用真实产品族，不靠名字前缀猜）
prod_names = sorted((tgt_fam | base_fam) & set(common))
if prod_names:
    z_t = min(tgt[n]["min"][2] for n in prod_names)
    z_b = min(base[n]["min"][2] for n in prod_names)
    check("产品族 Z 底面一致（贴地未被破坏）", abs(z_t - z_b) <= tol,
          f"目标 {z_t:.6f} / 基准 {z_b:.6f}（{len(prod_names)} 个产品零件）")
    # 三轴产品族整体包围盒
    for j, ax in enumerate("XYZ"):
        lo_t = min(tgt[n]["min"][j] for n in prod_names)
        lo_b = min(base[n]["min"][j] for n in prod_names)
        hi_t = max(tgt[n]["max"][j] for n in prod_names)
        hi_b = max(base[n]["max"][j] for n in prod_names)
        check(f"产品族 {ax} 轴整体范围一致",
              abs(lo_t - lo_b) <= tol and abs(hi_t - hi_b) <= tol,
              f"目标 [{lo_t:.6f},{hi_t:.6f}] / 基准 [{lo_b:.6f},{hi_b:.6f}]")

n_pass = sum(1 for c in checks if c["pass"])
verdict = "PASS" if n_pass == len(checks) else "FAIL"
log(f"=== 位置门: {verdict} ({n_pass}/{len(checks)}) ===")

res = {
    "target_blend": TARGET,
    "baseline_blend": BASELINE,
    "tolerance_m": tol,
    "n_common": len(common),
    "added_in_target": added,
    "missing_in_target": removed,
    "moved": moved,
    "real_moves": real_moves,
    "allow_move": sorted(allow),
    "checks": checks,
    "verdict": verdict,
    "log": log_lines,
}
if opts["report"]:
    os.makedirs(os.path.dirname(os.path.abspath(opts["report"])), exist_ok=True)
    with open(opts["report"], "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    log(f"报告 -> {opts['report']}")

sys.exit(0 if verdict == "PASS" else 6)
