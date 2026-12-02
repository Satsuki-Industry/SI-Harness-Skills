# -*- coding: utf-8 -*-
"""Search tracking candidates with isolated attempts and original-frame provenance.

Use: python track_autopilot.py --video clip.mp4 --blender <executable>
     [--required-start 1 --required-end N] [--target REVIEW|PASS]
     [--allow-partial] [--timeout 180] [--max-runs 40]

Probe thresholds are advisory. Full-request and local-window candidates are reported
separately; by default only a full-request candidate may stop the search early.
Methods and limits: ../../references/composite/tracking.md.
"""
import argparse
import io
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from datetime import datetime, timezone
from tracking_contract import (SCHEMA, RANK, sha256, write_json, assess_report,
                               candidate_rank, target_reached)

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import lk_trackability as LKP
except Exception:  # noqa: BLE001
    LKP = None
try:
    from blender_path import find_blender
except Exception:  # noqa: BLE001
    def find_blender(explicit=None):        # 退化：必须显式指定
        return explicit


DEFAULT_BLENDER = None
DEFAULT_TRACKER = os.path.join(HERE, "track_camera2.py")


def last_refine_attempt():
    """Opt-in historical recipe, explicit 24mm initialization, full image only.

    This is a new controlled attempt, not a replay of an old solve. The old
    report left focal initialization unset; defaults and solvers can differ.
    """
    args = ["--seed-mode", "single", "--seed-at", "last", "--seed-direction", "backward",
            "--max-tracks", "400", "--detect-threshold", "0.25", "--detect-min-distance", "20",
            "--detect-margin", "8", "--min-coverage", "0.98", "--err-threshold", "1",
            "--err-mult", "2", "--err-ceiling", "30", "--keep-ratio", "0",
            "--focal-mode", "refine", "--pattern-size", "21", "--search-size", "71",
            "--corr-min", "0.75", "--motion-model", "LocRotScale", "--pattern-match", "KEYFRAME"]
    return ("H_last_refine", ("original", 0), args, 24.0)


def profile_ladder(profile, default_ladder):
    if profile == 'last-refine':return [last_refine_attempt()]
    if profile == 'default-refine':return [default_ladder[0],last_refine_attempt()]
    if profile == 'default':return default_ladder
    raise ValueError('unknown search profile')


# ---------------------------------------------------------------- 工具

def video_info(video):
    cap = cv2.VideoCapture(str(video))
    try:
        if not cap.isOpened():
            raise ValueError("cannot open video: %s" % video)
        result = {"n_frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                  "fps": float(cap.get(cv2.CAP_PROP_FPS)),
                  "size": [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))]}
        if result["n_frames"] < 8 or result["fps"] <= 0:
            raise ValueError("video needs >=8 frames and a positive frame rate")
        return result
    finally:
        cap.release()


