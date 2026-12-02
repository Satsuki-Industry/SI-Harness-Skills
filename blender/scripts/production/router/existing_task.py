"""Read-only plans for existing Blender tasks; not production artifacts or an edit executor."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

KINDS = {
    "view-transform": ("modules/00-basics.md", "references/basics/color-management.md", {"view_transform"}),
    "compositing": ("modules/00-basics.md", "references/basics/scene-light-compositing.md", {"compositor"}),
    "material": ("modules/production/09-material-surfacing.md", None, {"materials"}),
    "texture-transfer": ("modules/production/09-material-surfacing.md", None, {"materials", "uv", "images"}),
    "animation": ("modules/production/05-deformation-rigging.md", None, {"animation"}),
    "text": ("modules/00-basics.md", None, {"text"}),
    "geometry": ("modules/production/03-direct-surface-modeling.md", None, {"geometry"}),
}
CATEGORIES = {"geometry", "uv", "images", "input_color_spaces", "transforms", "camera", "world",
              "materials", "compositor", "view_transform", "exposure", "film", "render_settings",
              "animation", "text", "visibility"}


def looks_like_scoped_request(request: str) -> bool:
    """Conservative write guard, not a general natural-language classifier."""
    return bool(re.search(r"(?:仅|只)(?:需要|允许)?(?:修改|改动|调整|改|切换|切|修复|诊断|检查)|只读|不要修改|read.only|only (?:change|adjust|inspect)",
                          request, re.IGNORECASE))


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def _strings(value, field, *, nonempty=True):
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise ValueError(field + " must be a list of non-empty strings")
    if nonempty and not value:
        raise ValueError(field + " must not be empty")
    if len(set(value)) != len(value):
        raise ValueError(field + " contains duplicates")
    return value


def _digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def validate_contract(contract: dict, kind: str, base: Path) -> dict:
    if not isinstance(contract, dict) or contract.get("schema_version") != "1.0":
        raise ValueError("local contract must be a schema_version 1.0 object")
    if contract.get("edit_kind") != kind:
        raise ValueError("contract edit_kind differs from the selected kind")
    baseline = contract.get("baseline")
    if not isinstance(baseline, dict):
        raise ValueError("baseline must be an object")
    raw, sha = baseline.get("path"), baseline.get("sha256")
    if not isinstance(raw, str) or not raw.strip() or not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("baseline requires a literal path and lowercase SHA-256")
    source = Path(raw).expanduser()
    source = (source if source.is_absolute() else base / source).resolve(strict=True)
    if not source.is_file() or _digest(source) != sha:
        raise ValueError("baseline file missing or changed; re-inspect this round's source")
    gui = baseline.get("gui_state")
    if gui not in ("saved", "unsaved", "unknown"):
        raise ValueError("baseline.gui_state must be saved, unsaved or unknown")
    if baseline.get("authority") != "disk":
        raise ValueError("this checker verifies only an explicitly selected disk baseline")
    if gui == "unsaved":
        raise ValueError("unsaved GUI state must be resolved before modifying the claimed current baseline")
    if contract.get("requires_rebuild") is not False:
        raise ValueError("rebuild need is unknown or true; do not silently bypass production gates")
    if type(contract.get("geometry_impact")) is not bool:
        raise ValueError("geometry_impact must explicitly be a boolean")
    if kind != "geometry" and contract["geometry_impact"]:
        raise ValueError("geometry impact exceeds this non-geometric edit; resolve scope before proceeding")
    if kind == "geometry" and not contract["geometry_impact"]:
        raise ValueError("geometry edits must acknowledge their geometry impact")
    _strings(contract.get("targets"), "targets")
    allowed = _strings(contract.get("allowed_changes"), "allowed_changes")
    if not set(allowed).issubset(KINDS[kind][2]):
        raise ValueError("allowed_changes exceed the selected edit kind")
    protected = _strings(contract.get("protected"), "protected")
    _strings(contract.get("forbidden_strategies"), "forbidden_strategies")
    if set(protected) & set(allowed):
        raise ValueError("same category cannot be both allowed and protected")
    preview = contract.get("preview")
    if not isinstance(preview, dict) or not isinstance(preview.get("method"), str) or not preview["method"].strip():
        raise ValueError("preview.method must define a visible minimal check")
    _strings(preview.get("same_conditions"), "preview.same_conditions")
    if kind == "animation":
        if preview["method"] != "single-event-clip":
            raise ValueError("animation changes require a visible single-event-clip before full work")
        motion = contract.get("motion")
        if not isinstance(motion, dict) or motion.get("preservation") not in ("exact", "statistical", "redesign"):
            raise ValueError("motion preservation must be exact, statistical or redesign")
        for name in ("moving", "fixed", "preserve"):
            _strings(motion.get(name), "motion." + name)
        _strings(motion.get("exceptions"), "motion.exceptions", nonempty=False)
        if set(motion["moving"]) & set(motion["fixed"]):
            raise ValueError("a motion subject cannot be both moving and fixed")
    acceptance = contract.get("acceptance")
    if not isinstance(acceptance, dict):
        raise ValueError("acceptance must be an object")
    _strings(acceptance.get("technical"), "acceptance.technical")
    _strings(acceptance.get("visual"), "acceptance.visual")
    if type(acceptance.get("user_confirmation_required")) is not bool:
        raise ValueError("acceptance.user_confirmation_required must be explicit")
    return {"path": str(source), "sha256": sha, "gui_state": gui, "authority": "disk"}


def compare_snapshots(before: dict, after: dict, allowed: list[str], *, required: list[str]) -> dict:
    """Compare measured categories only. The caller owns complete and truthful capture."""
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise ValueError("snapshots must be objects")
    allowed = _strings(allowed, "allowed", nonempty=False)
    required = _strings(required, "required")
    if not set(allowed).issubset(CATEGORIES) or not set(required).issubset(CATEGORIES):
        raise ValueError("unknown snapshot category")
    missing = sorted(set(required) - (set(before) & set(after)))
    changed = sorted(key for key in set(before) | set(after)
                     if key not in before or key not in after or before[key] != after[key])
    unauthorized = sorted(set(changed) - set(allowed))
    return {"status": "FAIL" if missing or unauthorized else "PASS", "changed": changed,
            "unauthorized_changes": unauthorized, "missing_required": missing,
            "checked_categories": sorted(set(before) & set(after)),
            "scope": "Measured categories only; not complete scene fidelity or visual approval"}


def plan_existing_task(request: str, mode: str, kind: str, contract=None, *, base=None) -> dict:
    if not isinstance(request, str) or not request.strip():
        raise ValueError("request must be a non-empty string")
    if mode not in ("local-edit", "diagnose") or not isinstance(kind, str) or kind not in KINDS:
        raise ValueError("select local-edit or diagnose and an explicit supported edit kind")
    module, reference, allowed = KINDS[kind]
    baseline = None
    if contract is not None:
        baseline = validate_contract(contract, kind, Path.cwd() if base is None else Path(base))
    declared_allowed = set(contract["allowed_changes"]) if baseline else set()
    return {
        "schema_version": "1.0", "artifact_type": "existing_task_plan", "request": request,
        "task_mode": mode, "edit_kind": kind, "selected_skill": "blender", "selected_module": module,
        "required_modules": list(dict.fromkeys(["modules/00-basics.md", module])),
        "references": [x for x in ["references/production/router/existing-task-contract.md", reference] if x],
        "contract_status": "CHECKED" if baseline else "NEEDS_INPUT",
        "baseline": baseline, "declared_contract": contract,
        "supported_change_categories": sorted(allowed),
        "allowed_change_categories": sorted(declared_allowed),
        "preserve_by_default": sorted(CATEGORIES - declared_allowed),
        "steps": ["inspect", "report"] if mode == "diagnose" else
                 ["inspect_and_bind_baseline", "confirm_scope_and_preservation", "minimal_preview",
                  "affected_checks_and_reopen", "deliver_and_record"],
        "execution_allowed": False, "production_state_mutation": False,
        "full_build_gates_required": False, "writes": [],
        "acceptance": {"technical": "NOT_TESTED", "visual": "NOT_TESTED", "user_confirmation": "NOT_RECORDED"},
        "limits": ["read-only plan; no edit, authorization or acceptance is executed",
                   "explicit mode/kind selection is not natural-language routing accuracy",
                   "disk identity does not prove the current GUI contents", "existing production blockers remain effective"],
    }
