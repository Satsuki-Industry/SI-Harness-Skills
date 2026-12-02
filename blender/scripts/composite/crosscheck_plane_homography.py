# -*- coding: utf-8 -*-
"""独立单应分带交叉验证 —— 量出"解算对画面哪一块有效"。

它解决什么
----------
`verify_solve.py` 把**重建的 3D 点**用**解算的相机**投回原帧 —— 点与相机同源同一次 BA，
所以那只是**拟合复核**，证明不了相机物理正确。
真正的**留出观测验证**需要另做设计（前段定 3D、尾段留 2D 观测）。
本脚本走的是第三条路：**换估计器 ＋ 换对应关系**。

做法
----
1. 用 OpenCV **SIFT + RANSAC 独立估计**帧 1 → 帧 f 的单应 `Hs`；
2. 用"解算相机 ＋ 帧 1 的主平面"导出**平面诱导单应**
   `Hp = K_eff · (R_f + t_f·nᵀ/d) · K_eff⁻¹`（`R_f,t_f` 由 `inverse(cf.matrix)` 给出）；
3. 把 SIFT 的**内点**经 `Hp` 投过去，与 SIFT 自己的匹配位置比残差；
4. **按画面分带**报残差，并输出"青色＝SIFT 独立单应网格 / 品红＝解算预测单应网格"的叠加图。

怎么读
------
· **主体所在带**的残差小（亚像素~2 px）⇒ 解算在**它有点的地方**被独立证据支持；
· **没有轨迹的带**残差大 ⇒ 那是**外推**，不是"解算飘了"，但也**不能当成可信区**；
· 两套网格在某处分开了，就说明超出适用范围了 —— 这是写"适用范围"的原始依据。

⚠️ 标签要诚实：这是**"独立估计器 ＋ 独立对应关系"的几何一致性校验**，
   **不是留出观测验证**（用的是同一批帧，只是换了估计器与匹配）。
⚠️ 它验证的是**平面诱导的那一层几何**（主平面上的点），不是整台相机的全部自由度。

依赖：`opencv-python`（`cv2`）＋ `numpy`。
前置：先跑 `export_plane_cam.py` 得到导出 JSON。

用法：
  python crosscheck_plane_homography.py \
      --export <export.json> --video <源视频.mp4> --outdir <输出目录>
"""
import argparse
import json
import os

import cv2
import numpy as np


def load_frame(path, idx):
    cap = cv2.VideoCapture(path)
    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
    ok, fr = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"cannot read frame {idx} from {path}")
    return fr


def match_homography(g1, g2, ratio=0.75, ransac_px=3.0):
    sift = cv2.SIFT_create(nfeatures=10000)
    k1, d1 = sift.detectAndCompute(g1, None)
    k2, d2 = sift.detectAndCompute(g2, None)
    if d1 is None or d2 is None:
        return None, None, None, None
    bf = cv2.BFMatcher()
    m = bf.knnMatch(d1, d2, k=2)
    good = [x for x, y in (p for p in m if len(p) == 2) if x.distance < ratio * y.distance]
    if len(good) < 30:
        return None, None, None, None
    src = np.float32([k1[g.queryIdx].pt for g in good]).reshape(-1, 1, 2)
    dst = np.float32([k2[g.trainIdx].pt for g in good]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, ransac_px,
                                 maxIters=5000, confidence=0.999)
    if H is None or mask is None:
        return None, None, None, None
    mask = mask.ravel().astype(bool)
    return H, src.reshape(-1, 2), dst.reshape(-1, 2), mask


def warp_px(H, pts):
    p = np.hstack([pts, np.ones((len(pts), 1))]) @ H.T
    return p[:, :2] / p[:, 2:3]


def warp_pred(Hp, pix, W, H):
    """Hp 作用在归一化 (u, y 向上) 空间；输入/输出都是像素 (y 向下)。"""
    p = np.stack([pix[:, 0] / W, 1.0 - pix[:, 1] / H, np.ones(len(pix))], axis=1)
    q = p @ Hp.T
    q = q[:, :2] / q[:, 2:3]
    return np.stack([q[:, 0] * W, (1.0 - q[:, 1]) * H], axis=1)


def grid_pred(Hp, W, H, step=160):
    lines = []
    for x in np.arange(0, W, step):
        ys = np.arange(0, H, 4.0)
        lines.append(warp_pred(Hp, np.stack([np.full_like(ys, float(x)), ys], axis=1), W, H))
    for y in np.arange(0, H, step):
        xs = np.arange(0, W, 4.0)
        lines.append(warp_pred(Hp, np.stack([xs, np.full_like(xs, float(y))], axis=1), W, H))
    return lines


def grid_sift(Hs, W, H, step=160):
    lines = []
    for x in np.arange(0, W, step):
        ys = np.arange(0, H, 4.0)
        lines.append(warp_px(Hs, np.stack([np.full_like(ys, float(x)), ys], axis=1)))
    for y in np.arange(0, H, step):
        xs = np.arange(0, W, 4.0)
        lines.append(warp_px(Hs, np.stack([xs, np.full_like(xs, float(y))], axis=1)))
    return lines


