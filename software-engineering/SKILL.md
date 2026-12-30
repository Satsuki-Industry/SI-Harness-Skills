---
name: software-engineering
description: 软件与插件开发、接手、测试、审查、发布和恢复。支持跨会话 Spec 与决定延续，评估吸收外部 Skill、项目复盘经验及同方向方法。
---

# 软件工程

## 适用范围

开发项目沿用现有目录和状态，先读[公共保护](../conventions/modules/01-guard.md)及[软件项目规约](modules/30-software-projects.md)。按[开发入口](modules/10-development.md)选择任务，实施前读[主流程](modules/development/00-development-workflow.md)。

- 续作先核[只读接手](../conventions/references/project-handoff.md)和[项目依据](references/development/project-continuity.md)。并行、上游交付或中断按需查[协作工具](references/development/task-coordination.md)，换机补读[软件复工条件](references/development/project-relocation.md)。
- 评估外部 Skill、复访已有来源或提炼项目经验，先查[方法比较与取舍](references/development/method-review.md)。翻译、安装排障或单纯复盘不启动吸收。

## 按需调用

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `rules.software` | [软件项目规约](modules/30-software-projects.md) | — |
| `rules.continuity` | [长期开发方向与 Spec 维护](references/development/project-continuity.md) | — |
| `rules.change` | [开发基线与局部实现](references/development/10-change.md) | — |
| `rules.testing` | [测试、诊断与证据](references/development/20-testing.md) | — |
| `rules.host` | [宿主隔离与外部恢复](references/development/30-host-integration.md) | — |
| `rules.release` | [版本管理、发布与恢复](references/development/40-release-recovery.md) | — |
| `rules.protocol` | [变更单与两类审查](references/development/change-protocol.md) | — |
| `rules.contract` | [开发执行清单契约](references/development/execution-contract.md) | — |
| `rules.github` | [GitHub 操作与认证](references/development/github-operations.md) | — |
| `rules.profile` | [技能与插件专项验收](references/development/skill-and-plugin-profiles.md) | — |
| `flow.dev` | [软件开发与交付](modules/10-development.md) | `step=continuity/change/test/review/host/release/deploy/github/contract/profile` |
<!-- capabilities:end -->

在本入口根目录调用[共用只读加载器](../conventions/scripts/runtime/load_capability.py)。按[能力声明](assets/capabilities.json)每批只选一个流程节点。工具不可用时按上表手读。

```text
python -B ../conventions/scripts/runtime/load_capability.py "flow.dev:step=continuity"
```

## 执行限制

按授权区分只读诊断、源码修改、隔离测试、发布和正式部署。接手不自动执行旧任务，局部授权不盘点全库，不在当前正式宿主首次试装。
