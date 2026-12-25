#!/usr/bin/env python3
"""Read-only development policy checks. Never run commands, install, or grant permission."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PureWindowsPath
import re
import sys
from typing import Any

SCHEMA_VERSION = "1.0"
ROOT_ROLES = {"plugins", "config", "data", "cache"}
RISK_FLAGS = {"shared_state", "startup", "self_hosted", "data_migration"}
HOST_CHECKS = {"host-install", "host-start", "host-restart", "host-uninstall"}
STATUSES = {"PASS", "WARN", "NOT_TESTED", "FAIL"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def canonical_path(raw: Any, base: Path) -> Path:
    if not isinstance(raw, str) or not raw.strip() or "\x00" in raw:
        raise ValueError("path must be a non-empty literal string")
    if os.name != "nt" and PureWindowsPath(raw).drive:
        raise ValueError("foreign Windows path cannot be verified on this OS")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = base / path
    return path.resolve(strict=True)


def overlap(left: Path, right: Path) -> bool:
    a, b = os.path.normcase(str(left)), os.path.normcase(str(right))
    return Path(a).is_relative_to(Path(b)) or Path(b).is_relative_to(Path(a)) or left.samefile(right)


def environment_fingerprint(environment: dict) -> str:
    """Fingerprint normalized, already validated environment identity, not live process state."""
    return hashlib.sha256(json.dumps(environment, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


class Validator:
    def __init__(self, base: Path):
        self.base = base
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.checked: list[str] = []

    def fail(self, field: str, message: str):
        self.errors.append(f"{field}: {message}")

    def obj(self, value: Any, field: str) -> dict:
        if not isinstance(value, dict):
            self.fail(field, "must be an object")
            return {}
        return value

    def text(self, value: Any, field: str) -> str:
        if not isinstance(value, str) or not value.strip():
            self.fail(field, "must be a non-empty string")
            return ""
        return value

    def strings(self, value: Any, field: str, *, nonempty=False) -> list[str]:
        if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
            self.fail(field, "must be a list of non-empty strings")
            return []
        if nonempty and not value:
            self.fail(field, "must not be empty")
        if len(value) != len(set(value)):
            self.fail(field, "duplicate entries")
        return value

    def file(self, value: Any, field: str, *, require_content=False) -> dict | None:
        entry = self.obj(value, field)
        sha = entry.get("sha256")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            self.fail(field, "sha256 must be 64 lowercase hex characters")
            return None
        try:
            path = canonical_path(entry.get("path"), self.base)
            if not path.is_file():
                raise ValueError("not a regular file")
            if require_content and not path.stat().st_size:
                raise ValueError("empty evidence file")
            if digest(path) != sha:
                raise ValueError("SHA-256 mismatch")
        except (OSError, ValueError, RuntimeError) as exc:
            self.fail(field, str(exc))
            return None
        self.checked.append(field)
        return {"path": os.path.normcase(str(path)), "sha256": sha}

    def files(self, value: Any, field: str, *, nonempty=False, require_content=False) -> list[dict]:
        if not isinstance(value, list):
            self.fail(field, "must be a list")
            return []
        if nonempty and not value:
            self.fail(field, "must not be empty")
        result = []
        for index, item in enumerate(value):
            record = self.file(item, f"{field}[{index}]", require_content=require_content)
            if record:
                result.append(record)
        return result

    def environment(self, value: Any, field: str) -> dict | None:
        before = len(self.errors)
        env = self.obj(value, field)
        identity = self.text(env.get("id"), field + ".id")
        runtime = self.obj(env.get("runtime"), field + ".runtime")
        version = self.text(runtime.get("version"), field + ".runtime.version")
        binary = self.file(runtime.get("binary"), field + ".runtime.binary")
        roots = self.obj(env.get("roots"), field + ".roots")
        if not ROOT_ROLES.issubset(roots):
            self.fail(field, "roots must include plugins, config, data and cache")
        normalized = {}
        for name, raw in roots.items():
            self.text(name, field + ".roots key")
            try:
                path = canonical_path(raw, self.base)
                if not path.is_dir():
                    raise ValueError("root must be an existing directory")
                normalized[name] = os.path.normcase(str(path))
            except (OSError, ValueError, RuntimeError) as exc:
                self.fail(field + ".roots." + str(name), str(exc))
        if len(self.errors) != before:
            return None
        return {"id": identity, "runtime": {"version": version, "binary": binary}, "roots": normalized}

    def isolated(self, test: dict, other: dict, field: str):
        if test["id"] == other["id"]:
            self.fail(field, "environment IDs must differ")
        for left_name, left in test["roots"].items():
            for right_name, right in other["roots"].items():
                if overlap(Path(left), Path(right)):
                    self.fail(field, f"shared/nested writable roots: {left_name} <-> {right_name}")

    def validate(self, document: Any, gate: str, *, require_workflow: bool = False) -> dict:
        data = self.obj(document, "contract")
        if data.get("schema_version") != SCHEMA_VERSION:
            self.fail("schema_version", "unsupported or missing version")
        self.text(data.get("task_id"), "task_id")
        self.text(data.get("objective"), "objective")
        operation = data.get("operation")
        if not isinstance(operation, str) or operation not in ("source-change", "isolated-install", "live-deploy"):
            self.fail("operation", "expected source-change, isolated-install or live-deploy")
            operation = "invalid"
        if gate == "plan" and operation == "live-deploy":
            self.fail("gate", "live deployment requires the release gate")
        baseline = self.obj(data.get("baseline"), "baseline")
        self.text(baseline.get("revision"), "baseline.revision")
        if type(baseline.get("dirty")) is not bool:
            self.fail("baseline.dirty", "must explicitly be true or false; unknown is not clean")
        self.files(baseline.get("snapshots"), "baseline.snapshots", nonempty=True)
        scope = self.obj(data.get("scope"), "scope")
        allowed = self.strings(scope.get("allowed"), "scope.allowed", nonempty=True)
        protected = self.strings(scope.get("protected"), "scope.protected")
        forbidden = self.strings(scope.get("forbidden"), "scope.forbidden", nonempty=True)
        if set(allowed) & set(protected):
            self.fail("scope", "identical items cannot be both allowed and protected")
        if set(allowed) & set(forbidden):
            self.fail("scope", "identical items cannot be both allowed and forbidden")
        risk = self.obj(data.get("risk"), "risk")
        for name in RISK_FLAGS:
            if type(risk.get(name)) is not bool:
                self.fail("risk." + name, "must explicitly be true or false")
        high_risk = any(risk.get(name) is True for name in RISK_FLAGS)
        candidate = None
        if data.get("candidate") is not None:
            candidate = self.file(data["candidate"], "candidate")
        if gate == "release" and candidate is None:
            self.fail("candidate", "a verified candidate is required for release")

        verification = self.obj(data.get("verification"), "verification")
        required = set(self.strings(verification.get("required"), "verification.required", nonempty=True))
        raw_checks = verification.get("checks")
        if not isinstance(raw_checks, list):
            self.fail("verification.checks", "must be a list")
            raw_checks = []
        checks = {}
        for index, raw in enumerate(raw_checks):
            key = f"verification.checks[{index}]"
            item = self.obj(raw, key)
            name = self.text(item.get("id"), key + ".id")
            if name in checks:
                self.fail(key, "duplicate check ID")
            checks[name] = item
            status = item.get("status")
            if not isinstance(status, str) or status not in STATUSES:
                self.fail(key, "invalid status")
                status = "INVALID"
            self.files(item.get("evidence"), key + ".evidence", nonempty=status == "PASS",
                       require_content=status == "PASS")
            if status in {"WARN", "NOT_TESTED", "FAIL"}:
                self.text(item.get("reason"), key + ".reason")
            if status == "PASS" and (candidate is None or item.get("candidate_sha256") != candidate["sha256"]):
                self.fail(key, "PASS must bind the current candidate SHA-256")
        for name in required:
            if name not in checks:
                self.fail("verification.required", "missing check: " + name)

        host_risk = risk.get("startup") is True or risk.get("self_hosted") is True
        host_needed = operation in {"isolated-install", "live-deploy"} or (host_risk and gate == "release")
        environments = {}
        if host_needed:
            host = self.obj(data.get("host"), "host")
            for role in ("active", "test", "target"):
                environments[role] = self.environment(host.get(role), "host." + role)
            active, test, target = (environments.get(x) for x in ("active", "test", "target"))
            if active and test:
                self.isolated(test, active, "host.test_vs_active")
            if target and active and operation == "isolated-install":
                self.isolated(target, active, "host.target_vs_active")
            if test and target:
                if operation == "live-deploy":
                    self.isolated(test, target, "host.test_vs_target")
                if test["runtime"] != target["runtime"]:
                    # Executable paths can differ, but version and bytes must match.
                    if (test["runtime"]["version"] != target["runtime"]["version"]
                            or test["runtime"]["binary"]["sha256"] != target["runtime"]["binary"]["sha256"]):
                        self.fail("host.runtime", "tested and target runtime version/bytes differ")
            if gate == "release":
                required.update(HOST_CHECKS)
                if test:
                    fingerprint = environment_fingerprint(test)
                    for name in HOST_CHECKS | ({"external-recovery"} if high_risk or operation == "live-deploy" else set()):
                        if name in checks and checks[name].get("environment_sha256") != fingerprint:
                            self.fail("verification." + name, "stale or missing test environment fingerprint")
        elif high_risk:
            self.warnings.append("Host inventory and recovery are not yet checked; source planning only")

        if operation in {"isolated-install", "live-deploy"}:
            auth = self.obj(data.get("deployment"), "deployment")
            if auth.get("authorized") is not True:
                self.fail("deployment", "explicit authorization is required")
            self.text(auth.get("authorization_ref"), "deployment.authorization_ref")
            target = environments.get("target")
            if target and auth.get("target_id") != target["id"]:
                self.fail("deployment", "authorization target differs from target environment")
            if not candidate or auth.get("candidate_sha256") != candidate["sha256"]:
                self.fail("deployment", "authorization must bind the current candidate")

        if gate == "release" and (high_risk or operation == "live-deploy"):
            recovery = self.obj(data.get("recovery"), "recovery")
            if recovery.get("independent_of_host") is not True:
                self.fail("recovery", "external recovery must be independent of the modified host")
            self.text(recovery.get("executor"), "recovery.executor")
            self.file(recovery.get("procedure"), "recovery.procedure")
            self.files(recovery.get("backups"), "recovery.backups", nonempty=True)
            required.add("external-recovery")
        workflow_policy = "legacy_not_requested"
        if "workflow" in data or require_workflow:
            path = Path(__file__).resolve().with_name("workflow_contract.py")
            spec = importlib.util.spec_from_file_location("development_workflow_contract", path)
            if spec is None or spec.loader is None:
                raise ValueError("workflow checker is unavailable")
            workflow_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(workflow_module)
            required.update(workflow_module.validate_workflow(self, data.get("workflow"), data, gate,
                                                              checks, candidate, high_risk))
            workflow_policy = "checked_declarations_only"
        if gate == "release":
            for name in sorted(required):
                if checks.get(name, {}).get("status") != "PASS":
                    self.fail("release", "required check is not PASS: " + name)
        not_checked = [name for name, item in checks.items() if item.get("status") == "NOT_TESTED"]
        return {"schema_version": SCHEMA_VERSION, "gate": gate, "task_id": data.get("task_id"),
                "decision": "FAIL" if self.errors else "PASS", "errors": self.errors,
                "warnings": self.warnings, "checked_files": self.checked, "not_tested": not_checked,
                "workflow_policy": workflow_policy,
                "environment_fingerprints": {name: environment_fingerprint(env) for name, env in environments.items() if env},
                "scope": "Policy declarations, listed file hashes and declared writable-root isolation only",
                "not_proven": ["truth of authorization or test reports", "complete discovery of writable paths",
                               "actual host compatibility, installation, recovery or user acceptance"],
                "actions_executed": []}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path)
    parser.add_argument("--gate", choices=("plan", "release"), default="plan")
    parser.add_argument("--require-workflow", action="store_true", help="Require the unified development-workflow extension")
    args = parser.parse_args(argv)
    try:
        source = args.contract.expanduser().resolve(strict=True)
        report = Validator(source.parent).validate(load_json(source), args.gate, require_workflow=args.require_workflow)
    except (OSError, ValueError, RuntimeError) as exc:
        report = {"decision": "FAIL", "errors": [str(exc)], "actions_executed": []}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(report["decision"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
