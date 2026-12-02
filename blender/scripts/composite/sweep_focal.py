# -*- coding: utf-8 -*-
"""★ 焦距阶梯（**先扫焦距，再做别的调参**）。

为什么需要它
------------
实测（2026-10-08，一条小角度环绕素材，1920×1080/24fps/121 帧）：

| 焦距 | 门判定 | 逐帧中位 | 备注 |
|---|---|---|---|
| **24mm（脚本默认）** | **FAIL** | **141.98 px** | 覆盖 100%、76 条轨迹全在 ⇒ **完全是假崩** |
| 28mm | FAIL | 7.64 px | |
| 32mm | REVIEW | 0.73 px | |
| **35mm** | PASS | 0.64 px | |
| **40mm** | **PASS** | **0.5917 px** | 最优 |
| 45mm | PASS | 0.64 px | |
| 50mm | PASS | 0.755 px | |
| `--focal-mode refine` | REVIEW | 0.86 px | 解出 **42.18mm**，落在正确区间 |

**诊断签名**：`覆盖率高、轨迹数正常、但逐帧误差几十~几百 px` ⇒ 十有八九是**焦距假设错**，
不是跟踪失败。反求世界的相机模型如果解释不了（本来正确的）轨迹，就会整体崩。
⚠️ 另一条实测：`--auto-distortion` 会把焦距**跑到 419mm** 这种荒谬值（退化）—— 别一上来就开它。

用法（**用普通 Python 跑，不是 blender**）：
  python sweep_focal.py --video <clip.mp4> --outdir <目录> [--tag U1] \
      [--focals 24,28,32,35,40,45,50,60] [--blender <blender.exe>] [--keep-best]
判定与 `track_camera2.py` 的门一致（逐帧中位 ≤1px 且 max ≤2px 且覆盖 ≥95% ⇒ PASS）。
`--keep-best` 会把最优焦距的 `*_tracked.blend` 复制到 `<outdir>/<tag>_best_tracked.blend`。
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys

try:
    from blender_path import find_blender
except Exception:  # noqa: BLE001
    def find_blender(explicit=None):        # 退化：必须显式指定
        return explicit


DEFAULT_BLENDER = find_blender()            # 环境变量 BLENDER / PATH / 常见安装目录
SKILL_SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def run_track(blender, video, outdir, tag, focal=None, refine=False, extra=None):
    cmd = [blender, "--background", "--python",
           os.path.join(SKILL_SCRIPTS, "track_camera2.py"), "--",
           "--video", video, "--outdir", outdir, "--tag", tag]
    if refine:
        cmd += ["--focal-mode", "refine"]
    elif focal:
        cmd += ["--focal-mm", str(focal)]
    if extra:
        cmd += extra
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    rep = os.path.join(outdir, f"{tag}_report.json")
    if not os.path.exists(rep):
        return {"focal": focal, "refine": refine, "error": "no report",
                "tail": (p.stdout or "")[-200:]}
    d = json.load(io.open(rep, encoding="utf-8"))
    g = d.get("gate") or {}
    return {"focal": d.get("solve", {}).get("focal_length_mm") if refine else focal,
            "refine": refine, "verdict": g.get("verdict"),
            "median_px": g.get("per_frame_median_px"), "max_px": g.get("per_frame_max_px"),
            "coverage_pct": g.get("coverage_pct"), "n_tracks": g.get("n_tracks"),
            "solved_focal_mm": d.get("solve", {}).get("focal_length_mm"),
            "error": d.get("error"), "blend": d.get("blend"),
            "outdir": outdir, "tag": f"{tag}_f{focal}" if focal else f"{tag}_refine"}


def rank(r):
    if r.get("verdict") == "PASS":
        return (0, r.get("median_px") or 9e9)
    if r.get("verdict") == "REVIEW":
        return (1, r.get("median_px") or 9e9)
    if r.get("verdict") == "FAIL":
        return (2, r.get("median_px") or 9e9)
    return (3, 9e9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--focals", default="24,28,32,35,40,45,50,60")
    ap.add_argument("--blender", default=DEFAULT_BLENDER)
    ap.add_argument("--refine-first", action="store_true")
    ap.add_argument("--keep-best", action="store_true")
    # 附加参数直传 track_camera2.py（如 --detect-threshold 0.05 --detect-min-distance 12）
    # 实测：AI 生成素材画面平滑，默认 0.3 只检出 4-5 个特征 ⇒ 必须与焦距一起调。
    ap.add_argument("--extra", default=None)
    a = ap.parse_args()
    tag = a.tag or os.path.splitext(os.path.basename(a.video))[0]
    EXTRA = a.extra.split() if a.extra else None
    rows = []
    if a.refine_first:
        od = os.path.join(a.outdir, f"{tag}_refine")
        os.makedirs(od, exist_ok=True)
        r = run_track(a.blender, a.video, od, tag, refine=True, extra=EXTRA)
        rows.append(r)
        print(f"[sweep] refine -> {r.get('verdict')} 中位={r.get('median_px')} "
              f"解出焦距={r.get('solved_focal_mm')}mm", flush=True)
    for f in [float(x) for x in a.focals.split(",") if x.strip()]:
        od = os.path.join(a.outdir, f"{tag}_f{f:g}")
        os.makedirs(od, exist_ok=True)
        r = run_track(a.blender, a.video, od, tag, focal=f, extra=EXTRA)
        rows.append(r)
        print(f"[sweep] focal={f:g}mm -> {r.get('verdict')} 中位={r.get('median_px')} "
              f"max={r.get('max_px')} 覆盖={r.get('coverage_pct')}%", flush=True)
    ok = [r for r in rows if r.get("verdict")]
    ok.sort(key=rank)
    summary = {"video": a.video, "tag": tag, "runs": rows,
               "best": (ok[0] if ok else None)}
    with io.open(os.path.join(a.outdir, f"{tag}_focal_sweep.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    if ok:
        b = ok[0]
        print(f"\n[sweep] 最优: focal={b.get('focal')}mm verdict={b.get('verdict')} "
              f"中位={b.get('median_px')}px max={b.get('max_px')}px")
        if b.get("blend") and os.path.exists(b["blend"]):
            if a.keep_best:
                dst = os.path.join(a.outdir, f"{tag}_best_tracked.blend")
                shutil.copy2(b["blend"], dst)
                print("[sweep] 最优解算已复制 -> " + dst)
            else:
                print("[sweep] 最优解算: " + b["blend"])
    else:
        print("\n[sweep] 所有焦距都没过门 —— 说明问题不在焦距（去看 "
              "lk_trackability.py 的探针结论与 per_frame_error 分布）")
        sys.exit(1)


if __name__ == "__main__":
    main()
