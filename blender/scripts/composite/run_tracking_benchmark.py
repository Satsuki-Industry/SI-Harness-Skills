"""Replay a pinned local corpus without modifying its production project.

python run_tracking_benchmark.py --source-root <project> --outdir <workspace-output>
    --blender <exe> [--prepare-only] [--case P3] [--max-runs 16] [--target REVIEW]

Manifest: ../../assets/composite/tracking-benchmark.json. Outputs contain source
copies, a frozen script tree, per-case logs and full/partial candidate counts.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

from tracking_contract import sha256, write_json

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE.parents[1] / "assets/composite/tracking-benchmark.json"


def case_command(scripts, case, case_dir, config):
    command = [sys.executable, "-B", str(scripts / "track_autopilot.py"),
            "--video", case["input"], "--outdir", str(case_dir), "--blender", config.blender,
            "--profile", config.profile, "--target", config.target,
            "--max-runs", str(config.max_runs), "--timeout", str(config.timeout)]
    if getattr(config,'exhaust_budget',False):command.append('--exhaust-budget')
    return command


def classify(report):
    full = report.get("best_full")
    if full and full["gate"].get("verdict") in ("PASS", "REVIEW"):
        return "full_" + full["gate"]["verdict"].lower()
    partial = report.get("best_partial")
    if partial and partial["gate"].get("verdict") in ("PASS", "REVIEW"):
        return "partial_only"
    if report.get("runs") and any(r["gate"].get("valid_attempt") for r in report["runs"]):
        return "no_usable_candidate"
    if report.get("runs") and all(r["gate"].get("failure_kind") == "solver_failure" for r in report["runs"]):
        return "no_usable_candidate"
    return "execution_error"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--blender", required=True)
    ap.add_argument("--case", action="append", dest="cases")
    ap.add_argument("--max-runs", type=int, default=16)
    ap.add_argument("--timeout", type=float, default=180)
    ap.add_argument("--target", choices=("PASS", "REVIEW"), default="REVIEW")
    ap.add_argument("--profile", choices=("default", "last-refine", "default-refine"), default="default")
    ap.add_argument("--exhaust-budget", action="store_true")
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--startup", help="optional startup.blend baseline to hash (read only)")
    a = ap.parse_args()
    if a.max_runs < 1 or a.timeout <= 0:
        ap.error("positive max-runs and timeout required")
    source = Path(a.source_root).resolve()
    output = Path(a.outdir).resolve()
    if output == source or source in output.parents:
        ap.error("benchmark output must be outside the production source root")
    manifest = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    cases = [c for c in manifest["cases"] if not a.cases or c["id"] in a.cases]
    if not cases or (a.cases and set(a.cases) - {c["id"] for c in cases}):
        ap.error("unknown or empty case selection; supply --manifest with an approved local corpus")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_") + uuid.uuid4().hex[:8]
    run_dir = output / run_id
    scripts = run_dir / "scripts"
    scripts.mkdir(parents=True)
    for script in HERE.glob("*.py"):
        shutil.copy2(script, scripts / script.name)
    result = {"schema": "tracking-benchmark-v1", "run_id": run_id,
              "manifest_sha256": sha256(a.manifest), "config": vars(a),
              "script_sha256": {p.name: sha256(p) for p in scripts.glob("*.py")},
              "cases": [], "counts": {}, "status": "preparing", "run_dir": str(run_dir),
              "startup_sha256": sha256(a.startup) if a.startup else None}
    write_json(run_dir / "manifest.json", manifest)
    began = time.monotonic()

    def save():
        result["elapsed_s"] = round(time.monotonic() - began, 3)
        result["counts"] = dict(Counter(c["status"] for c in result["cases"]))
        write_json(run_dir / "benchmark.json", result)
        write_json(output / "latest.json", result)

    # Validate and snapshot the entire selected corpus before starting Blender.
    for case in cases:
        record = dict(case, status="prepared")
        try:
            src = (source / case["source_relative"]).resolve()
            if source not in src.parents:
                raise ValueError("source path escapes source root")
            if sha256(src) != case["sha256"]:
                raise ValueError("source hash differs from pinned corpus")
            dst = run_dir / "inputs" / (case["id"] + src.suffix)
            dst.parent.mkdir(exist_ok=True)
            shutil.copy2(src, dst)
            if sha256(dst) != case["sha256"]:
                raise ValueError("input snapshot hash mismatch")
            record["input"] = str(dst)
        except (OSError, ValueError) as exc:
            record.update(status="input_error", error=str(exc))
        result["cases"].append(record)
    save()
    if any(c["status"] == "input_error" for c in result["cases"]):
        result["status"] = "input_error"
        save()
        return 2
    if a.prepare_only:
        result["status"] = "prepared"
        save()
        print(run_dir, flush=True)
        return 0
    result["status"] = "running"
    save()
    for index, case in enumerate(result["cases"], 1):
        case_dir = run_dir / "cases" / case["id"]
        case_dir.mkdir(parents=True)
        cmd = case_command(scripts, case, case_dir, a)
        case["command"] = cmd
        t0 = time.monotonic()
        print("[BENCH] %d/%d %s started" % (index, len(cases), case["id"]), flush=True)
        try:
            with (case_dir / "runner.log").open("w", encoding="utf-8") as log:
                # Autopilot owns bounded Blender children; no outer timeout that could orphan one.
                child = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT,
                                       env=dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1"))
            case["returncode"] = child.returncode
            if child.returncode:
                raise ValueError("autopilot exited %s" % child.returncode)
            report = json.loads((case_dir / "autopilot.json").read_text(encoding="utf-8"))
            if (report["input_sha256"] != case["sha256"] or report["status"] != "complete"
                    or report.get("config", {}).get("profile") != a.profile):
                raise ValueError("incomplete or mismatched case report")
            case.update(status=classify(report), best_full=report.get("best_full"),
                        best_partial=report.get("best_partial"), probe=report.get("probe"),
                        blender_version=report.get("blender_version"), n_runs=len(report["runs"]),
                        requested_range=report["requested_range"], report=str(case_dir / "autopilot.json"))
        except (OSError, ValueError, KeyError) as exc:
            case.update(status="execution_error", error=str(exc))
        case["elapsed_s"] = round(time.monotonic() - t0, 3)
        save()
        print("[BENCH] %s %s %.1fs" % (case["id"], case["status"], case["elapsed_s"]), flush=True)
    result["status"] = "complete"
    save()
    lines = ["# Tracking regression", "", "Run: " + run_id,
             "", "Grades are candidate evidence; no surface/scale/render acceptance is implied.",
             "", "| Case | Status | Full median px | Partial source range | Attempts |",
             "|---|---|---|---|---|"]
    for c in result["cases"]:
        full = (c.get("best_full") or {}).get("gate") or {}
        partial = (c.get("best_partial") or {}).get("gate") or {}
        lines.append("| %s | %s | %s | %s | %s |" % (
            c["id"], c["status"], full.get("median_px"), partial.get("source_range"), c.get("n_runs")))
    (run_dir / "benchmark.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("[BENCH] " + json.dumps(result["counts"]), flush=True)
    return 2 if any(c["status"] == "execution_error" for c in result["cases"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
