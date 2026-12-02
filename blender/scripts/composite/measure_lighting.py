"""
落地与光照步骤 之 1：从视频帧测量光照契约（光照匹配的输入）

为什么要"测量"而不是"凭感觉调"
------------------------------
产品合成最容易穿帮的不是产品本身，而是**光影对不上**。
观众对"阴影方向不一致"极度敏感（大脑判断物体是否真在空间里的核心线索），
对产品细节的记忆反而模糊。所以光照要按证据来。

本脚本输出「光照契约」的**可测部分**：
  · 亮度分布（p5/p50/p95）→ 决定环境光强度与曝光
  · 白平衡估计（灰世界）→ 决定环境色温
  · 最亮区域位置 → 主光方位线索（顶光/侧光/左/右）
  · 对比度/光比 → 决定补光强度
  · 品牌色/主色调 → 决定环境染色

**不做**的：不生成 HDRI（那是 ⑤b 的事）、不自动摆灯（方向要结合场景语义判断）。

用法：
  python measure_lighting.py --plate <视频帧图> --outdir <目录> \
      [--rows 4 --cols 8] [--tag v1]
  或者传目录：--plate <帧目录>（批量测多帧并给出稳定性）
"""

import argparse
import json
import os
import sys

try:
    from PIL import Image
    import numpy as np
except ImportError:
    print("需要 Pillow 与 numpy"); sys.exit(2)


def log(m):
    print(f"[LIGHT] {m}", flush=True)


def srgb_to_linear(x):
    x = np.asarray(x, dtype=np.float64)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x):
    x = np.clip(np.asarray(x, dtype=np.float64), 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1 / 2.4)) - 0.055)


def luminance_linear(rgb):
    """线性空间相对亮度（Rec.709 系数）。"""
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def colour_temperature_from_rgb(r, g, b):
    """粗略色温估计（McCamy 近似，基于 xy 色度）。

    仅作**参考量级**：AI 视频的白平衡本身不一定准，这里给的是相对倾向。
    """
    r = max(r, 1e-6); g = max(g, 1e-6); b = max(b, 1e-6)
    X = 0.4124 * r + 0.3576 * g + 0.1805 * b
    Y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    Z = 0.0193 * r + 0.1192 * g + 0.9505 * b
    s = X + Y + Z
    if s < 1e-9:
        return None
    x, y = X / s, Y / s
    if abs(y - 0.1858) < 1e-9:
        return None
    n = (x - 0.3320) / (0.1858 - y)
    CCT = 449.0 * n ** 3 + 3525.0 * n ** 2 + 6823.3 * n + 5520.33
    return float(CCT)


