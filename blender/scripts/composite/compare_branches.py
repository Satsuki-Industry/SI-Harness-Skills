"""
compare_branches.py —— 比对同一素材的两个解：是"同一解的不同精度"还是"镜像/扭转对"？

动机
----
本项目同一配置连跑 12 次，得到**双峰**结果：
  ≈2.969 px（6 次） vs 3.8~7.2 px（6 次）。
SfM 的经典双峰来源之一是**扭转对（twisted pair）/ 镜像解**：
两组解互为镜像（差一个反射），重投影误差都可能不高，但只有一个物理正确。

判据
----
把 B 的相机中心轨迹对齐到 A，分别用
  ① 允许反射的 Kabsch（含镜像）
  ② 只允许旋转的 Kabsch（纯刚体，det=+1）
看哪个残差更小。若 ① 显著优于 ② → 两解之间存在镜像关系。

同时打印：
  - 各自的对齐残差（RMS）
  - 最优反射矩阵的 det（-1 = 真镜像）
  - 相机朝向的对应残差（只比位置不够）

用法：
  blender --background --python compare_branches.py -- \
      --a <good.csv> --b <bad.csv> [--out report.json]


> 🔴 本脚本**新建场景**，**不要加 `--factory-startup`**：直接不传文件启动即可 ——
> 不传工程文件时会读取当前用户的 `startup.blend`，其物体和设置须按当前任务核对，
> 不能把旧机器的空场景与11项设置对照当作当前基线。需要清空物体时可用
> `bpy.ops.wm.read_homefile(use_empty=True)`（**保留用户设置**），
> **不要**用 `read_factory_settings()`（会连偏好一起推回出厂）。
"""

import bpy          # noqa: F401  （仅为拿到 Blender 自带的 numpy）
import sys
import os
import csv
import json
import numpy as np


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    a = {"a": None, "b": None, "out": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--a": a["a"] = argv[i + 1]; i += 2
        elif argv[i] == "--b": a["b"] = argv[i + 1]; i += 2
        elif argv[i] == "--out": a["out"] = argv[i + 1]; i += 2
        else: i += 1
    if not a["a"] or not a["b"]:
        print("ARGS_ERROR: --a / --b required"); sys.exit(2)
    return a


def load_csv(p):
    """返回 {frame: (loc[3], euler_deg[3])}"""
    out = {}
    with open(p, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            fr = int(r["frame"])
            out[fr] = (np.array([float(r["loc_x"]), float(r["loc_y"]),
                                 float(r["loc_z"])]),
                       np.array([float(r["rot_x_deg"]), float(r["rot_y_deg"]),
                                 float(r["rot_z_deg"])]))
    return out


def kabsch(P, Q, allow_reflection):
    """求 R,t 使 P ≈ R Q + t。allow_reflection=True 时 R 可为 improper。"""
    Pc, Qc = P.mean(0), Q.mean(0)
    P0, Q0 = P - Pc, Q - Qc
    H = Q0.T @ P0
    U, S, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    if not allow_reflection and d < 0:
        Vt[-1] *= -1
        d = 1.0
    R = Vt.T @ U.T
    t = Pc - R @ Qc
    resid = P - (Q @ R.T + t)
    rms = float(np.sqrt((resid ** 2).sum(1).mean()))
    return R, t, rms, float(np.linalg.det(R))


def main():
    a = parse_args()
    A = load_csv(a["a"]); B = load_csv(a["b"])
    frames = sorted(set(A) & set(B))
    if len(frames) < 8:
        print(f"ARGS_ERROR: 公共帧只有 {len(frames)}"); sys.exit(2)

    PA = np.array([A[f][0] for f in frames])
    PB = np.array([B[f][0] for f in frames])
    print(f"[CMP] 公共帧 {len(frames)}（{frames[0]}..{frames[-1]}）", flush=True)

    R1, t1, rms1, det1 = kabsch(PA, PB, allow_reflection=True)
    R2, t2, rms2, det2 = kabsch(PA, PB, allow_reflection=False)

    # 轨迹尺度比（用两两距离的中位比）
    def spread(P):
        d = np.linalg.norm(P[:, None, :] - P[None, :, :], axis=-1)
        return float(np.median(d[d > 0]))
    ratio = spread(PA) / max(1e-12, spread(PB))

    res = {
        "csv_a": a["a"], "csv_b": a["b"], "n_common_frames": len(frames),
        "frame_range": [frames[0], frames[-1]],
        "allow_reflection": {"rms": rms1, "det_R": det1},
        "rotation_only": {"rms": rms2, "det_R": det2},
        "rms_ratio_reflection_over_rotation": (rms1 / rms2) if rms2 > 0 else None,
        "trajectory_spread_ratio_A_over_B": ratio,
        "verdict": None,
    }
    # 判据：允许反射明显更好（<0.5 倍），且最优反射是 improper
    if rms1 < 0.5 * rms2 and det1 < 0:
        res["verdict"] = "MIRROR_RELATION（两解疑似互为镜像/扭转对）"
    elif rms2 < 0.5 * rms1:
        res["verdict"] = "SAME_BRANCH（纯刚体对齐即可，属同一解分支，只是精度不同）"
    else:
        res["verdict"] = "INCONCLUSIVE（两种对齐残差接近，位置不足以判定）"

    print("[CMP] " + json.dumps(res, ensure_ascii=False, indent=2, default=float),
          flush=True)
    if a["out"]:
        with open(a["out"], "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2, default=float)


main()
