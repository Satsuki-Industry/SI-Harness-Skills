# -*- coding: utf-8 -*-
"""可跟踪性诊断：特征、短程 FB、环路、单应内点与长程曲线。

所有阈值只提示风险，不判定素材不可解，也不跳过解算。早期 12 条上的
“7/7”来自中间轮次标签，部分素材后来被新配方或截短救回，尚未按最终标签重标定。
低单应内点率也可能来自真实三维视差；高 FB 误差可能来自 LK 大位移失效。

用法：python lk_trackability.py <clip.mp4> [more.mp4 ...] [--out report.json]
"""
import argparse
import io
import json
import os

import cv2
import numpy as np


def _read_gray(path):
    cap = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
    cap.release()
    return frames


def _fb(fa, fb_img, pts, lk):
    """a→b 再 b→a：返回 (前向点, 成功掩码, FB 误差, 位移)。"""
    p1, st1, _ = cv2.calcOpticalFlowPyrLK(fa, fb_img, pts.reshape(-1, 1, 2), None, **lk)
    p0b, st0, _ = cv2.calcOpticalFlowPyrLK(fb_img, fa, p1, None, **lk)
    fbe = np.linalg.norm((p0b - pts.reshape(-1, 1, 2)).reshape(-1, 2), axis=1)
    disp = np.linalg.norm((p1 - pts.reshape(-1, 1, 2)).reshape(-1, 2), axis=1)
    ok = (st1.reshape(-1) == 1) & (st0.reshape(-1) == 1)
    return p1.reshape(-1, 2), ok, fbe, disp


def probe(path, max_corners=400, quality=0.01, min_dist=8, block=7, fb_tol=3.0,
          gaps=(1, 5, 10, 20, 40)):
    frames = _read_gray(path)
    if len(frames) < 5:
        return {"clip": path, "error": "too few frames"}
    n = len(frames)
    p0 = cv2.goodFeaturesToTrack(frames[0], maxCorners=max_corners,
                                 qualityLevel=quality, minDistance=min_dist,
                                 blockSize=block)
    if p0 is None:
        return {"clip": path, "n_frames": n, "n_seed": 0,
                "error": "no corners at frame 0 —— 首帧就没有可跟特征"}
    pts = p0.reshape(-1, 2)
    pts0 = p0.reshape(-1, 2)

    # ---------- ① 短程：逐帧 ----------
    alive = np.ones(len(pts), bool)
    fb = []
    lk = dict(winSize=(21, 21), maxLevel=3,
              criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    prev = frames[0]
    for i in range(1, n):
        cur = frames[i]
        p1, ok, fbe, _ = _fb(prev, cur, pts, lk)
        good = ok & (fbe < fb_tol)
        if ok.any():
            fb.append(float(np.median(fbe[ok])))
        alive &= good
        pts = np.where(good[:, None], p1, pts)
        prev = cur
    med = float(np.median(fb)) if fb else None

    # 大位移用的宽松搜索（长程与筛查指标共用）
    lk_lr = dict(winSize=(31, 31), maxLevel=5,
                 criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 0.01))

    # ---------- ③ 长程曲线（**只作诊断**）----------
    lr = {}
    for k in gaps:
        if k >= n:
            continue
        _, ok, fbe, disp = _fb(frames[0], frames[k], pts0, lk_lr)
        if ok.sum() < 8:
            lr[str(k)] = {"n_ok": int(ok.sum()), "note": "位移过大，LK 跟不到"}
            continue
        f_m = float(np.median(fbe[ok])); d_m = float(np.median(disp[ok]))
        lr[str(k)] = {"n_ok": int(ok.sum()), "fb_med_px": round(f_m, 4),
                      "disp_med_px": round(d_m, 2),
                      "fb_ratio": round(f_m / max(d_m, 1e-6), 5)}
    ratio_key = None
    for k in sorted((int(x) for x in lr if "fb_ratio" in lr[x]), reverse=True):
        if k >= 10:
            ratio_key = k
            break
    lr_ratio = lr[str(ratio_key)]["fb_ratio"] if ratio_key else None

    # ---------- ② 风险指标：仅诊断，不能据此判废 ----------
    loop_err = None
    h_ie_10 = None
    try:
        k1, k2 = 2, 10
        if k2 < n:
            pa, oa, _, _ = _fb(frames[0], frames[k1], pts0, lk_lr)
            pb, ob, _, _ = _fb(frames[k1], frames[k2], pa, lk_lr)
            pc, oc, _, _ = _fb(frames[0], frames[k2], pts0, lk_lr)
            m = oa & ob & oc
            if m.sum() >= 20:
                loop_err = round(float(np.median(np.linalg.norm(pb[m] - pc[m], axis=1))), 4)
        src = pts0.astype(np.float32)
        dst_, okh, _, _ = _fb(frames[0], frames[10], pts0, lk_lr)
        if okh.sum() >= 20:
            H, mask = cv2.findHomography(src[okh], dst_[okh].astype(np.float32), cv2.RANSAC,
                                         3.0, maxIters=2000, confidence=0.995)
            if mask is not None:
                h_ie_10 = round(float(mask.mean()), 4)
    except Exception:  # noqa: BLE001
        pass
    flags = []
    if isinstance(loop_err, (int, float)) and loop_err > 0.3:
        flags.append("环路误差%.3f>0.3" % loop_err)
    if isinstance(h_ie_10, (int, float)) and h_ie_10 < 0.6:
        flags.append("10帧单应内点%.3f<0.6" % h_ie_10)
    screen = ("；".join(flags) + " ⇒ 风险提示，仍需解算") if flags else "未触发经验阈值（不保证可解）"

    short_ok = len(p0) >= 30 and (med is None or med <= 0.5)
    if len(p0) < 30:
        verdict = "特征太少"
    elif not short_ok:
        verdict = "帧间形变/闪烁（短程不稳）"
    elif flags:
        verdict = "环路或单应指标异常（原因待解算验证）"
    elif alive.mean() < 0.05:
        verdict = "可跟特征少（结合运镜类型判读）"
    else:
        verdict = "素材可跟（短程稳定）"

    return {"clip": path, "n_frames": n, "n_seed": int(len(p0)),
            "n_alive_full": int(alive.sum()),
            "alive_frac_of_seed": round(float(alive.mean()), 4),
            "median_fb_err_px": (round(med, 4) if med is not None else None),
            "loop_err_px": loop_err, "h_ie_10": h_ie_10, "screen": screen,
            "advisory_only": True, "risk_flags": flags,
            "long_range": lr, "long_range_ratio": lr_ratio,
            "long_range_verdict": ("仅诊断：跨%d帧 FB/位移=%.4f（**不要据此判废**）"
                                   % (ratio_key, lr_ratio)) if ratio_key else None,
            "verdict": verdict}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--out", default=None)
    ap.add_argument("--gaps", default="1,5,10,20,40")
    a = ap.parse_args()
    gaps = tuple(int(x) for x in a.gaps.split(",") if x.strip())
    out = [probe(p, gaps=gaps) for p in a.clips]
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.out:
        with io.open(a.out, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
        print("-> " + os.path.abspath(a.out))


if __name__ == "__main__":
    main()
