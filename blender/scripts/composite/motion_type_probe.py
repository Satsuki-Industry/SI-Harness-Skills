# -*- coding: utf-8 -*-
"""测"运动类型"：区分「沿视轴平移（推近/拉远）」与「含旋转的运镜」，并给出平面性指标。

为什么需要它
------------
曾有一条结论"平面场景 + 纯平移 ⇒ 相机反求退化或无解"，**已被实测推翻**：
项目里的前推镜头（沙漠 / 白色 / 黑色）与实拍书桌全部 PASS 0.41–0.74，
其中一条 10 帧单应内点率是 **1.000（纯平面）**也照样 PASS 0.736。
⇒ 真正常见的失败来自**视场变化过大 / 特征大量移出画面**与**自相似纹理误匹配**。

指标：
  · `scale`  —— 帧 1→k 的仿射缩放比（>1 推近、<1 拉远、远离 1 说明视场变化大）
  · `proj`   —— 单应投影分量（约 0 表示近似沿视轴平移）
  · `inlier` —— 单应内点率（高 ⇒ 画面近似单平面；低 ⇒ 有明显视差或匹配混乱）

用法：
  python motion_type_probe.py <clip.mp4> [...] [--gap 20]
"""
import argparse
import os

import cv2
import numpy as np


def analyze(path, k=20):
    cap = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
    cap.release()
    if len(frames) < 3:
        return None
    k = min(k, len(frames) - 1)
    a, b = frames[0], frames[k]
    p0 = cv2.goodFeaturesToTrack(a, 800, 0.01, 6)
    if p0 is None:
        return None
    lk = dict(winSize=(31, 31), maxLevel=5,
              criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 0.01))
    p1, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p0, None, **lk)
    ok = st.reshape(-1) == 1
    if ok.sum() < 20:
        return None
    src = p0.reshape(-1, 2)[ok].astype(np.float32)
    dst = p1.reshape(-1, 2)[ok].astype(np.float32)
    H, m = cv2.findHomography(src, dst, cv2.RANSAC, 3.0, maxIters=3000, confidence=0.995)
    if H is None:
        return None
    H = H / H[2, 2]
    proj = float(max(abs(H[2, 0]), abs(H[2, 1])))
    s = np.linalg.svd(H[:2, :2], compute_uv=False)
    scale = float(np.mean(s))
    inl = float(m.mean()) if m is not None else 0.0
    return dict(gap=k, proj=proj, scale=scale, inlier=inl,
                rot_ratio=float(min(s) / max(s, 1e-9)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--gap", type=int, default=20)
    a = ap.parse_args()
    print("%-34s %6s %9s %8s %8s %9s" % ("片段", "帧距", "投影分量", "缩放", "内点率", "各向异性"))
    for p in a.clips:
        if not os.path.exists(p):
            print("%-34s 文件不存在" % os.path.basename(p)[:34]); continue
        r = analyze(p, a.gap)
        if not r:
            print("%-34s 分析失败" % os.path.basename(p)[:34]); continue
        print("%-34s %6d %9.4f %8.3f %8.3f %9.3f" % (
            os.path.basename(p)[:34], r["gap"], r["proj"], r["scale"], r["inlier"],
            r["rot_ratio"]))


if __name__ == "__main__":
    main()
