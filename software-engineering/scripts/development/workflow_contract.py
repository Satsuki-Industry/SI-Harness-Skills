"""Validate optional workflow declarations using the existing read-only Validator primitives."""
from __future__ import annotations

REVIEW_CHECKS = {"spec-review", "quality-review"}
PROFILES = {"lite", "spec-driven", "controlled"}
CHANGE_KINDS = {"skill", "plugin", "code", "docs"}


def _records(v, raw, field):
    if not isinstance(raw, list) or not raw:
        v.fail(field, "must be a non-empty list")
        return []
    result, seen = [], set()
    for index, value in enumerate(raw):
        name = f"{field}[{index}]"
        item = v.obj(value, name)
        identity = v.text(item.get("id"), name + ".id")
        if identity in seen:
            v.fail(name, "duplicate ID: " + identity)
        seen.add(identity)
        result.append((identity, item, name))
    return result


def validate_workflow(v, raw, data, gate, checks, candidate, high_risk):
    """Return additional required checks. Does not interpret prose, run tests or grant permission."""
    workflow = v.obj(raw, "workflow")
    profile = v.text(workflow.get("profile"), "workflow.profile")
    kind = v.text(workflow.get("change_kind"), "workflow.change_kind")
    if profile not in PROFILES:
        v.fail("workflow.profile", "expected lite, spec-driven or controlled")
    if kind not in CHANGE_KINDS:
        v.fail("workflow.change_kind", "expected skill, plugin, code or docs")
    if kind == "plugin" and profile == "lite":
        v.fail("workflow.profile", "plugin implementation cannot use lite")
    operation = data.get("operation")
    if (high_risk or operation in ("isolated-install", "live-deploy")) and profile != "controlled":
        v.fail("workflow.profile", "high-risk or installation work requires controlled")

    artifacts = v.obj(workflow.get("artifacts"), "workflow.artifacts")
    roles = ("brief",) if profile == "lite" else ("proposal", "spec", "design", "tasks")
    verified_artifacts = {}
    for role in roles:
        verified_artifacts[role] = v.file(artifacts.get(role), "workflow.artifacts." + role)
    spec_record = verified_artifacts.get("brief" if profile == "lite" else "spec")
    spec_sha = spec_record["sha256"] if spec_record else None

    approval = v.obj(workflow.get("scope_approval"), "workflow.scope_approval")
    if approval.get("status") != "approved":
        v.fail("workflow.scope_approval", "scope must be resolved before implementation planning/release")
    if approval.get("basis") not in ("user-request", "explicit-confirmation", "existing-approved-spec"):
        v.fail("workflow.scope_approval.basis", "record the actual request/confirmation/spec basis")
    v.text(approval.get("reference"), "workflow.scope_approval.reference")
    if spec_sha and approval.get("spec_sha256") != spec_sha:
        v.fail("workflow.scope_approval.spec_sha256", "does not match the current specification")

    required = set(REVIEW_CHECKS)
    requirements = {}
    for identity, item, field in _records(v, workflow.get("requirements"), "workflow.requirements"):
        ids = set(v.strings(item.get("checks"), field + ".checks", nonempty=True))
        if not ids - REVIEW_CHECKS:
            v.fail(field + ".checks", "a behavior/acceptance check is required, not only review labels")
        for check_id in ids:
            if check_id not in checks:
                v.fail(field + ".checks", "missing verification check: " + check_id)
        requirements[identity] = ids
        required.update(ids)

    covered = set()
    for _, item, field in _records(v, workflow.get("tasks"), "workflow.tasks"):
        req_ids = set(v.strings(item.get("requirements"), field + ".requirements", nonempty=True))
        ids = set(v.strings(item.get("checks"), field + ".checks", nonempty=True))
        covered.update(req_ids)
        permitted_checks = set()
        for req_id in req_ids:
            if req_id not in requirements:
                v.fail(field + ".requirements", "unknown requirement: " + req_id)
            else:
                if not (ids & requirements[req_id]) - REVIEW_CHECKS:
                    v.fail(field + ".checks", "task/check mapping lacks behavior for " + req_id)
                permitted_checks.update(requirements[req_id])
        if not ids.issubset(permitted_checks):
            v.fail(field + ".checks", "task/check mapping must implement its own requirement behavior")
        for check_id in ids:
            if check_id not in checks:
                v.fail(field + ".checks", "missing verification check: " + check_id)
        required.update(ids)
        test_first = v.obj(item.get("test_first"), field + ".test_first")
        mode = test_first.get("mode")
        if mode == "red-green":
            v.file(test_first.get("red"), field + ".test_first.red")
            exit_code = test_first.get("red_exit_code")
            if type(exit_code) is not int or exit_code <= 0:
                v.fail(field + ".test_first.red_exit_code", "must be a positive native failure exit, not boolean/zero")
            v.text(test_first.get("expected_failure"), field + ".test_first.expected_failure")
            green_check = v.text(test_first.get("green_check"), field + ".test_first.green_check")
            if green_check not in ids - REVIEW_CHECKS:
                v.fail(field + ".test_first.green_check", "must name this task's behavior check, not a review")
        elif mode == "exception":
            v.text(test_first.get("reason"), field + ".test_first.reason")
        elif mode != "pending" or gate == "release":
            v.fail(field + ".test_first", "release requires red-green evidence or an explained exception")
    for identity in set(requirements) - covered:
        v.fail("workflow.tasks", "requirement has no task: " + identity)

    for name in sorted(REVIEW_CHECKS):
        check = checks.get(name)
        if check is None:
            if gate == "release":
                v.fail("workflow.review", "missing review check: " + name)
            continue
        if gate != "release" and check.get("status") != "PASS":
            continue
        if spec_sha and check.get("spec_sha256") != spec_sha:
            v.fail("workflow.review." + name + ".spec_sha256", "review is stale for the current spec")
        reviewer = v.text(check.get("reviewer"), "workflow.review." + name + ".reviewer")
        independence = check.get("independence")
        if independence not in ("self", "external") or (reviewer == "self" and independence != "self"):
            v.fail("workflow.review." + name + ".independence", "declare actual self/external review; do not relabel self as independent")
        blockers = check.get("open_blockers")
        if type(blockers) is not int or blockers != 0:
            v.fail("workflow.review." + name + ".open_blockers", "must explicitly be zero before release")

    sync = v.obj(workflow.get("spec_sync"), "workflow.spec_sync")
    status = sync.get("status")
    if status == "done":
        v.files(sync.get("evidence"), "workflow.spec_sync.evidence", nonempty=True)
        v.text(sync.get("reason"), "workflow.spec_sync.reason")
    elif status == "not-needed":
        v.text(sync.get("reason"), "workflow.spec_sync.reason")
    elif status != "pending" or gate == "release":
        v.fail("workflow.spec_sync", "sync current rules or explain why no spec update is needed")
    return required