def texture_region(video, keep_ratio=0.62, min_h=160):
    """按行纹理能量自动给出 `--detect-region`（排除天空/死黑背景）。"""
    cap = cv2.VideoCapture(video)
    frames = []
    for _ in range(9):
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
    cap.release()
    if not frames:
        return None
    h, w = frames[0].shape
    rows = np.zeros(h, np.float64)
    for f in frames:
        rows += cv2.Laplacian(f, cv2.CV_64F).var(axis=1)
    rows /= len(frames)
    total = rows.sum()
    if total <= 0:
        return None
    acc, y0 = 0.0, h
    for y in range(h - 1, -1, -1):
        acc += rows[y]
        y0 = y
        if acc >= total * keep_ratio:
            break
    y0 = max(0, min(int(y0 // 20 * 20), h - min_h))
    return (0, y0, w, h)


def preprocess(src, dst, mode):
    """mode: clahe | gamma | sharpen。已存在则直接复用。"""
    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    vw = cv2.VideoWriter(dst, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    lut = np.array([((i / 255.0) ** 0.75) * 255 for i in range(256)], np.uint8)
    n = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if mode == "clahe":
            lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            f = cv2.cvtColor(cv2.merge([clahe.apply(l), a, b]), cv2.COLOR_LAB2BGR)
            f = cv2.addWeighted(f, 1.35, cv2.GaussianBlur(f, (0, 0), 2.0), -0.35, 0)
        elif mode == "gamma":
            f = cv2.LUT(f, lut)
        elif mode == "sharpen":
            f = cv2.addWeighted(f, 1.6, cv2.GaussianBlur(f, (0, 0), 1.2), -0.6, 0)
        vw.write(f); n += 1
    cap.release(); vw.release()
    return dst if n >= 8 and video_info(dst)["n_frames"] == n else None


def trim(src, dst, start, nframes=48):
    """截取从第 start 帧起的 nframes 帧（**纯 OpenCV**，不依赖 ffmpeg）。"""
    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    vw = cv2.VideoWriter(dst, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    n = 0
    while n < nframes:
        ok, f = cap.read()
        if not ok:
            break
        vw.write(f); n += 1
    cap.release(); vw.release()
    return dst if n >= 8 and video_info(dst)["n_frames"] == n else None


# ---------------------------------------------------------------- 主流程

def main():
    ap = argparse.ArgumentParser(description="Search candidates; full and partial source intervals stay separate.")
    ap.add_argument("--video", required=True)
    ap.add_argument("--profile", choices=["default", "last-refine", "default-refine"], default="default",
                    help="last-refine: one full-image last-frame backward solve, explicit 24mm initial focal refined by solver")
    ap.add_argument("--outdir")
    ap.add_argument("--focals", default="40,35,50")
    ap.add_argument("--target", default="REVIEW", choices=["PASS", "REVIEW"])
    ap.add_argument("--trims", help="zero-based source starts; default 0,1s,2s")
    ap.add_argument("--trim-seconds", type=float, default=2.0)
    ap.add_argument("--required-start", type=int, default=1)
    ap.add_argument("--required-end", type=int)
    ap.add_argument("--allow-partial", action="store_true", help="allow a local window to stop the search")
    ap.add_argument("--anchors", type=int, default=12)
    ap.add_argument("--no-clahe", action="store_true")
    ap.add_argument("--no-preprocess", action="store_true")
    ap.add_argument("--max-runs", type=int, default=40)
    ap.add_argument("--exhaust-budget", action="store_true", help="collect remaining configured candidates even after the temporal target is reached")
    ap.add_argument("--timeout", type=float, default=180, help="seconds per independent Blender process")
    ap.add_argument("--blender", default=DEFAULT_BLENDER)
    ap.add_argument("--tracker", default=DEFAULT_TRACKER)
    a = ap.parse_args()
    a.blender = find_blender(a.blender)
    if not a.blender or not os.path.isfile(a.blender):
        ap.error("provide --blender <executable> or BLENDER environment variable")
    focals = [float(x) for x in a.focals.split(",") if x.strip()]
    if not focals or any(not np.isfinite(f) or f <= 0 for f in focals):
        ap.error("focals must be positive finite numbers")
    if a.max_runs < 1 or a.timeout <= 0 or a.trim_seconds <= 0 or a.anchors < 1:
        ap.error("run count, timeout, trim duration and anchors must be positive")
    vid = os.path.abspath(a.video)
    info = video_info(vid)
    required = [a.required_start, info["n_frames"] if a.required_end is None else a.required_end]
    if not 1 <= required[0] <= required[1] <= info["n_frames"]:
        ap.error("required interval is outside source video")
    stem = Path(vid).stem
    out = Path(a.outdir or str(Path(vid).with_name(stem + "_autopilot"))).resolve()
    session_id = uuid.uuid4().hex
    session = out / "sessions" / session_id
    tmp = session / "variants"
    tmp.mkdir(parents=True)
    started = time.monotonic()
    rep = {"schema": SCHEMA, "run_id": session_id,
           "started_at": datetime.now(timezone.utc).isoformat(),
           "video": vid, "input_sha256": sha256(vid), "source": info,
           "requested_range": required, "outdir": str(out), "target": a.target,
           "config": vars(a), "runs": [], "probe": None, "best": None,
           "best_full": None, "best_partial": None, "status": "running",
           "script_sha256": {p.name: sha256(p) for p in Path(HERE).glob("*.py")}}
    try:
        v = subprocess.run([a.blender, "--version"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
        if v.returncode:
            raise RuntimeError("Blender version check failed: %s" % v.returncode)
        rep["blender_version"] = v.stdout.splitlines()[0]
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        rep.update(status="error", error=str(exc))
        write_json(out / "autopilot.json", rep)
        return 2

    def save():
        rep["elapsed_s"] = round(time.monotonic() - started, 3)
        rep["best"] = max(rep["runs"], key=candidate_rank) if rep["runs"] else None
        for scope in ("full", "partial"):
            candidates = [r for r in rep["runs"] if r["gate"].get("scope") == scope
                          and r["gate"].get("valid_attempt")]
            rep["best_" + scope] = max(candidates, key=candidate_rank) if candidates else None
        write_json(session / "autopilot.json", rep)
        write_json(out / "autopilot.json", rep)

    save()
    if LKP is not None:
        try:
            rep["probe"] = LKP.probe(vid)
            print("[AUTO] diagnostic probe: %s" % rep["probe"].get("screen"), flush=True)
        except Exception as exc:
            rep["probe"] = {"error": str(exc)}
    # Probe flags are advisory; no threshold-based early rejection.
    reg = texture_region(vid)
    rep["auto_region"] = list(reg) if reg else None
    reg_arg = ["--detect-region", "%d,%d,%d,%d" % reg] if reg else []
    base = ["--detect-threshold", "0.05", "--detect-min-distance", "12",
            "--max-tracks", "300", "--min-coverage", "0.6",
            "--seed-mode", "multi", "--anchors", str(a.anchors),
            "--seed-at", "auto", "--seed-direction", "both"] + reg_arg

    def with_(lst, pairs):
        result = lst[:]
        for k, v in pairs:
            result[result.index(k) + 1] = v
        return result

    cov03 = with_(base, [("--min-coverage", "0.3"), ("--max-tracks", "500"),
                         ("--detect-min-distance", "6")])
    dense = with_(cov03, [("--max-tracks", "1000"), ("--detect-min-distance", "4")])
    # A variant is (kind, original source offset). Every generated variant has provenance.
    ladder = [("A_base", ("original", 0), base, focals[0]),
              ("A6_base", ("original", 0), with_(base, [("--anchors", "6")]), focals[0]),
              ("A4_base", ("original", 0), with_(base, [("--anchors", "4")]), focals[0])]
    ladder += [("B_base", ("original", 0), base, f) for f in focals[1:]]
    ladder += [("C_cov03", ("original", 0), cov03, f) for f in focals[:2]]
    starts = ([int(x) for x in a.trims.split(",") if x.strip()] if a.trims else
              [0, round(info["fps"]), round(2 * info["fps"])])
    trim_count = max(8, round(a.trim_seconds * info["fps"]))
    for start in dict.fromkeys(starts):
        if 0 <= start <= info["n_frames"] - 8:
            ladder.append(("C2_trim%d" % start, ("trim", start), cov03, focals[0]))
    ladder.append(("D2_dense", ("original", 0), dense, focals[0]))
    if not a.no_preprocess:
        if not a.no_clahe:
            ladder.append(("D_clahe", ("clahe", 0), cov03, focals[0]))
        ladder.append(("D3_sharpen", ("sharpen", 0), cov03, focals[0]))
    ladder.append(("F_dist", ("original", 0), with_(cov03, [("--anchors", "4")])
                   + ["--auto-distortion"], focals[0]))
    if reg:
        wide = (0, max(0, reg[1] - 100), reg[2], reg[3])
        ladder.append(("G_regionwide", ("original", 0),
                       [x if x != "%d,%d,%d,%d" % reg else "%d,%d,%d,%d" % wide for x in cov03], focals[0]))

    if a.profile == "last-refine":
        ladder = [last_refine_attempt()]
        rep["auto_region_applied"] = False
        rep["profile_limits"] = "Conditional last-frame texture recipe; temporal grade does not validate a surface or physical height."
    else:
        rep["auto_region_applied"] = bool(reg)
    ladder = profile_ladder(a.profile, ladder)
    if a.profile == 'default-refine':
        rep['profile_limits'] = 'Default first attempt then last-refine; temporal stopping is unchanged unless exhaust-budget is set.'

    variants = {}
    for index, (label, variant, extra, focal) in enumerate(ladder):
        if len(rep["runs"]) >= a.max_runs:
            rep["stop_reason"] = "max_runs"
            break
        name = "%02d_%s_f%g" % (index, label, focal)
        attempt_id = uuid.uuid4().hex
        od = session / name
        od.mkdir()
        t0 = time.monotonic()
        rec = {"name": name, "run_id": attempt_id, "focal": focal, "args": extra,
               "variant": variant[0], "source_offset": variant[1], "gate": None}
        try:
            if variant not in variants:
                kind, offset = variant
                dest = str(tmp / (kind + "_%d.mp4" % offset))
                if kind == "original":
                    video = vid
                elif kind == "trim":
                    video = trim(vid, dest, offset, nframes=trim_count)
                else:
                    video = preprocess(vid, dest, kind)
                if not video:
                    raise ValueError("variant generation failed")
                variant_info = video_info(video)
                expected_count = min(trim_count, info["n_frames"] - offset) if kind == "trim" else info["n_frames"]
                if (variant_info["n_frames"] != expected_count or variant_info["size"] != info["size"]
                        or abs(variant_info["fps"] - info["fps"]) > 0.01):
                    raise ValueError("variant timing or dimensions changed unexpectedly")
                variants[variant] = (video, sha256(video), variant_info)
            video, digest, variant_info = variants[variant]
            rec.update(video=video, input_sha256=digest, source_sha256=rep["input_sha256"],
                       source_range=[variant[1] + 1, variant[1] + variant_info["n_frames"]])
            cmd = [a.blender, "--background", "--python-exit-code", "1", "--python", a.tracker, "--",
                   "--video", video, "--outdir", str(od), "--tag", name, "--run-id", attempt_id,
                   "--focal-mm", str(focal)] + extra
            rec["command"] = cmd
            write_json(od / "invocation.json", rec)
            with (od / "process.log").open("w", encoding="utf-8") as log:
                result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT,
                                        timeout=a.timeout, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            rec["returncode"] = result.returncode
            rec["gate"] = assess_report(od / (name + "_report.json"), returncode=result.returncode,
                                         run_id=attempt_id, input_sha256=digest,
                                         source_offset=variant[1], requested_range=required)
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            rec["gate"] = {"verdict": "FAIL", "valid_attempt": False, "scope": "invalid", "error": str(exc)}
        rec["elapsed_s"] = round(time.monotonic() - t0, 3)
        rep["runs"].append(rec)
        save()
        g = rec["gate"]
        print("[AUTO] %s -> %s %s median=%s required_coverage=%s error=%s" % (
            name, g.get("scope"), g.get("verdict"), g.get("median_px"),
            g.get("required_coverage_pct"), g.get("error")), flush=True)
        if target_reached(rec, a.target, a.allow_partial) and not a.exhaust_budget:
            rep["stop_reason"] = "target_full" if g["scope"] == "full" else "target_partial"
            break
    else:
        rep["stop_reason"] = "ladder_exhausted"
    rep["status"] = "complete"
    save()
    lines = ["# Tracking candidate search", "", "- Request (source frames): %s" % required,
             "- Source SHA256: %s" % rep["input_sha256"],
             "- Stop: %s; candidate grades are not delivery acceptance." % rep["stop_reason"], "",
             "| Config | Scope | Grade | Median px | Required coverage | Source range |",
             "|---|---|---|---|---|---|"]
    for r in rep["runs"]:
        g = r["gate"]
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            r["name"], g.get("scope"), g.get("verdict"), g.get("median_px"),
            g.get("required_coverage_pct"), r.get("source_range")))
    for scope in ("full", "partial"):
        b = rep["best_" + scope]
        lines += ["", "Best %s: %s" % (scope, b["gate"] if b else "none")]
    (out / "autopilot.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("[AUTO] report: %s" % (out / "autopilot.json"), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
