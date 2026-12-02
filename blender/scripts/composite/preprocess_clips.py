# -*- coding: utf-8 -*-
"""为"难跟片段"做预处理素材 —— 研究第二轮：除了调参，能不能靠**改善输入**救回来。

三种预处理（都输出成 mp4，供 track_camera2.py 直接吃）：
  · `clahe`  —— 局部对比度增强（CLAHE on L）+ 轻度锐化。
              针对 AI 生成画面"异常平滑、局部对比低"的通病（见 pitfalls 2.63/2.64）。
  · `up2x`   —— Lanczos 2 倍放大。让细弱特征在像素上更可分。
  · `clahe_up2x` —— 两者叠加。

用法：
  python preprocess_clips.py <目录> <输出目录> [--ids probeS3,probeR3]
"""
import argparse
import io
import json
import os

import cv2
import numpy as np


def process(src, dst_dir, stem):
    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    if not frames:
        return {}
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    made = {}

    def write(name, out_frames, size):
        p = os.path.join(dst_dir, f"{stem}_{name}.mp4")
        vw = cv2.VideoWriter(p, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
        for f in out_frames:
            vw.write(f)
        vw.release()
        made[name] = p

    enh, up, both = [], [], []
    for f in frames:
        lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        l2 = clahe.apply(l)
        e = cv2.cvtColor(cv2.merge([l2, a, b]), cv2.COLOR_LAB2BGR)
        e = cv2.addWeighted(e, 1.35, cv2.GaussianBlur(e, (0, 0), 2.0), -0.35, 0)
        enh.append(e)
        big = cv2.resize(f, (w * 2, h * 2), interpolation=cv2.INTER_LANCZOS4)
        up.append(big)
        lab2 = cv2.cvtColor(big, cv2.COLOR_BGR2LAB)
        l3, a3, b3 = cv2.split(lab2)
        eb = cv2.cvtColor(cv2.merge([clahe.apply(l3), a3, b3]), cv2.COLOR_LAB2BGR)
        both.append(cv2.addWeighted(eb, 1.35, cv2.GaussianBlur(eb, (0, 0), 2.0), -0.35, 0))
    write("clahe", enh, (w, h))
    write("up2x", up, (w * 2, h * 2))
    write("clahe_up2x", both, (w * 2, h * 2))
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src_dir")
    ap.add_argument("dst_dir")
    ap.add_argument("--ids", default=None, help="逗号分隔的 id 列表（默认全部）")
    a = ap.parse_args()
    os.makedirs(a.dst_dir, exist_ok=True)
    want = set(a.ids.split(",")) if a.ids else None
    rep = {}
    for fn in sorted(os.listdir(a.src_dir)):
        if not fn.endswith(".mp4") or fn.startswith("probe") is False:
            continue
        stem = fn[:-4]
        cid = stem.replace("probe", "").split("_")[0]
        if want and cid not in want and stem not in want:
            continue
        made = process(os.path.join(a.src_dir, fn), a.dst_dir, stem)
        rep[stem] = made
        print("[PRE]", stem, "->", {k: os.path.basename(v) for k, v in made.items()}, flush=True)
    with io.open(os.path.join(a.dst_dir, "preprocess_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(rep, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