def draw(img, lines, color, thick=1):
    h, w = img.shape[:2]
    for ln in lines:
        ok = np.isfinite(ln).all(axis=1)
        pts = ln[ok]
        if len(pts) < 2:
            continue
        run = []
        for p in pts:
            if -6000 < p[0] < w + 6000 and -6000 < p[1] < h + 6000:
                run.append(p)
            else:
                if len(run) > 1:
                    cv2.polylines(img, [np.int32(np.array(run))], False, color, thick, cv2.LINE_AA)
                run = []
        if len(run) > 1:
            cv2.polylines(img, [np.int32(np.array(run))], False, color, thick, cv2.LINE_AA)


def imwrite_unicode(path, img, quality=92):
    """⚠️ 中文/非 ASCII 路径下 cv2.imwrite **静默失败**（不报错、不写文件）。
    一律走 imencode ＋ 二进制写盘。"""
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError(f"imencode failed for {path}")
    with open(path, "wb") as f:
        f.write(buf.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", required=True, help="export_plane_cam.py 的产物")
    ap.add_argument("--video", required=True, help="源视频（抽原始帧用）")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--bands", default="0.30,0.55",
                    help="帧 1 上的分带边界（画面高度比例），默认 0.30,0.55 → 上/中/下三带")
    ap.add_argument("--overlay", action="store_true", help="输出双网格叠加图")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)

    ex = json.load(open(a.export, encoding="utf-8"))
    W, H = ex["size"]
    kx, ky = ex["K_norm"][0][0], ex["K_norm"][1][1]
    # ⚠️ 只有前两列取负；把 0.5 那一列也取负会得到另一个错答案
    K = np.array([[-kx, 0.0, 0.5], [0.0, -ky, 0.5], [0.0, 0.0, 1.0]])
    Kinv = np.linalg.inv(K)
    n = np.array(ex["plane_normal"], dtype=float)
    d = float(ex["plane_d"])
    cut = [float(x) for x in a.bands.split(",")]

    g1 = cv2.cvtColor(load_frame(a.video, 0), cv2.COLOR_BGR2GRAY)
    rows = []
    for fs, Mraw in sorted(ex["cameras"].items(), key=lambda kv: int(kv[0])):
        f = int(fs)
        if f == 1:
            continue
        M = np.array(Mraw, dtype=float)
        if M.shape[0] == 3:
            M = np.vstack([M, [0, 0, 0, 1]])
        # cf.matrix 是 camera->world ⇒ 取逆才是 world->camera
        M = np.linalg.inv(M)[:3]
        R, t = M[:3, :3], M[:3, 3]
        Hp = K @ (R + np.outer(t, n) / d) @ Kinv

        frame = load_frame(a.video, f - 1)
        gf = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        Hs, src, dst, mask = match_homography(g1, gf)
        if Hs is None:
            print(f"[XCHK] frame {f}: SIFT 匹配不足，跳过", flush=True)
            continue
        pred = warp_pred(Hp, src[mask], W, H)
        res = np.linalg.norm(pred - dst[mask], axis=1)
        y1 = src[mask][:, 1]
        edges = [0.0] + cut + [1.0]
        bands = {}
        for i in range(len(edges) - 1):
            lo, hi = edges[i] * H, edges[i + 1] * H
            sel = (y1 >= lo) & (y1 < hi)
            key = f"{edges[i]:.2f}-{edges[i+1]:.2f}H"
            bands[key] = {"n": int(sel.sum()),
                          "median_px": (round(float(np.median(res[sel])), 3) if sel.any() else None)}
        row = {
            "frame": f,
            "sift_inliers": int(mask.sum()),
            "resid_median_px": round(float(np.median(res)), 3),
            "resid_p25_px": round(float(np.percentile(res, 25)), 3),
            "resid_p75_px": round(float(np.percentile(res, 75)), 3),
            "frac_within_2px": round(float((res < 2.0).mean()), 4),
            "frac_within_5px": round(float((res < 5.0).mean()), 4),
            "bands": bands,
        }
        rows.append(row)
        print(f"[XCHK] frame {f:>4}  内点={row['sift_inliers']:<5} "
              f"中位={row['resid_median_px']:>6.2f} px  <2px {row['frac_within_2px']*100:>3.0f}%  "
              + "  ".join(f"{k}={v['median_px']}(n={v['n']})" for k, v in bands.items()), flush=True)

        if a.overlay:
            vis = frame.copy()
            draw(vis, grid_sift(Hs, W, H), (255, 255, 0), 1)   # 青：SIFT 独立
            draw(vis, grid_pred(Hp, W, H), (255, 0, 255), 1)   # 品红：解算预测
            for p in pred[::max(1, len(pred) // 400)]:
                cv2.circle(vis, (int(p[0]), int(p[1])), 3, (0, 0, 255), -1, cv2.LINE_AA)
            imwrite_unicode(os.path.join(a.outdir, f"xchk_{f:04d}.jpg"), vis)

    out = os.path.join(a.outdir, "crosscheck_report.json")
    json.dump({"export": a.export, "video": a.video,
               "method_note": "独立估计器 + 独立对应关系的几何一致性校验；不是留出观测验证",
               "bands_from_frame1_height": cut, "frames": rows},
              open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"[XCHK] report -> {out}", flush=True)
    print("[XCHK] 读法：主体所在带的残差小 ⇒ 解算在'有点的地方'被独立支持；"
          "没有轨迹的带残差大 ⇒ 那是外推，不能当可信区。", flush=True)


main()
