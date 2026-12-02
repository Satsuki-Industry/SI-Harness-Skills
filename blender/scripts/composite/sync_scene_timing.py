"""
输出步骤 场景时序同步：把场景的 fps / 帧范围对齐到视频 clip。

═══════════════════════════════════════════════════════════════
为什么必须有这一步（实测发现，2026-09-24）
═══════════════════════════════════════════════════════════════
对照用户原始工程 `s5-黑色-相机跟踪.blend` 实测：

    scene.render.fps    = 60
    scene.frame_start   = 73
    scene.frame_end     = 97
    MovieClip           = 97 帧 @ 24 fps

两个问题：

  ① **fps 不匹配（60 vs 24，差 2.5 倍）**
     Camera Solver 约束按**帧号**取跟踪数据、不按时间，
     所以第 1..97 帧的相机位置都能对上；
     但 Blender 会把这段素材当 60 fps 播放 → 动作**快 2.5 倍**。

  ② **帧范围只有 73–97**
     clip 有 97 帧，按场景范围导出**只会出 25 帧**。
     （用户说明：这是他之前跑测试渲染时改的范围，**正常整段都要**。）

→ 本脚本把两者都对齐到 clip，并**验证**对齐结果。

用法：
  blender --background <in.blend> \
    --python sync_scene_timing.py -- --out <out.blend> [--report r.json] \
    [--fps 24] [--start 1] [--end 97]
"""

import bpy
import json
import os
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opts = {"out": None, "report": None, "fps": None, "start": None, "end": None}
i = 0
while i < len(argv):
    k = argv[i]
    if k == "--out":
        opts["out"] = argv[i + 1]; i += 2
    elif k == "--report":
        opts["report"] = argv[i + 1]; i += 2
    elif k == "--fps":
        opts["fps"] = float(argv[i + 1]); i += 2
    elif k == "--start":
        opts["start"] = int(argv[i + 1]); i += 2
    elif k == "--end":
        opts["end"] = int(argv[i + 1]); i += 2
    else:
        i += 1

log_lines = []


def log(m):
    print(f"[T] {m}", flush=True)
    log_lines.append(m)


if not bpy.data.filepath:
    print("[T] FATAL: 没有打开 .blend —— <blend> 必须放在 `--` 之前"); sys.exit(4)

sc = bpy.context.scene
r = sc.render
report = {"blend": bpy.data.filepath}

log(f"blend = {bpy.data.filepath}")
log("=== 改动前 ===")
log(f"  scene.render.fps = {r.fps} (fps_base={r.fps_base})")
log(f"  frame_start={sc.frame_start}  frame_end={sc.frame_end}")

# ---- 找 clip：优先用相机 Camera Solver 约束指向的 clip ----
clip = None
cam = sc.camera
if cam:
    for c in cam.constraints:
        if c.type == "CAMERA_SOLVER" and not c.mute:
            if getattr(c, "use_active_clip", False):
                # active clip = 最后一个被设为 active 的 clip；只有一个时就是它
                clip = bpy.data.movieclips[-1] if bpy.data.movieclips else None
                log(f"相机 {cam.name} 的 Camera Solver 用 active clip -> {clip.name if clip else None}")
            elif getattr(c, "clip", None):
                clip = c.clip
                log(f"相机 {cam.name} 的 Camera Solver 绑定 clip -> {clip.name}")
            break
if clip is None and bpy.data.movieclips:
    clip = bpy.data.movieclips[0]
    log(f"回退：使用第一个 movieclip -> {clip.name}")

if clip is None:
    log("⚠️ 场景里没有任何 movieclip，无法自动推导目标 fps / 帧范围")
    clip_fps = None
    clip_frames = None
else:
    clip_fps = float(clip.fps) if clip.fps else None
    clip_frames = int(clip.frame_duration)
    log(f"clip = {clip.name}: {clip_frames} 帧 @ {clip_fps} fps, "
        f"{clip.size[0]}x{clip.size[1]}")

# ---- 决定目标值 ----
target_fps = opts["fps"] if opts["fps"] is not None else clip_fps
target_start = opts["start"] if opts["start"] is not None else 1
target_end = opts["end"] if opts["end"] is not None else clip_frames

log("=== 目标 ===")
log(f"  fps        : {r.fps} -> {target_fps}")
log(f"  frame_start: {sc.frame_start} -> {target_start}")
log(f"  frame_end  : {sc.frame_end} -> {target_end}")
log(f"  （目标来自 {'命令行' if (opts['fps'] or opts['start'] or opts['end']) else 'clip 自身'}）")

if target_fps is None or target_end is None:
    log("FATAL: 无法确定目标 fps / frame_end"); sys.exit(5)

# ---- 施加 ----
r.fps = int(round(target_fps))
r.fps_base = 1.0
sc.frame_start = int(target_start)
sc.frame_end = int(target_end)
# 当前帧若落在范围外，夹回范围内，免得后续渲染取到无效帧
if not (sc.frame_start <= sc.frame_current <= sc.frame_end):
    log(f"  当前帧 {sc.frame_current} 在范围外 -> 夹到 {sc.frame_start}")
    sc.frame_set(sc.frame_start)

