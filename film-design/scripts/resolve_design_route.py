#!/usr/bin/env python3
"""按明确任务 ID 定位模块；无自然语言分类，无项目写入。"""
import argparse
import json
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
ROUTES = SKILL_ROOT / "assets/design-routes.json"


def resolve(task):
    data = json.loads(ROUTES.read_text(encoding="utf-8"))
    canonical = data["aliases"].get(task, task)
    if canonical not in data["tasks"]:
        raise ValueError(f"未知任务 ID: {task}；依据入口表选择明确任务，不按关键词猜测")
    selected = data["tasks"][canonical]
    root = SKILL_ROOT.parent / selected["skill"]
    entry = root / "SKILL.md"
    paths = ([selected["module"]] if selected["module"] else []) + selected["resources"]
    for path in [entry] + [(SKILL_ROOT.parent / name if (SKILL_ROOT.parent / Path(name).parts[0] / "SKILL.md").is_file() else root / name) for name in paths]:
        if not path.is_file():
            raise ValueError(f"路由依赖缺失: {path}")
    return {"task": canonical, "selected_skill": selected["skill"],
            "selected_module": selected["module"], "required_resources": paths,
            "production_action": "none", "classification": "explicit_task_id"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    args = parser.parse_args()
    try:
        route = resolve(args.task)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(route, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