def analyse_frame(path, rows, cols):
    im = Image.open(path).convert("RGB")
    arr = np.asarray(im).astype(np.float64) / 255.0
    lin = srgb_to_linear(arr)
    lum = luminance_linear(lin)
    H, W = lum.shape

    p = np.percentile(lum, [1, 5, 25, 50, 75, 95, 99])

    # 灰世界白平衡（只看中高亮、排除极暗区，避免暗部噪声主导）
    mask = lum > np.percentile(lum, 40)
    if mask.sum() < 100:
        mask = np.ones_like(lum, dtype=bool)
    mean_rgb = np.array([lin[..., i][mask].mean() for i in range(3)])

    # 最亮区域 → 主光方位线索
    thr = np.percentile(lum, 99)
    ys, xs = np.nonzero(lum >= thr)
    if len(xs):
        bright_cx = float(xs.mean() / W)
        bright_cy = float(ys.mean() / H)
        bright_lum = float(lum[lum >= thr].mean())
    else:
        bright_cx = bright_cy = bright_lum = None

    # 分区亮度：给"顶光/侧光"判断用
    grid = []
    for ri in range(rows):
        rowvals = []
        for ci in range(cols):
            y0 = int(H * ri / rows); y1 = int(H * (ri + 1) / rows)
            x0 = int(W * ci / cols); x1 = int(W * (ci + 1) / cols)
            rowvals.append(round(float(lum[y0:y1, x0:x1].mean()), 5))
        grid.append(rowvals)

    # 光比：中位亮区 vs 中位暗区
    l_p75, l_p25 = np.percentile(lum, 75), np.percentile(lum, 25)
    ratio = float(l_p75 / max(l_p25, 1e-6))
    stops = float(np.log2(max(ratio, 1e-6)))

    return {
        "file": os.path.basename(path),
        "size": [W, H],
        "luminance_percentiles": {
            "p1": round(float(p[0]), 5), "p5": round(float(p[1]), 5),
            "p25": round(float(p[2]), 5), "p50": round(float(p[3]), 5),
            "p75": round(float(p[4]), 5), "p95": round(float(p[5]), 5),
            "p99": round(float(p[6]), 5),
        },
        "mean_luminance": round(float(lum.mean()), 5),
        "contrast_p75_p25": round(ratio, 3),
        "contrast_stops": round(stops, 3),
        "grey_world_linear_rgb": [round(float(v), 5) for v in mean_rgb],
        "grey_world_ratio_rgb": [round(float(v / max(mean_rgb.max(), 1e-9)), 4)
                                 for v in mean_rgb],
        "estimated_cct_kelvin": (round(colour_temperature_from_rgb(*mean_rgb), 1)
                                 if mean_rgb.max() > 1e-6 else None),
        "brightest_region": {"cx": round(bright_cx, 4) if bright_cx else None,
                             "cy": round(bright_cy, 4) if bright_cy else None,
                             "mean_lum": round(bright_lum, 5) if bright_lum else None},
        "luminance_grid": grid,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plate", required=True, help="帧图或帧目录")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--rows", type=int, default=4)
    ap.add_argument("--cols", type=int, default=8)
    ap.add_argument("--tag", default="v1")
    a = ap.parse_args()

    outdir = os.path.abspath(a.outdir)
    os.makedirs(outdir, exist_ok=True)

    if os.path.isdir(a.plate):
        files = sorted(os.path.join(a.plate, f) for f in os.listdir(a.plate)
                       if f.lower().endswith((".png", ".jpg", ".jpeg")))
    else:
        files = [os.path.abspath(a.plate)]
    if not files:
        log("没有找到帧图"); sys.exit(3)

    results = [analyse_frame(f, a.rows, a.cols) for f in files]
    for r in results:
        lp = r["luminance_percentiles"]
        log(f"{r['file']}: p5={lp['p5']:.4f} p50={lp['p50']:.4f} p95={lp['p95']:.4f} "
            f"| 光比 {r['contrast_p75_p25']:.2f} ({r['contrast_stops']:.2f} 档) "
            f"| CCT≈{r['estimated_cct_kelvin']}K "
            f"| 最亮区 ({r['brightest_region']['cx']}, {r['brightest_region']['cy']})")

    # 多帧一致性（决定"光照是否全段稳定"——这是 ④ 提示词阶段就该保证的）
    summary = {"n_frames": len(results), "per_frame": results}
    if len(results) > 1:
        def spread(key_path):
            vals = []
            for r in results:
                v = r
                for k in key_path:
                    v = v[k]
                if v is not None:
                    vals.append(v)
            if not vals:
                return None
            return round((max(vals) - min(vals)) / max(abs(sum(vals) / len(vals)), 1e-9), 4)
        summary["stability"] = {
            "p50_relative_spread": spread(["luminance_percentiles", "p50"]),
            "p95_relative_spread": spread(["luminance_percentiles", "p95"]),
            "cct_relative_spread": spread(["estimated_cct_kelvin"]),
            "brightest_cx_spread": spread(["brightest_region", "cx"]),
        }
        log(f"多帧稳定性: {summary['stability']}")

    # 给 Blender 用的建议值（**建议，不是规范**——需人判断）
    med = results[len(results) // 2]
    lp = med["luminance_percentiles"]
    key_cx = med["brightest_region"]["cx"]
    key_cy = med["brightest_region"]["cy"]
    hint = {
        "world_strength_hint": round(float(lp["p25"]), 4),
        "key_light_relative_hint": round(float(max(lp["p95"] - lp["p25"], 1e-4)), 4),
        "key_light_screen_position": [key_cx, key_cy],
        "key_light_azimuth_guess": ("顶光/正上方" if (key_cy is not None and key_cy < 0.2)
                                    else ("偏上" if key_cy is not None and key_cy < 0.5 else "偏下")),
        "fill_relative_hint": round(float(lp["p25"] / max(lp["p95"], 1e-6)), 4),
        "cct_kelvin": med["estimated_cct_kelvin"],
        "note": "这些是**测量建议**，不是自动摆灯指令；灯位方向需结合场景语义确认",
    }
    summary["hints_for_blender"] = hint
    log(f"建议值: {hint}")

    p = os.path.join(outdir, f"lighting_contract_{a.tag}.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    log(f"写出 {p}")


if __name__ == "__main__":
    main()
