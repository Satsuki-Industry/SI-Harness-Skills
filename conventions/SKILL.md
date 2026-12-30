---
name: conventions
description: 用于任务分流、授权范围、跨会话接手、换机复工、并行依赖和验证边界。单项任务直达已装专业能力，按需进入领域流程。
---

# 工程规约

## 适用范围

按当前委托或可信宿主确定项目、导航和读界，缺失或冲突只问该项。首步只读获准导航，再按授权定点查阅。列名也是读取，不得先列项目或父目录。局部授权不调用整库索引或整树检查。

按[公共约定](modules/00-common.md#1-先分任务不自动扩大范围)核对目标和权限。单项直达专业能力，跨阶段核对接入条件后进入相应流程。作业必需的能力或证据缺失时，说明影响并暂停相关动作。

## 按需读取

1. [共用只读加载器](scripts/runtime/load_capability.py)按[声明](assets/capabilities.json)及[组合与归属](assets/packages.json)取包，每批先附[公共保护](modules/01-guard.md)。不可用时先读公共保护，再按表读适用全文。
2. 续作先核[只读接手](references/project-handoff.md)，换根或环境再查[复工核对](references/project-relocation.md)。并行或有上游时查[协作条件](references/task-coordination.md)。只读诊断不按待办执行。
3. 超预算按依赖分批。同任务原文仍完整可见且摘要一致才可用 `--seen SHA256`。仅余摘要须重取，缺必需条款暂停。加载不替代验收。

## 规约索引

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `rules.guard` | [公共保护](modules/01-guard.md) | — |
| `rules.common` | [任务分流、授权与证据](modules/00-common.md) | `handoff=true/relocate`；`coordination=true` |
<!-- capabilities:end -->

在本入口根目录运行下列命令取接手资料。换机用 `handoff=relocate`，并行追加 `coordination=true`。软件工程和制作工程分别提供适用的专项说明。

```text
python -B scripts/runtime/load_capability.py "rules.common:handoff=true"
```

## 执行限制

1. 仅审查 Agent 受托范围。人工原件默认只读，不得将索引作为人工生产台账。既有项目不得自动迁移。
2. `--check` 可查看当前安装，`--check-suite` 核完整套件。实际请求须具备所选依赖。检查结果不构成制作、发布或清理授权。
