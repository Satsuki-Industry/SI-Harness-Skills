#!/usr/bin/env python3
"""只读复盘；执行成功不代表生产门禁或成片质量通过。"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
VALIDATOR = Path(__file__).resolve().parents[3] / "production-projects/scripts/production/validate_state.py"


def inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def external_output(container: Path, output: Path) -> Path:
    output = output.expanduser().absolute()
    if output.is_symlink() or output.is_junction():
        raise ValueError("报告路径不能是链接")
    output = output.resolve()
    if inside(output, container) or inside(container, output):
        raise ValueError("报告路径必须位于完整项目容器之外，且不能覆盖项目的上级目录")
    if output.exists():
        raise ValueError("拒绝覆盖已有报告路径，请指定一个新文件")
    return output


def gate_inventory(root: Path, owned=None, human_reference=None, shared_reference=None) -> list[dict]:
    source = root / "00_SPEC/gates.json"
    if (owned is not None and not owned(root, source)) or not source.exists():
        return []
    data = json.loads(source.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("gates.json 顶层必须是对象")
    rows = []
    for name, gate in data.items():
        if not isinstance(gate, dict):
            rows.append({"gate": name, "issues": ["门记录不是对象"]})
            continue
        issues, references = [], []
        for field in ("subject", "evidence"):
            values = gate.get(field, [])
            if isinstance(values, str):
                values = [values]
            if not isinstance(values, list):
                issues.append(f"{field} 不是路径字符串或列表")
                continue
            for value in values:
                if not isinstance(value, str) or not value.strip():
                    issues.append(f"{field} 含非路径项")
                    continue
                path = (root / value).resolve()
                if shared_reference is not None and shared_reference(root, path):
                    status = 'shared_reference_available' if path.exists() else 'shared_reference_missing'
                elif human_reference is not None and human_reference(root, path):
                    status = 'human_reference_available' if path.exists() else 'human_reference_missing'
                else:
                    status = "outside_project" if not inside(path, root) else "exists" if path.exists() else "missing"
                references.append({"field": field, "path": value, "status": status})
                if status not in ("exists", "human_reference_available", "shared_reference_available"):
                    issues.append(f"{field}: {status}: {value}")
        if gate.get("status") == "passed" and (gate.get("blockers") or gate.get("blocker")):
            issues.append("passed 同时带有显式 blocker，需人工核对适用范围")
        rows.append({"gate": name, "recorded_status": gate.get("status"),
                     "scope": gate.get("scope"), "reviewed_at": gate.get("reviewed_at"),
                     "verdict_note": gate.get("verdict_note"), "references": references, "issues": issues})
    return rows


def review_context(root: Path):
    root = root.expanduser().absolute()
    if not root.is_dir():
        raise ValueError(f"项目不存在: {root}")
    # 全项目写入边界与 Agent 审计根不同；复用规约的布局识别与兼容别名。
    spec = importlib.util.spec_from_file_location("completed_review_validator", VALIDATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    scope = module._workspace_scope()
    return module, scope, scope.layout_roots(root)


def inspect(root: Path) -> dict:
    module, scope, layout = review_context(root)
    return inspect_agent(module, scope, layout['agent'])


def work_inventory(root: Path, owned) -> dict:
    """Bounded, nonrecursive metadata for working assets; never publication evidence."""
    rows = dict(stills=[], editable=[], empty=[], truncated=[],
                scope='02_PROJ/renders and 02_PROJ/blender direct children only; not published')
    for kind, folder, extensions in (
        ('stills', 'renders', {'.png', '.jpg', '.jpeg', '.tif', '.tiff', '.webp', '.exr'}),
        ('editable', 'blender', {'.blend'}),
    ):
        directory = root / '02_PROJ' / folder
        if not owned(root, directory) or not directory.is_dir():
            continue
        for index, path in enumerate(directory.iterdir()):
            if index >= 500:
                rows['truncated'].append(folder)
                break
            if (path.suffix.lower() not in extensions or path.is_symlink()
                    or not owned(root, path) or not path.is_file()):
                continue
            name = path.relative_to(root).as_posix()
            size = path.stat().st_size
            if size:
                rows[kind].append(dict(path=name, bytes=size))
            else:
                rows['empty'].append(name)
        rows[kind].sort(key=lambda row: row['path'])
    rows['empty'].sort()
    return rows


def inspect_agent(module, scope, root: Path) -> dict:
    pipeline, reason = module.detect_schema(root, module.load_schemas())
    if pipeline is None:
        raise ValueError(f"不能识别管线: {reason}")
    result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(VALIDATOR), str(root), "--json"],
                            capture_output=True, text=True, encoding="utf-8", timeout=120)
    if result.returncode not in (0, 1):
        raise ValueError(f"状态检查未能执行: {result.stdout}\n{result.stderr}")
    validation = json.loads(result.stdout)
    state = root / "00_SPEC/pipeline_state.md"
    if not scope.is_owned(root, state) or not state.is_file():
        raise ValueError("没有可读取的 Agent 受管状态文件")
    declarations = [line.strip() for line in state.read_text(encoding="utf-8-sig").splitlines()
                    if "最终交付物" in line]
    candidates = []
    ops = root / "05_OPS"
    if scope.is_owned(root, ops) and ops.is_dir():
        for path in sorted(ops.iterdir()):
            if scope.is_owned(root, path) and path.is_file() and path.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm", ".avi"}:
                stat = path.stat()
                candidates.append({"path": path.relative_to(root).as_posix(), "bytes": stat.st_size,
                                   "mtime_ns": stat.st_mtime_ns})
    return {"mode": "completed_read_only_review", "project": str(root), "pipeline": pipeline,
            "completion_basis": "user_declared", "production_action": "none",
            "accepted_final": None, "quality_acceptance": "not_assessed",
            "state_delivery_declarations": declarations,
            "work_inventory": work_inventory(root, scope.is_owned) if pipeline == '3d-asset' else None,
            "delivery_candidates": candidates, "candidate_scan_scope": "05_OPS 根目录视频；不含子目录/序列帧",
            "historical_validation": {"exit_code": result.returncode, **validation},
            "gates": gate_inventory(root, owned=scope.is_owned, human_reference=scope.is_human_reference,
                                    shared_reference=scope.is_shared_reference),
            "interpretation": "记录可能未覆盖人工成果；历史门只在原范围内有效；候选不等于已验收定稿"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--declared-complete", required=True, action="store_true", help="用户明确说明项目已结束")
    parser.add_argument("--out", required=True, type=Path, help="原项目外的 JSON 报告")
    args = parser.parse_args()
    try:
        module, scope, layout = review_context(args.project_root)
        container = layout['container']
        output = external_output(container, args.out)
        report = inspect_agent(module, scope, layout['agent'])
        content = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        output = external_output(container, args.out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output = external_output(container, output)
        with output.open('x', encoding='utf-8') as stream:
            stream.write(content)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"复盘执行失败: {exc}", file=sys.stderr)
        return 2
    print(f"只读复盘完成: {output}；历史 BLOCK={len(report['historical_validation']['blocks'])}，不执行生产")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
