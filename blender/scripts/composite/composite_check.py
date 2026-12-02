"""
标定步骤 验证（第 2 步）：把 alpha 渲染帧与视频帧合成，输出可判读的验证图。

用 PIL 逐像素做 Alpha Over，行为完全可预期（不像 Blender 合成器接 mp4 那样
在后台模式下不可靠）。

关于"阴影"的处理（重要）
------------------------
色彩管理用 **Standard** 视图变换时：
  输出像素 = 物体反射光 + alpha × 阴影
因此合成时用 **alpha 作为混合量、RGB 原样**：
  out = plate × (1 − alpha) + render_rgb × alpha
这样才能让阴影**变暗**而不是变亮（用预乘假设会出错，实测会得到发白的鬼影）。

用法：
  python composite_check.py --alpha <alpha目录> --plate <视频> --outdir <目录> \
      [--frames 1,49,97] [--band 6] [--sheet]
"""

import argparse
import json
import os
import subprocess
import sys

try:
    from PIL import Image
except ImportError:
    print("需要 Pillow: pip install pillow"); sys.exit(2)


def log(m):
    print(f"[CMP] {m}", flush=True)


def ffmpeg_extract(video, frame, out_png):
    """用 ffmpeg 精确抽第 N 帧（0 基）。

    ⚠️ 实测踩坑：
      · `-ss <秒>` 放在 -i 前是**关键帧跳转**，抽到的不是目标帧；
      · 不加 `-fps_mode passthrough` 时 select 出来的帧会被复制填充。
    改用 `select=eq(n,N)` + `-fps_mode passthrough` 精确取帧。
    """
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-i", video,
           "-vf", f"select=eq(n\\,{frame})",
           "-fps_mode", "passthrough",
           "-frames:v", "1", out_png]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(out_png):
        return False, (r.stderr or "").strip()
    return True, ""


def fit_to(src, size):
    """等比缩放到能覆盖 size，再居中裁剪（避免拉伸与黑边）。"""
    tw, th = size
    sw, sh = src.size
    if (sw, sh) == (tw, th):
        return src
    scale = max(tw / sw, th / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    out = src.resize((nw, nh), Image.LANCZOS)
    left = (nw - tw) // 2
    top = (nh - th) // 2
    return out.crop((left, top, left + tw, top + th))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--alpha", required=True, help="alpha 渲染帧目录")
    ap.add_argument("--plate", required=True, help="视频文件")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--frames", default=None, help="逗号分隔的 clip 帧号")
    ap.add_argument("--frame-offset", type=int, default=1,
                    help="clip 帧 -> 视频帧 的偏移（默认 1：clip 从 1 开始）")
    ap.add_argument("--label", default="")
    a = ap.parse_args()

    outdir = os.path.abspath(a.outdir)
    os.makedirs(outdir, exist_ok=True)

    # 收集 alpha 帧
    afiles = sorted(f for f in os.listdir(a.alpha) if f.lower().endswith(".png"))
    if not afiles:
        log(f"alpha 目录没有 PNG: {a.alpha}"); sys.exit(3)

    if a.frames:
        want = [int(x) for x in a.frames.split(",") if x.strip()]
    else:
        want = []
        for f in afiles:
            try:
                want.append(int(f[1:5]))
            except Exception:
                pass

    plate_dir = os.path.join(outdir, "plate")
    os.makedirs(plate_dir, exist_ok=True)

    results = []
    for cf in want:
        af = os.path.join(a.alpha, f"f{cf:04d}.png")
        if not os.path.exists(af):
            log(f"跳过 frame {cf}：没有 alpha 帧"); continue
        vf = max(0, cf - a.frame_offset)
        pf = os.path.join(plate_dir, f"plate_{cf:04d}.png")
        ok, err = ffmpeg_extract(a.plate, vf, pf)
        if not ok:
            log(f"抽帧失败 frame {cf} (video {vf}): {err}"); continue

        base = Image.open(pf).convert("RGBA")
        ov = Image.open(af).convert("RGBA")
        # ⚠️ alpha 渲染分辨率与视频不同（如 67% → 1286x723 vs 1920x1080）。
        #    必须等比缩放+居中裁剪，否则会拉伸错位。
        target = ov.size
        base = fit_to(base, target)
        log(f"frame {cf}: plate {Image.open(pf).size} -> 对齐到 alpha {target}")

        bp = base.load(); op = ov.load()
        W, H = base.size
        out = Image.new("RGBA", (W, H))
        outp = out.load()
        for y in range(H):
            for x in range(W):
                br, bg, bb, _ = bp[x, y]
                orr, og, ob, oa = op[x, y]
                if oa == 0:
                    outp[x, y] = (br, bg, bb, 255)
                else:
                    t = oa / 255.0
                    inv = 1.0 - t
                    outp[x, y] = (
                        int(br * inv + orr * t),
                        int(bg * inv + og * t),
                        int(bb * inv + ob * t),
                        255,
                    )
        cp = os.path.join(outdir, f"check_frame{cf:04d}.png")
        out.convert("RGB").save(cp)
        results.append({"clip_frame": cf, "video_frame": vf,
                        "composite": cp, "alpha": af, "plate": pf})
        log(f"合成 frame {cf} (video {vf}) -> {cp}")

    # 拼图（便于一次读图判读多帧）
    sheet = None
    if results:
        imgs = [Image.open(r["composite"]).convert("RGB") for r in results]
        cw = 900
        scaled = [im.resize((cw, int(im.height * cw / im.width)), Image.LANCZOS)
                  for im in imgs]
        band = 26
        total_h = sum(im.height + band for im in scaled)
        sheet_img = Image.new("RGB", (cw, total_h), (20, 20, 20))
        y = 0
        for im, r in zip(scaled, results):
            sheet_img.paste(im, (0, y))
            y += im.height + band
        sheet = os.path.join(outdir, "check_sheet.png")
        sheet_img.save(sheet)
        log(f"拼图 -> {sheet}")

    with open(os.path.join(outdir, "check_report.json"), "w", encoding="utf-8") as f:
        json.dump({"results": results, "sheet": sheet,
                   "blend_note": ("判读标准：参考物体应①贴地 ②尺寸=真实米 "
                                  "③整段不飘 ④透视一致")},
                  f, ensure_ascii=False, indent=2)
    log("DONE")


if __name__ == "__main__":
    main()
