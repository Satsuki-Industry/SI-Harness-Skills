"""
verify_solve.py —— 相机解算的**独立**视觉验证（投影叠加版）

为什么需要它
------------
Blender 报的 average_error 是它自己解算时的重投影误差，属于自证。
本脚本做闭环复核：把**解算出的 3D 点**用**解算出的相机**投回画面。

和"渲染 3D 方块"版本的区别
--------------------------
先做过渲染版：在 3D 位置放实体方块、用 Camera Solver 约束渲染，再与原始帧叠加。
实测两个坑使得它不如本版本可靠：
  1. Blender 5.2 里 `scene.use_nodes = False` 不生效，渲染结果被合成器洗成不透明，
     alpha 恒为 1.0，透明叠加直接失效；
  2. 改用"黑底 + 绿色掩膜"绕过 alpha 后，4 采样的 Cycles 噪声本身是绿色调的，
     会被掩膜当成几何，整幅画面糊满噪点。
本版本**完全不经过渲染器**：直接用 Blender 自己的 `world_to_camera_view`
（解算相机 + 重建 3D 点）算出像素坐标，再用自写的 PNG 编码器叠加到原始帧上。
无噪声、无色彩管理歧义、秒级完成。

判读方法
--------
绿点若精确压在画面里对应的特征上 → 相机与结构都成立。
解算漂了的话，绿点会成片滑离画面特征，一眼可见。

用法：
  blender --background <tracked.blend> --python verify_solve.py -- \
      --outdir <目录> --platedir <抽好的原始帧目录> [--frames 1,150,300,370]
"""

import bpy
import sys
import os
import json
import struct
import zlib
import numpy as np
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"outdir": None, "platedir": None, "frames": "1,150,300,370",
         "max_points": 200, "radius": 3, "color_by_error": True}
    i = 0
    while i < len(argv):
        k, v = argv[i], (argv[i + 1] if i + 1 < len(argv) else None)
        if k == "--outdir": a["outdir"] = v; i += 2
        elif k == "--platedir": a["platedir"] = v; i += 2
        elif k == "--frames": a["frames"] = v; i += 2
        elif k == "--max-points": a["max_points"] = int(float(v)); i += 2
        elif k == "--radius": a["radius"] = int(float(v)); i += 2
        else: i += 1
    if not a["outdir"] or not a["platedir"]:
        print("ARGS_ERROR: --outdir / --platedir required"); sys.exit(2)
    return a


def log(m):
    print(f"[VERIFY] {m}", flush=True)


# ---------------------------------------------------------------- 极简 PNG 读写
# 绕开 Blender 的色彩管理：读像素用 'Non-Color' 取原始字节，写盘自己编码。

def write_png(path, w, h, rgba_u8):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgba_u8[y].tobytes()

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 6)))
        f.write(chunk(b"IEND", b""))


