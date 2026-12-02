# -*- coding: utf-8 -*-
"""诊断"镜头有没有视差"（SfM 是否退化）。

原理
----
纯旋转（或只绕光心转）的镜头：**任意两帧之间的对应点完全由一个单应解释**，
残差 ≈ 0 ⇒ **没有深度信息** ⇒ 任何 SfM/相机反求都是退化的（会解出巨大重投影误差）。
真实平移（有视差）时，近处与远处点的位移不一致 ⇒ **单应解释不了** ⇒ 残差显著。

输出：每对帧的
  · 单应内点数 / 中位残差（px）—— **≤1px 基本可判为"无视差/纯旋转"**
  · 全图平均绝对差（判断画面是否几乎没动）
用法：python parallax_probe.py <clip.mp4> [--pairs 1-61,1-121]
"""
import argparse
import json

import cv2
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("--pairs", default="1-31,1-61,1-121")
    a = ap.parse_args()

    cap = cv2.VideoCapture(a.clip)
    frames = {}
    idx = 0
    want = set()
    for tok in a.pairs.split(","):
        for v in tok.split("-"):
            want.add(int(v))
    while True:
        ok, f = cap.read()
        if not ok:
            break
        idx += 1
        if idx in want:
            frames[idx] = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    cap.release()

    out = []
    for tok in a.pairs.split(","):
        i, j = [int(v) for v in tok.split("-")]
        if i not in frames or j not in frames:
            continue
        A, B = frames[i], frames[j]
        mad = float(np.mean(np.abs(A.astype(np.float32) - B.astype(np.float32))))
        p0 = cv2.goodFeaturesToTrack(A, maxCorners=600, qualityLevel=0.01,
                                     minDistance=10, blockSize=7)
        p1, st, _ = cv2.calcOpticalFlowPyrLK(
            A, B, p0, None, winSize=(21, 21), maxLevel=3,
            criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
        ok = st.reshape(-1) == 1
        src = p0.reshape(-1, 2)[ok]
        dst = p1.reshape(-1, 2)[ok]
        if len(src) < 20:
            out.append({"pair": [i, j], "error": "too few matches"})
            continue
        H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 2.0)
        if H is None:
            out.append({"pair": [i, j], "error": "homography failed"})
            continue
        proj = cv2.perspectiveTransform(src.reshape(-1, 1, 2), H).reshape(-1, 2)
        res = np.linalg.norm(proj - dst, axis=1)
        inl = mask.reshape(-1).astype(bool)
        # 视差度量：单应内点残差中位
        out.append({"pair": [i, j], "mad_gray": round(mad, 3),
                    "n_matches": int(len(src)),
                    "n_inliers": int(inl.sum()),
                    "inlier_ratio": round(float(inl.mean()), 3),
                    "median_resid_px": round(float(np.median(res[inl])), 4) if inl.any() else None,
                    "p90_resid_px": round(float(np.percentile(res[inl], 90)), 4) if inl.any() else None})
    print(json.dumps(out, ensure_ascii=False, indent=1))
    # 结论
    good = [r for r in out if r.get("median_resid_px") is not None]
    if good:
        worst = max(r["median_resid_px"] for r in good)
        print("\n判定: " + ("⚠️ 单应残差全程 ≤1px ⇒ **几乎没有视差**（纯旋转/无视差镜头），"
                          "SfM 退化、解算必然崩" if worst <= 1.0
                          else f"最大中位残差 {worst:.2f}px ⇒ 有视差，SfM 不应退化"))


main()
