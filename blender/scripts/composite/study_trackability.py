# -*- coding: utf-8 -*-
"""研究：**用便宜的 2D 分析预测"这条片能不能做相机反求"**。

背景（为什么要做）
------------------
2026-10-09 实测发现：同一模型同规格的素材，有的能解（PASS/REVIEW）、有的解不出来（FAIL），
而**已有的探针指标都预测不了**：
  · 单步 FB 误差：FAIL 的 P2/P4 只有 0.003px（与 PASS 的片无异）✗
  · 长程 FB 曲线：PASS 的片反而更"糟"（实拍 U1 到 5.8px、微距 R1 到 46px）✗
所以本脚本**系统性地算一组 2D 特征**，再与"跟踪实测结果"做相关，找出真正有判别力的指标。

指标集（全部只读帧、不做 SfM）
------------------------------
| 特征 | 含义 | 假设 |
|---|---|---|
| `n_corners` | Shi-Tomasi 角点数 | 太少 ⇒ 无法解算 |
| `fb_short` | 逐帧前后向误差中位 | 纹理不稳定（AI 闪烁）⇒ 跟不住 |
| `lapvar` | 拉普拉斯方差（清晰度/纹理能量）| 太糊/太平滑 ⇒ 特征弱 |
| `gray_std` | 灰度标准差（对比度）| 太低 ⇒ 特征弱 |
| `entropy` | 灰度直方图熵 | 太低 ⇒ 纹理单调 |
| `flow_med` | 相邻帧光流位移中位 | 运动过大 ⇒ 跟踪难 |
| **`h_inlier_2/5/10`** | 帧 1 与帧 1+k 的**单应内点率** | 平面 ⇒ 高；3D 视差 ⇒ 低 |
| **`h_res_*`** | 单应拟合残差中位（px）| 同上 |
| `planarity` | 用"单应内点率随 k 的衰减"刻画平面性 | 平面场景更易解（R1 实证） |
| `flicker` | 相邻帧**低频**差异（结构性闪变）| AI 生成场景"呼吸" ⇒ 解算失败 |
| `blur_ratio` | 首帧高频能量 / 中位帧高频能量 | 运动模糊程度 |

用法：
  python study_trackability.py <clip.mp4> [...] --out study.json
"""
import argparse
import io
import json
import os
import sys

import cv2
import numpy as np


def _gray_frames(path, max_n=120):
    cap = cv2.VideoCapture(path)
    fr = []
    while len(fr) < max_n:
        ok, f = cap.read()
        if not ok:
            break
        fr.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
    cap.release()
    return fr


def _lk(a, b, pts, level=3, win=21):
    lk = dict(winSize=(win, win), maxLevel=level,
              criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    p1, st, _ = cv2.calcOpticalFlowPyrLK(a, b, pts.reshape(-1, 1, 2), None, **lk)
    return p1.reshape(-1, 2), st.reshape(-1) == 1


def homography_stats(fa, fb_img, pts, k=5):
    """帧 a 与帧 b（相距 k）的单应内点率与残差。"""
    p1, ok = _lk(fa, fb_img, pts, level=4, win=25)
    if ok.sum() < 20:
        return None, None
    src = pts[ok].astype(np.float32)
    dst = p1[ok].astype(np.float32)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 3.0, maxIters=2000, confidence=0.995)
    if H is None:
        return None, None
    m = mask.reshape(-1).astype(bool)
    inl = float(m.mean())
    proj = cv2.perspectiveTransform(src[m].reshape(-1, 1, 2), H).reshape(-1, 2)
    res = float(np.median(np.linalg.norm(proj - dst[m], axis=1))) if m.sum() else None
    return inl, res


def study(path, gap_ks=(2, 5, 10), max_n=120):
    fr = _gray_frames(path, max_n)
    if len(fr) < 8:
        return {"clip": path, "error": "too few frames"}
    f0 = fr[0]
    pts = cv2.goodFeaturesToTrack(f0, maxCorners=400, qualityLevel=0.01,
                                  minDistance=8, blockSize=7)
    n_corners = 0 if pts is None else int(len(pts))
    rep = {"clip": path, "n_frames": len(fr), "n_corners": n_corners,
           "size": [int(f0.shape[1]), int(f0.shape[0])]}
    if pts is None:
        return rep

    # 清晰度 / 对比度 / 熵
    rep["lapvar"] = round(float(cv2.Laplacian(f0, cv2.CV_64F).var()), 2)
    rep["gray_std"] = round(float(f0.std()), 2)
    hist = cv2.calcHist([f0], [0], None, [256], [0, 256]).ravel()
    p = hist / max(hist.sum(), 1)
    rep["entropy"] = round(float(-(p[p > 0] * np.log2(p[p > 0])).sum()), 3)

    # 运动量与闪烁
    flows, flicks = [], []
    cur = pts.reshape(-1, 2).astype(np.float32).copy()   # (N,2)；🔴 必须逐帧增量跟踪
    for i in range(1, min(len(fr), 41)):
        p1, ok = _lk(fr[i - 1], fr[i], cur, level=3, win=21)
        if ok.sum() >= 10:
            d = np.linalg.norm(p1[ok] - cur[ok], axis=1)
            flows.append(float(np.median(d)))
            cur[ok] = p1[ok]
        # 低频结构性差异（降采样后比较，排除高频噪声）
        a = cv2.resize(fr[i - 1], (160, 90)).astype(np.float32)
        b = cv2.resize(fr[i], (160, 90)).astype(np.float32)
        flicks.append(float(np.mean(np.abs(a - b))))
    rep["flow_med"] = round(float(np.median(flows)), 3) if flows else None
    rep["flicker"] = round(float(np.median(flicks)), 3) if flicks else None

    # 单应内点率随帧距的衰减 ⇒ 平面性/视差结构
    for k in gap_ks:
        if k >= len(fr):
            continue
        inl, res = homography_stats(f0, fr[k], pts, k=k)
        rep["h_ie_%d" % k] = None if inl is None else round(inl, 4)
        rep["h_res_%d" % k] = None if res is None else round(res, 3)
    # 2D 环路闭合：1→k→k' 的复合 与 1→k' 直接跟的差异。
    # 刚性场景（无论有无视差）两者应一致；**生成模型逐帧各自想象时会发散**。
    k1, k2 = gap_ks[0], gap_ks[-1]
    loops = []
    if k2 < len(fr):
        pa, oa = _lk(fr[0], fr[k1], pts, level=4, win=25)
        pb, ob = _lk(fr[k1], fr[k2], pa, level=4, win=25)
        pc, oc = _lk(fr[0], fr[k2], pts, level=4, win=25)
        m = oa & ob & oc
        if m.sum() >= 20:
            loops.append(float(np.median(np.linalg.norm(pb[m] - pc[m], axis=1))))
    rep["loop_err_px"] = round(loops[0], 3) if loops else None

    # 平面性：短帧距 vs 长帧距的内点率比（3D 场景会显著下降）
    a, b = rep.get("h_ie_%d" % gap_ks[0]), rep.get("h_ie_%d" % gap_ks[-1])
    rep["planarity_decay"] = (round(b / a, 4) if (a and b) else None)
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = [study(p) for p in a.clips]
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.out:
        with io.open(a.out, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
        print("-> " + os.path.abspath(a.out))


if __name__ == "__main__":
    main()
