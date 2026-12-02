"""Locate files for an explicit asset task; never submit work or change state."""
import argparse
import json
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[2]
ROUTES = SKILL_ROOT / "assets/shared/asset-task-routes.json"


def resolve(task):
    tasks = json.loads(ROUTES.read_text(encoding="utf-8"))["tasks"]
    if task not in tasks:
        raise ValueError(f"未知任务ID: {task}；先按入口选择明确任务，不猜测自然语言或旧角色名")
    selected = tasks[task]
    root = SKILL_ROOT.parent / selected["skill"]
    paths = ([selected["module"]] if selected["module"] else []) + selected["resources"]
    for path in [root / "SKILL.md"] + [(SKILL_ROOT.parent / name if (SKILL_ROOT.parent / Path(name).parts[0] / "SKILL.md").is_file() else root / name) for name in paths]:
        if not path.is_file():
            raise ValueError(f"路由依赖缺失: {path}")
    return {"task": task, "selected_skill": selected["skill"],
            "selected_module": selected["module"], "required_resources": paths,
            "production_action": "none", "classification": "explicit_task_id"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    args = parser.parse_args()
    try:
        result = resolve(args.task)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
