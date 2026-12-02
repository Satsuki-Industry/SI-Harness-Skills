"""
跟踪诊断可视化：把一帧画面渲染成"带坐标网格 + 标记质量着色"的标注图。

为什么需要它
------------
用户的核心建议（2026-09-23）："你也有视觉。完全可以从 blender 获取画面，
然后你来补点。"

本脚本是那个闭包的**看**这一半：
  · 叠一层带像素坐标标签的网格 → 我（或人）能直接读出任意位置的准确像素坐标
  · 把每条轨迹画成圆点，按重投影误差着色 → 一眼看出哪些点好、哪些烂
  · 标出目标区域（如产品占位区）的框 → 判断覆盖是否够

用法：
  blender --background <tracked.blend> --python viz_tracking_overlay.py -- \
      --outdir <目录> [--frame 97] [--scale 0.66] [--region 0.30,0.55,0.40,0.30]

产出：
  <outdir>/overlay_frame<frame>.png    标注图
  <outdir>/overlay_report.json         逐轨迹的像素坐标与质量分级
"""

import bpy
import sys
import os
import json
import math

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"outdir": None, "frame": None, "scale": 0.66, "region": None,
         "frame_image": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--outdir": a["outdir"] = argv[i + 1]; i += 2
        elif argv[i] == "--frame": a["frame"] = int(argv[i + 1]); i += 2
        elif argv[i] == "--scale": a["scale"] = float(argv[i + 1]); i += 2
        elif argv[i] == "--region": a["region"] = argv[i + 1]; i += 2
        elif argv[i] == "--frame-image": a["frame_image"] = argv[i + 1]; i += 2
        else: i += 1
    if not a["outdir"]:
        print("ARGS_ERROR: --outdir required"); sys.exit(2)
    return a


# ---------------------------------------------------------------- 绘制原语

class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [0.0] * (w * h * 4)

    def set(self, x, y, rgb, alpha=1.0):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 4
        p = self.px
        if alpha >= 1.0:
            p[i] = rgb[0]; p[i + 1] = rgb[1]; p[i + 2] = rgb[2]; p[i + 3] = 1.0
        else:
            ia = 1.0 - alpha
            p[i] = p[i] * ia + rgb[0] * alpha
            p[i + 1] = p[i + 1] * ia + rgb[1] * alpha
            p[i + 2] = p[i + 2] * ia + rgb[2] * alpha
            p[i + 3] = 1.0

    def vline(self, x, y0, y1, rgb, alpha=1.0):
        for y in range(max(0, y0), min(self.h, y1)):
            self.set(x, y, rgb, alpha)

    def hline(self, y, x0, x1, rgb, alpha=1.0):
        for x in range(max(0, x0), min(self.w, x1)):
            self.set(x, y, rgb, alpha)

    def circle(self, cx, cy, r, rgb, alpha=1.0, thickness=2):
        r2o = (r + thickness) ** 2
        r2i = max(0, (r - thickness)) ** 2
        for y in range(max(0, cy - r - thickness), min(self.h, cy + r + thickness + 1)):
            for x in range(max(0, cx - r - thickness), min(self.w, cx + r + thickness + 1)):
                d2 = (x - cx) ** 2 + (y - cy) ** 2
                if r2i <= d2 <= r2o:
                    self.set(x, y, rgb, alpha)

    def rect(self, x0, y0, x1, y1, rgb, alpha=1.0, thickness=2):
        for t in range(thickness):
            self.hline(y0 + t, x0, x1, rgb, alpha)
            self.hline(y1 - t, x0, x1, rgb, alpha)
            self.vline(x0 + t, y0, y1, rgb, alpha)
            self.vline(x1 - t, y0, y1, rgb, alpha)


