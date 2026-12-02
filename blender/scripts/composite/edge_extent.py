# -*- coding: utf-8 -*-
"""量出**一条直线到底在画面哪一段才真的是那条边**（按垂直于线的阶跃强度）。

动机：Hough 合并会把**箱盖远边**和**左侧地形线**接成一条（实测远边检出的 x 从 6 开始，
而箱盖左角在 x≈150 之外）⇒ 拿这条线算方向/四角都会错。
做法：沿直线逐点取**垂直于线的亮度阶跃** |I(p+n·d) − I(p−n·d)|，
      找连续超过阈值的区间 ⇒ 这就是该边的真实支撑区间（= 该边的两端点 = 箱盖两角）。

用法：
  python edge_extent.py <图.png> --line "x1,y1,x2,y2" [--half 6] [--thr-ratio 0.45]
"""
import argparse
import io
import json
import math

import cv2
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plate")
    ap.add_argument("--line", required=True)
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--half", type=float, default=6.0)
    ap.add_argument("--thr-ratio", type=float, default=0.45)
    ap.add_argument("--gap", type=int, default=40)
    a = ap.parse_args()

    img = cv2.imdecode(np.fromfile(a.plate, dtype=np.uint8), cv2.IMREAD_COLOR)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(float)
    H, W = gray.shape

    x1, y1, x2, y2 = [float(v) for v in a.line.split(",")]
    L = int(math.hypot(x2 - x1, y2 - y1))
    ts = np.linspace(0.0, 1.0, L)
    xs = x1 + ts * (x2 - x1)
    ys = y1 + ts * (y2 - y1)
    # 垂直于线的单位法向
    dx, dy = (x2 - x1) / L, (y2 - y1) / L
    nx, ny = -dy, dx

    step = np.zeros(L)
    for i in range(L):
        px, py = xs[i], ys[i]
        ax, ay = px + nx * a.half, py + ny * a.half
        bx, by = px - nx * a.half, py - ny * a.half
        if not (1 <= ax < W - 1 and 1 <= ay < H - 1 and 1 <= bx < W - 1 and 1 <= by < H - 1):
            step[i] = np.nan
            continue
        va = gray[int(round(ay)), int(round(ax))]
        vb = gray[int(round(by)), int(round(bx))]
        step[i] = abs(va - vb)

    valid = step[~np.isnan(step)]
    thr = a.thr_ratio * (np.percentile(valid, 95) if valid.size else 0.0) if valid.size else 0.0
    hit = np.nan_to_num(step, nan=0.0) >= max(thr, 8.0)

    # 最长连续段（允许小 gap）
    best = (0, -1); cur = -1; gap = 0
    for i, h in enumerate(hit):
        if h:
            if cur < 0:
                cur = i
            gap = 0
            if i - cur > best[1] - best[0]:
                best = (cur, i)
        else:
            gap += 1
            if cur >= 0 and gap > a.gap:
                cur = -1
    i0, i1 = best
    out = {"plate": a.plate, "line": [x1, y1, x2, y2], "L": L,
           "thr": round(float(thr), 2), "step_p95": round(float(np.percentile(valid, 95)), 2)
           if valid.size else None,
           "span_px": [i0, i1], "span_len": int(i1 - i0),
           "endpoint_a": [round(float(xs[i0]), 1), round(float(ys[i0]), 1)],
           "endpoint_b": [round(float(xs[i1]), 1), round(float(ys[i1]), 1)],
           "step_profile_every_50px": [round(float(step[k]), 1) if not np.isnan(step[k]) else None
                                       for k in range(0, L, 50)]}
    print("[EXT] " + json.dumps(out, ensure_ascii=False, indent=1), flush=True)
    if a.out_json:
        json.dump(out, io.open(a.out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


main()
