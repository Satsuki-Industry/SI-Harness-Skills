#!/usr/bin/env python3
"""只读判断资产任务所在上下文；不初始化、不搬迁、不推断阶段已通过。"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
VALIDATOR = Path(__file__).resolve().parents[3] / "production-projects/scripts/production/validate_state.py"


def inspect(root):
    root = Path(root).expanduser().absolute()
    if not root.is_dir():
        raise ValueError("项目目录不存在")
    spec = importlib.util.spec_from_file_location("asset_context_validator", VALIDATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    root = module._workspace_scope().audit_root(root)
    state = root / "00_SPEC/pipeline_state.md"
    legacy = [name for name in ("concepts", "split", "views", "review_logs", "output") if module._workspace_scope().is_owned(root, root / name) and (root / name).is_dir()]
    if module._workspace_scope().is_owned(root, state) and state.is_file():
        pipeline, reason = module.detect_schema(root, module.load_schemas())
        if not pipeline:
            raise ValueError(f"无法识别已有所属管线: {reason}")
        mode = "standalone" if pipeline == "3d-asset" else "component"
    else:
        pipeline = None
        mode = "legacy_read_only" if legacy else "uninitialized"
    return {"project": str(root), "mode": mode, "pipeline": pipeline,
            "legacy_directories": legacy, "production_action": "none",
            "interpretation": "核对实际成果和人工完成范围后再确定下一步；日志或目录存在不等于阶段通过"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    args = parser.parse_args()
    try:
        result = inspect(args.project_root)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