def read_raw(path):
    img = bpy.data.images.load(path, check_existing=False)
    try:
        img.colorspace_settings.name = "Non-Color"
    except Exception:
        pass
    iw, ih = img.size
    arr = np.empty(iw * ih * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    arr = arr.reshape(ih, iw, 4)[::-1]          # 自下而上 → 自上而下
    bpy.data.images.remove(img)
    return (np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), iw, ih


def draw_dot(img, cx, cy, r, rgb):
    h, w = img.shape[:2]
    x0, x1 = max(0, cx - r), min(w, cx + r + 1)
    y0, y1 = max(0, cy - r), min(h, cy + r + 1)
    if x0 >= x1 or y0 >= y1:
        return
    ys, xs = np.ogrid[y0:y1, x0:x1]
    m = (xs - cx) ** 2 + (ys - cy) ** 2 <= r * r
    sub = img[y0:y1, x0:x1]
    sub[m, 0] = rgb[0]
    sub[m, 1] = rgb[1]
    sub[m, 2] = rgb[2]


def main():
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    platedir = os.path.abspath(a["platedir"])
    os.makedirs(outdir, exist_ok=True)

    if not bpy.data.movieclips:
        log("ERROR: no MovieClip"); sys.exit(3)
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    if not recon.is_valid:
        log("ERROR: invalid reconstruction"); sys.exit(3)

    scene = bpy.context.scene
    fstart = clip.frame_start
    fend = clip.frame_start + clip.frame_duration - 1

    # ---- 相机（Camera Solver 约束驱动） ----
    cam_data = bpy.data.cameras.new("__verify_cam__")
    cam_data.sensor_width = float(clip.tracking.camera.sensor_width)
    cam_data.lens = float(clip.tracking.camera.focal_length)
    cam_obj = bpy.data.objects.new("__verify_cam__", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    con = cam_obj.constraints.new(type="CAMERA_SOLVER")
    try:
        if hasattr(con, "use_active_clip"):
            con.use_active_clip = False
        con.clip = clip
    except Exception as e:
        log(f"constraint warning: {e}")

    # ---- 取误差最小的一批 3D 点 ----
    pts = [(Vector(t.bundle), float(t.average_error))
           for t in obj.tracks if t.has_bundle]
    pts.sort(key=lambda p: p[1])
    pts = pts[:a["max_points"]]
    log(f"camera lens={cam_data.lens} sensor={cam_data.sensor_width}; "
        f"using {len(pts)} lowest-error bundle points "
        f"(err {pts[0][1]:.3f}..{pts[-1][1]:.3f} px)")

    solved = set(int(cf.frame) for cf in recon.cameras)
    W, H = int(clip.size[0]), int(clip.size[1])

    def grade(e):
        if e <= 0.5: return (0, 255, 60)      # 绿
        if e <= 1.0: return (255, 240, 0)     # 黄
        if e <= 2.0: return (255, 140, 0)     # 橙
        return (255, 40, 40)                  # 红

    frames = [int(x) for x in a["frames"].split(",") if x.strip()]
    results = []
    for f in frames:
        f = max(fstart, min(f, fend))
        plate = os.path.join(platedir, f"plate_{f:04d}.png")
        if not os.path.exists(plate):
            log(f"frame {f}: plate missing"); continue
        img, iw, ih = read_raw(plate)
        sx, sy = iw / float(W), ih / float(H)

        if f not in solved:
            log(f"frame {f}: NO SOLVED CAMERA —— 跳过（否则相机停在旧位姿，图会骗人）")
            results.append({"frame": f, "ok": False, "reason": "no solved camera"})
            continue

        scene.frame_set(f)
        bpy.context.view_layer.update()

        n_in, n_behind = 0, 0
        devs = []
        for B, err in pts:
            co = world_to_camera_view(scene, cam_obj, B)
            if co.z <= 0:
                n_behind += 1
                continue
            px, py = co.x * W, (1.0 - co.y) * H
            if not (0 <= px < W and 0 <= py < H):
                continue
            n_in += 1
            draw_dot(img, int(px * sx), int(py * sy), a["radius"], grade(err))
            # 与画面中心的最大偏离，用于判断点是否成片跑飞
            devs.append(((px - W / 2.0) / W, (py - H / 2.0) / H))

        vpath = os.path.join(outdir, f"verify_{f:04d}.png")
        write_png(vpath, iw, ih, img)
        row = {"frame": f, "png": vpath, "ok": True,
               "n_points_in_frame": n_in, "n_behind_camera": n_behind,
               "n_points_total": len(pts)}
        results.append(row)
        log(f"frame {f}: 投影落入画面 {n_in}/{len(pts)}  相机背后 {n_behind}  -> {vpath}")

    with open(os.path.join(outdir, "verify_report.json"), "w", encoding="utf-8") as fh:
        json.dump({"blend": bpy.data.filepath, "frames": results}, fh,
                  ensure_ascii=False, indent=2)
    log("DONE")


main()
