---
name: production-projects
description: 管理制作工程范围、状态、证据与结项只读复盘。软件仓库沿用自己的开发布局。
---

# 制作工程与复盘

## 适用范围

项目操作先核[公共保护](../conventions/modules/01-guard.md)，再按下表选规约。新工程可用[导航模板](assets/production/templates/project_readme.md.template)。换机按[通用复工](../conventions/references/project-relocation.md)及[制作换机补充](references/production/project-relocation.md)逐项核对。

按授权使用[工作区索引](scripts/production/workspace_scope.py)、[状态校验器](scripts/production/validate_state.py)和[保留候选规划器](scripts/production/plan_retention.py)。人工区仅索引，校验限 Agent 受托范围。复盘按 "flow.review"，存储复核加 "retention=true"。复盘不得启动制作或清理，不更改旧项目布局。

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `rules.project` | [制作工程规约](modules/20-production-projects.md) | — |
| `rules.review` | [结项只读复盘](references/production/review-conditions.md) | — |
| `rules.retention` | [过程工程保留与存储复核](references/production/engineering-retention.md) | — |
| `flow.review` | [已结束项目只读复盘](modules/shared/80-completed-review.md) | `retention=true` |
<!-- capabilities:end -->

[能力声明](assets/capabilities.json) · [加载器](../conventions/scripts/runtime/load_capability.py)预览

```text
python -B ../conventions/scripts/runtime/load_capability.py --plan flow.review
```

## 执行限制

只处理已授权的输入。指定方法缺失或证据不足时暂停相关动作，保留既有成果。工具输出不代替项目验收。

标有“选装”的资料按所选任务查阅。对应分支缺少必需能力时暂停该分支，不静默替换方法。