# ---- 🔴 渲染规格（分辨率 / 像素宽高比）也对齐到 clip（2026-09-30 补）----
#   为什么算进"时序/规格同步"：合成交付必须与素材**同规格**，否则渲染层与素材对不上。
#   ⚠️ 这一步**设置审计查不出来**：分辨率若恰好等于用户 startup 的值（本机 4500×4500），
#   审计会报"一致"，但那对本项目是错的 ⇒ 只能在这里显式对齐。
if clip is not None:
    before_res = [int(r.resolution_x), int(r.resolution_y),
                  int(r.resolution_percentage),
                  round(float(r.pixel_aspect_x), 6), round(float(r.pixel_aspect_y), 6)]
    r.resolution_x = int(clip.size[0])
    r.resolution_y = int(clip.size[1])
    r.resolution_percentage = 100
    r.pixel_aspect_x = 1.0
    r.pixel_aspect_y = 1.0
    log(f"  渲染规格: {before_res[0]}x{before_res[1]} @{before_res[2]}% -> "
        f"{int(r.resolution_x)}x{int(r.resolution_y)} @100%  aspect=1:1")
    report["resolution"] = {"before": before_res,
                            "after": [int(r.resolution_x), int(r.resolution_y),
                                      int(r.resolution_percentage), 1.0, 1.0]}

log("=== 改动后 ===")
log(f"  scene.render.fps = {r.fps} (fps_base={r.fps_base})")
log(f"  frame_start={sc.frame_start}  frame_end={sc.frame_end}  "
    f"共 {sc.frame_end - sc.frame_start + 1} 帧")

# ---- 校验 ----
checks = []


def check(name, ok, detail):
    checks.append({"name": name, "pass": bool(ok), "detail": detail})
    log(f"[{'OK ' if ok else 'NG '}] {name}: {detail}")


check("场景 fps 与 clip 一致",
      clip_fps is None or abs(r.fps - clip_fps) < 1e-6,
      f"scene={r.fps} clip={clip_fps}")
check("帧范围覆盖整个 clip",
      clip_frames is None or (sc.frame_start == 1 and sc.frame_end == clip_frames),
      f"scene={sc.frame_start}..{sc.frame_end} clip=1..{clip_frames}")
check("fps_base = 1.0（避免半帧率）", abs(r.fps_base - 1.0) < 1e-9, str(r.fps_base))
check("引擎 = CYCLES", sc.render.engine == "CYCLES", sc.render.engine)
if clip is not None:
    check("渲染分辨率与 clip 一致",
          int(r.resolution_x) == int(clip.size[0]) and int(r.resolution_y) == int(clip.size[1]),
          f"scene={int(r.resolution_x)}x{int(r.resolution_y)} "
          f"clip={int(clip.size[0])}x{int(clip.size[1])}")
    check("分辨率百分比 = 100 且像素宽高比 1:1",
          int(r.resolution_percentage) == 100
          and abs(r.pixel_aspect_x - 1.0) < 1e-9 and abs(r.pixel_aspect_y - 1.0) < 1e-9,
          f"{int(r.resolution_percentage)}% aspect={r.pixel_aspect_x}:{r.pixel_aspect_y}")
# ⚠️ `film_transparent` **不在这里判**（2026-09-30 更正）：它由**渲染/导出阶段**显式决定
#    （`export_alpha.py` 会设 True，`export_solid_bg.py` 会设 False），
#    而本步的基线上它是**用户偏好值**（本机 startup = False）。在这里要求 True
#    会把用户的设置判成失败 —— 那是**过时假设**，不是缺陷。
log(f"  [信息] film_transparent = {bool(r.film_transparent)}"
    f"（由导出阶段决定，本步不判）")
report["film_transparent"] = bool(r.film_transparent)

# 相机在首尾帧确实不同（证明时序改了之后跟踪仍然驱动相机）
if cam and clip_frames:
    bpy.context.view_layer.update()
    sc.frame_set(sc.frame_start)
    bpy.context.view_layer.update()
    a = cam.matrix_world.translation.copy()
    sc.frame_set(sc.frame_end)
    bpy.context.view_layer.update()
    b = cam.matrix_world.translation.copy()
    moved = (b - a).length
    check("相机在首帧→尾帧确有位移（跟踪仍生效）", moved > 1e-4,
          f"f{sc.frame_start}->f{sc.frame_end} Δ={moved:.5f} m")
    report["camera_motion"] = {"start": [round(v, 5) for v in a],
                               "end": [round(v, 5) for v in b],
                               "distance_m": round(moved, 5)}
    sc.frame_set(13 if 13 <= sc.frame_end else sc.frame_start)

n_pass = sum(1 for c in checks if c["pass"])
report["checks"] = checks
report["verdict"] = "PASS" if n_pass == len(checks) else "FAIL"
log(f"=== 校验 {report['verdict']} ({n_pass}/{len(checks)}) ===")

report["before"] = {"fps": None, "frame_start": None, "frame_end": None}
report["after"] = {"fps": r.fps, "fps_base": r.fps_base,
                   "frame_start": sc.frame_start, "frame_end": sc.frame_end}
if clip:
    report["clip"] = {"name": clip.name, "fps": clip_fps, "frames": clip_frames}

if opts["out"]:
    out = os.path.abspath(opts["out"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out):
        os.replace(out, out + ".bak")
        log(f"已备份旧的 -> {os.path.basename(out)}.bak")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    log(f"已保存 {out} ({os.path.getsize(out)/1048576:.1f} MB)")
    # 重新打开验证
    bpy.ops.wm.open_mainfile(filepath=out)
    s2 = bpy.context.scene
    log(f"--- 重新打开验证: fps={s2.render.fps} "
        f"range={s2.frame_start}..{s2.frame_end} ---")

if opts["report"]:
    report["log"] = log_lines
    with open(opts["report"], "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    log(f"报告 -> {opts['report']}")
log("DONE")