# 4x6 点阵字体（够画数字和 A-Z 大写）
FONT = {
    "0": ["0110", "1001", "1001", "1001", "1001", "1001", "0110"],
    "1": ["0010", "0110", "0010", "0010", "0010", "0010", "0111"],
    "2": ["0110", "1001", "0001", "0010", "0100", "1000", "1111"],
    "3": ["1110", "0001", "0001", "0110", "0001", "0001", "1110"],
    "4": ["0010", "0110", "1010", "1010", "1111", "0010", "0010"],
    "5": ["1111", "1000", "1110", "0001", "0001", "1001", "0110"],
    "6": ["0110", "1000", "1110", "1001", "1001", "1001", "0110"],
    "7": ["1111", "0001", "0010", "0010", "0100", "0100", "0100"],
    "8": ["0110", "1001", "1001", "0110", "1001", "1001", "0110"],
    "9": ["0110", "1001", "1001", "0111", "0001", "0001", "0110"],
    "A": ["0110", "1001", "1001", "1111", "1001", "1001", "1001"],
    "B": ["1110", "1001", "1001", "1110", "1001", "1001", "1110"],
    "C": ["0110", "1001", "1000", "1000", "1000", "1001", "0110"],
    "D": ["1110", "1001", "1001", "1001", "1001", "1001", "1110"],
    "E": ["1111", "1000", "1000", "1110", "1000", "1000", "1111"],
    "F": ["1111", "1000", "1000", "1110", "1000", "1000", "1000"],
    "G": ["0110", "1001", "1000", "1011", "1001", "1001", "0111"],
    "H": ["1001", "1001", "1001", "1111", "1001", "1001", "1001"],
    "I": ["111", "010", "010", "010", "010", "010", "111"],
    "K": ["1001", "1001", "1010", "1100", "1010", "1001", "1001"],
    "L": ["1000", "1000", "1000", "1000", "1000", "1000", "1111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["1001", "1101", "1101", "1011", "1011", "1001", "1001"],
    "O": ["0110", "1001", "1001", "1001", "1001", "1001", "0110"],
    "P": ["1110", "1001", "1001", "1110", "1000", "1000", "1000"],
    "R": ["1110", "1001", "1001", "1110", "1010", "1001", "1001"],
    "S": ["0111", "1000", "1000", "0110", "0001", "0001", "1110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["1001", "1001", "1001", "1001", "1001", "1001", "0110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["1001", "1001", "0110", "0110", "0110", "1001", "1001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["1111", "0001", "0010", "0100", "1000", "1000", "1111"],
    "-": ["000", "000", "000", "111", "000", "000", "000"],
    ".": ["00", "00", "00", "00", "00", "00", "11"],
    ":": ["00", "11", "11", "00", "00", "11", "11"],
    "%": ["11001", "11010", "00100", "01000", "10110", "00110", "00000"],
    " ": ["00", "00", "00", "00", "00", "00", "00"],
}


def draw_text(canvas, x, y, text, rgb, scale=2):
    """用点阵字体画文字（仅大写字母/数字/少量符号）。"""
    text = text.upper()
    cx = x
    for ch in text:
        pat = FONT.get(ch)
        if pat is None:
            cx += 4 * scale
            continue
        pw = len(pat[0])
        for ry, row in enumerate(pat):
            for rx, bit in enumerate(row):
                if bit == "1":
                    for dy in range(scale):
                        for dx in range(scale):
                            canvas.set(cx + rx * scale + dx, y + ry * scale + dy, rgb)
        cx += (pw + 1) * scale
    return cx


def text_width(text, scale=2):
    total = 0
    for ch in text.upper():
        pat = FONT.get(ch)
        total += ((len(pat[0]) if pat else 4) + 1) * scale
    return total


# ---------------------------------------------------------------- 主流程

def main():
    a = parse_args()
    outdir = os.path.abspath(a["outdir"])
    os.makedirs(outdir, exist_ok=True)

    # ---- 找到 clip ----
    if not bpy.data.movieclips:
        print("[VIZ] ERROR: 当前 blend 里没有 MovieClip"); sys.exit(3)
    clip = bpy.data.movieclips[0]
    obj = clip.tracking.objects.active
    recon = obj.reconstruction
    W, H = clip.size
    print(f"[VIZ] clip={clip.name} size={W}x{H} tracks={len(obj.tracks)} "
          f"solve_valid={recon.is_valid} err={float(recon.average_error):.4f}px", flush=True)

    frame = a["frame"] or (clip.frame_start + clip.frame_duration - 1)
    frame = max(clip.frame_start, min(frame, clip.frame_start + clip.frame_duration - 1))
    scale = a["scale"]
    OW, OH = max(1, int(W * scale)), max(1, int(H * scale))
    print(f"[VIZ] frame={frame} output={OW}x{OH}", flush=True)

    # ---- 读画面 ----
    src = a["frame_image"]
    if src and os.path.exists(src):
        img = bpy.data.images.load(os.path.abspath(src))
    else:
        # 直接用 MovieClip 作为图像源
        img = bpy.data.images.new("__viz_plate__", W, H)
        img.source = "MOVIE"
        img.filepath = clip.filepath
    try:
        img.colorspace_settings.name = "sRGB"
    except Exception:
        pass

    canvas = Canvas(OW, OH)
    # 采样缩放
    try:
        if img.source == "MOVIE":
            img_user = img
        else:
            img_user = img
        src_px = list(img_user.pixels)
        sw, sh = img_user.size
    except Exception as e:
        print(f"[VIZ] 读像素失败: {e}"); sys.exit(4)

    for oy in range(OH):
        sy = min(sh - 1, int(oy / scale))
        for ox in range(OW):
            sx = min(sw - 1, int(ox / scale))
            si = (sy * sw + sx) * 4
            di = (oy * OW + ox) * 4
            canvas.px[di] = src_px[si]
            canvas.px[di + 1] = src_px[si + 1]
            canvas.px[di + 2] = src_px[si + 2]
            canvas.px[di + 3] = 1.0

    # ---- 网格（每 100 像素一条，带标签）----
    GRID = (0.0, 1.0, 0.0)
    step = 100
    for gx in range(0, W + 1, step):
        ox = int(gx * scale)
        canvas.vline(ox, 0, OH, GRID, 0.28)
        if gx and gx < W:
            draw_text(canvas, ox + 3, 4, str(gx), GRID, 2)
    for gy in range(0, H + 1, step):
        oy = int(gy * scale)
        canvas.hline(oy, 0, OW, GRID, 0.28)
        if gy and gy < H:
            draw_text(canvas, 3, oy + 3, str(gy), GRID, 2)
    # 边框
    canvas.rect(0, 0, OW - 1, OH - 1, (1.0, 1.0, 1.0), 0.55, 2)

    # ---- 目标区域框 ----
    if a["region"]:
        try:
            rx, ry, rw, rh = [float(v) for v in a["region"].split(",")]
            x0, y0 = int(rx * W * scale), int(ry * H * scale)
            x1, y1 = int((rx + rw) * W * scale), int((ry + rh) * H * scale)
            canvas.rect(x0, y0, x1, y1, (1.0, 0.85, 0.0), 0.95, 3)
            draw_text(canvas, x0 + 4, y0 + 4, "TARGET", (1.0, 0.85, 0.0), 2)
            print(f"[VIZ] 目标区域 px: x{x0}-{x1} y{y0}-{y1}", flush=True)
        except Exception as e:
            print(f"[VIZ] region 解析失败: {e}", flush=True)

    # ---- 轨迹 ----
    tracks = list(obj.tracks)
    errs = sorted(float(t.average_error) for t in tracks) if tracks else []
    med = errs[len(errs) // 2] if errs else 0.0

    def grade(e):
        if e <= 0.5: return "GOOD", (0.20, 1.0, 0.30)
        if e <= 1.0: return "OK", (0.95, 0.95, 0.15)
        if e <= 2.0: return "WARN", (1.0, 0.55, 0.05)
        return "BAD", (1.0, 0.15, 0.15)

    report = {"frame": frame, "clip_size": [W, H], "blend": bpy.data.filepath,
              "solve": {"is_valid": bool(recon.is_valid),
                        "average_error_px": round(float(recon.average_error), 4),
                        "n_cameras": len(recon.cameras)},
              "n_tracks": len(tracks), "median_track_error": round(med, 4),
              "tracks": []}

    for t in tracks:
        mk = sorted(t.markers, key=lambda m: abs(int(m.frame) - frame))
        if not mk:
            continue
        # 取离目标帧最近的 marker；换算成像素坐标（marker.co 是归一化，y 自下而上）
        best = min(t.markers, key=lambda m: abs(int(m.frame) - frame))
        cxf, cyf = best.co.x * W, (1.0 - best.co.y) * H
        ox, oy = int(cxf * scale), int(cyf * scale)
        e = float(t.average_error)
        g, col = grade(e)
        canvas.circle(ox, oy, 8, col, 0.95, 2)
        canvas.circle(ox, oy, 1, col, 1.0, 1)
        report["tracks"].append({
            "name": t.name, "grade": g,
            "error_px": round(e, 4),
            "marker_frame": int(best.frame),
            "px": [round(cxf, 1), round(cyf, 1)],
            "survives": bool(max(int(m.frame) for m in t.markers) >=
                             clip.frame_start + clip.frame_duration - 2),
            "len": len(t.markers),
        })

    # ---- 图例 ----
    lx, ly = 8, OH - 96
    canvas.rect(lx - 4, ly - 6, lx + 210, ly + 88, (0, 0, 0), 0.65, 1)
    for i, (label, col) in enumerate([("GOOD <0.5PX", (0.20, 1.0, 0.30)),
                                      ("OK   <1.0PX", (0.95, 0.95, 0.15)),
                                      ("WARN <2.0PX", (1.0, 0.55, 0.05)),
                                      ("BAD  >2.0PX", (1.0, 0.15, 0.15))]):
        yy = ly + i * 20
        canvas.circle(lx + 8, yy + 6, 6, col, 0.95, 2)
        draw_text(canvas, lx + 22, yy, label, (1, 1, 1), 2)

    # ---- 写出 PNG ----
    out_img = bpy.data.images.new(f"overlay_{frame}", OW, OH, alpha=False)
    out_img.pixels = canvas.px
    out_img.filepath_raw = os.path.join(outdir, f"overlay_frame{frame}.png")
    out_img.file_format = "PNG"
    out_img.save()
    print(f"[VIZ] 标注图 -> {out_img.filepath_raw}", flush=True)

    # 覆盖统计
    def in_region(px):
        if not a["region"]:
            return None
        rx, ry, rw, rh = [float(v) for v in a["region"].split(",")]
        nx, ny = px[0] / W, px[1] / H
        return rx <= nx <= rx + rw and ry <= ny <= ry + rh

    if a["region"]:
        inside = [t for t in report["tracks"] if in_region(t["px"])]
        report["region_coverage"] = {
            "region": a["region"],
            "n_tracks_inside": len(inside),
            "n_good_inside": sum(1 for t in inside if t["grade"] in ("GOOD", "OK")),
        }
        print(f"[VIZ] 目标区覆盖: {report['region_coverage']}", flush=True)

    with open(os.path.join(outdir, "overlay_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("[VIZ] DONE", flush=True)


main()
