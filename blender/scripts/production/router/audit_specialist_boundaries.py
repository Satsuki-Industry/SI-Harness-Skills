#!/usr/bin/env python3
"""Audit current Blender module boundaries, without Blender or project mutation."""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import re
from typing import Any

SUITE_ROOT = Path(__file__).resolve().parents[3]
ROUTER_DIR = SUITE_ROOT / "scripts/production/router"
STATE_FILES = ("task_route.json", "stage_state.json", "production_analysis.json")


def module_map() -> dict[str, str]:
    tree = ast.parse((ROUTER_DIR / "route_blender_task.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "MODULE_BY_ROLE" for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("Router module mapping missing")


def audit() -> dict[str, Any]:
    failures, checks = [], []

    def check(condition, message):
        checks.append(message)
        if not condition:
            failures.append(message)

    try:
        mapping = module_map()
    except (OSError, ValueError, SyntaxError) as exc:
        return {"status": "FAIL", "failures": [str(exc)], "checks": []}
    domains = {key: value for key, value in mapping.items() if key != "blender-production-router"}
    actual = set((SUITE_ROOT / "modules/production").glob("*.md"))
    check(len(domains) == 14 and {SUITE_ROOT / p for p in domains.values()} == actual,
          "Router maps all fourteen domain modules")
    check(list(SUITE_ROOT.rglob("SKILL.md")) == [SUITE_ROOT / "SKILL.md"],
          "One discoverable Blender entrypoint")
    check((SUITE_ROOT / mapping["blender-production-router"]).is_file(), "Coordinator module exists")
    for owner, relative in domains.items():
        path = SUITE_ROOT / relative
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        check(any(term in text for term in ("Router", "production-protocol", "native-component-contract", "Suite Authority")),
              "Coordinator boundary: " + owner)

    contract_dir = SUITE_ROOT / "references/production/router"
    for name in ("system-choice-contract.md", "native-component-contract.md"):
        check((contract_dir / name).is_file(), "Contract exists: " + name)
    contract = contract_dir / "system-choice-contract.md"
    text = contract.read_text(encoding="utf-8") if contract.is_file() else ""
    check("native_boolean_required_for_normal_hard_surface_cuts" in text, "Native Boolean evidence rule")
    check(all(term in text for term in ("field-driven", "adaptive", "node_candidate")), "Node escalation criteria")
    native = contract_dir / "native-component-contract.md"
    text = native.read_text(encoding="utf-8") if native.is_file() else ""
    check(bool(re.search(r"not\s+(?:a\s+)?last[-\s]resort\s+system", text, re.I)), "Nodes are not a last-resort system")

    stale = re.compile(r"geometry nodes\s+(?:only\s+)?when\s+(?:the\s+)?user\s+explicitly|only\s+use\s+geometry nodes\s+when\s+the\s+user", re.I)
    for path in (SUITE_ROOT / "modules").rglob("*.md"):
        check(not stale.search(path.read_text(encoding="utf-8")), "No stale explicit-only node rule: " + path.name)

    write_pattern = re.compile(r"(?:" + "|".join(map(re.escape, STATE_FILES)) + r").*(?:write_text|json\.dump|rename|replace|unlink)", re.I)
    for path in (SUITE_ROOT / "scripts/production").rglob("*.py"):
        # Router scripts own state. Smoke scripts write isolated test fixtures.
        if ROUTER_DIR in path.parents or path.name.endswith("_smoke.py"):
            continue
        hits = [line for line in path.read_text(encoding="utf-8").splitlines() if write_pattern.search(line)]
        check(not hits, "No direct non-coordinator state writer: " + str(path.relative_to(SUITE_ROOT)))

    asset = SUITE_ROOT / domains["blender-local-asset-library"]
    text = asset.read_text(encoding="utf-8")
    check("read-only" in text.lower() and "does not own a production" in text.lower(), "Asset discovery has no stage authority")
    for path in (SUITE_ROOT / "scripts/production/local-asset-library").glob("*.py"):
        source = path.read_text(encoding="utf-8")
        check(not any(term in source for term in ("bpy.ops.wm.save_as_mainfile", "bpy.ops.wm.append", "bpy.ops.wm.link", "bpy.data.libraries.load")),
              "Asset inspector does not save or import source: " + path.name)
    return {"schema_version": "1.0", "status": "PASS" if not failures else "FAIL",
            "suite_root": str(SUITE_ROOT), "skill_count": 1, "module_count": len(domains),
            "checks": checks, "failures": failures, "warnings": []}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output")
    args = parser.parse_args()
    report = audit()
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        output = Path(args.output).expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    print(text)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
