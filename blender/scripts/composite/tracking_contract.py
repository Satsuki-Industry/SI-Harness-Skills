"""Attempt validity and source-frame accounting; independent of bpy/OpenCV.

This is a tool report contract, not a production-project state schema.
"""
import hashlib
import json
import math
from pathlib import Path

SCHEMA = "tracking-attempt-v1"
RANK = {"PASS": 3, "REVIEW": 2, "FAIL": 1, None: 0}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def heldout_feature(name):
    """Stable image-diagnostic test partition; never assigned after model fitting."""
    return hashlib.sha256(str(name).encode("utf-8")).digest()[0] % 4 == 0


def write_json(path, data):
    """No half-written reports after an interrupted attempt."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def fresh_solve(ops, tracking_object):
    """Called inside CLIP_EDITOR context. Never return a previous solution."""
    result = ops.clear_solution()
    if "FINISHED" not in result or len(tracking_object.reconstruction.cameras):
        raise RuntimeError("clear_solution failed or left reconstructed cameras")
    result = ops.solve_camera()
    if "FINISHED" not in result:
        raise RuntimeError("solve_camera cancelled: %s" % result)
    recon = tracking_object.reconstruction
    if not recon.is_valid or not len(recon.cameras):
        raise RuntimeError("solve_camera produced no valid new reconstruction")
    if not math.isfinite(float(recon.average_error)):
        raise RuntimeError("solve_camera produced non-finite error")
    return recon


def frame_gate(per_frame, start, end, valid=True):
    """Frame IDs must be unique, in-range and finite; missing errors are never 0."""
    frames = [int(f) for f, _ in per_frame]
    errors = [float(e) for _, e in per_frame]
    expected = set(range(start, end + 1))
    sane = (valid and bool(frames) and len(set(frames)) == len(frames)
            and set(frames) <= expected
            and all(math.isfinite(e) and e >= 0 for e in errors))
    coverage = 100 * len(set(frames) & expected) / max(1, len(expected))
    vals = sorted(errors) if sane else []
    med = vals[len(vals) // 2] if vals else None
    mx = vals[-1] if vals else None
    verdict = "FAIL"
    if sane and coverage >= 95:
        if med <= 1 and mx <= 2:
            verdict = "PASS"
        elif med <= 2 and mx <= 10:
            verdict = "REVIEW"
    return {"verdict": verdict, "per_frame_median_px": med, "per_frame_max_px": mx,
            "coverage_pct": round(coverage, 4), "n_cameras": len(frames),
            "frame_span": len(expected), "missing_frames": sorted(expected - set(frames)),
            "frame_ids_valid": bool(sane)}


def assess_report(report_path, *, returncode, run_id, input_sha256,
                  source_offset, requested_range):
    """Only accept this successful invocation's report and real blend artifact."""
    failure = {"verdict": "FAIL", "valid_attempt": False, "scope": "invalid"}
    if returncode != 0:
        # Failure reports may explain the error but can never supply an accepted gate.
        kind, detail = "process_failure", None
        try:
            d = json.loads(Path(report_path).read_text(encoding="utf-8"))
            if (isinstance(d, dict) and d.get("run_id") == run_id
                    and d.get("input_sha256") == input_sha256 and not d.get("ok")):
                kind = d.get("failure_kind", kind)
                detail = d.get("error")
        except (OSError, ValueError, TypeError):
            pass
        return dict(failure, error="process_exit_%s" % returncode, failure_kind=kind, detail=detail)
    try:
        d = json.loads(Path(report_path).read_text(encoding="utf-8"))
        if not isinstance(d, dict) or not isinstance(d.get("gate"), dict):
            raise ValueError("malformed_report")
        if (d.get("schema") != SCHEMA or d.get("run_id") != run_id
                or d.get("input_sha256") != input_sha256 or not d.get("ok")):
            raise ValueError("report_identity_or_status_mismatch")
        blend = Path(d["blend"])
        if not blend.is_file() or blend.stat().st_size == 0:
            raise ValueError("missing_blend")
        if blend.resolve().parent != Path(report_path).resolve().parent:
            raise ValueError("blend_outside_attempt_directory")
        start, end = d["frame_range"]
        gate = frame_gate([(r["frame"], r["error_px"]) for r in d["per_frame"]], start, end,
                          d["solve"]["is_valid"])
        source_frames = {r["frame"] - start + 1 + source_offset for r in d["per_frame"]}
        req_start, req_end = requested_range
        required = set(range(req_start, req_end + 1))
        missing = sorted(required - source_frames)
        request_errors = [(r["frame"] - start + 1 + source_offset, r["error_px"])
                          for r in d["per_frame"]
                          if req_start <= r["frame"] - start + 1 + source_offset <= req_end]
        required_gate = frame_gate(request_errors, req_start, req_end, d["solve"]["is_valid"])
        covers_window = 1 + source_offset <= req_start and end - start + 1 + source_offset >= req_end
        scope = "full" if covers_window else "partial"
        # For full-window candidates, judge the requested interval, not unrequested frames.
        selected_gate = required_gate if covers_window else gate
        return {"verdict": selected_gate["verdict"], "valid_attempt": gate["frame_ids_valid"],
                "scope": scope, "median_px": selected_gate["per_frame_median_px"],
                "max_px": selected_gate["per_frame_max_px"], "coverage_pct": gate["coverage_pct"],
                "required_coverage_pct": required_gate["coverage_pct"],
                "required_missing_frames": missing, "n_cameras": gate["n_cameras"],
                "n_tracks": d["gate"].get("n_tracks"), "blend": str(blend),
                "source_range": [1 + source_offset, end - start + 1 + source_offset]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return dict(failure, error=str(exc))


def candidate_rank(rec):
    g = rec.get("gate") or {}
    usable = g.get("valid_attempt") and RANK.get(g.get("verdict"), 0) >= 2
    tier = 3 if usable and g.get("scope") == "full" else 2 if usable else 0
    med = g.get("median_px")
    return (tier, RANK.get(g.get("verdict"), 0),
            g.get("required_coverage_pct") or 0,
            -med if isinstance(med, (int, float)) and math.isfinite(med) else -math.inf)


def target_reached(rec, target, allow_partial=False):
    g = rec.get("gate") or {}
    return bool(g.get("valid_attempt") and RANK.get(g.get("verdict"), 0) >= RANK[target]
                and (g.get("scope") == "full" or allow_partial))
