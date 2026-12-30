---
name: conventions
description: 用于任务分流、授权、工程目录、项目状态、证据、质量判定和恢复。支持软件项目跨会话接手、Spec 维护与设计偏移复核，也适用于影视和 3D 制作。跨阶段编排由 pipelines 负责。
---

# 工程规约

## 适用范围

按当前委托或可信宿主确定项目、导航和读界，缺失或冲突只问该项。首步只读获准导航，再按授权定点查阅。列名也是读取，不得先列项目或父目录。局部授权不调用整库索引或整树检查。

按[公共约定](modules/00-common.md#1-先分任务不自动扩大范围)核对目标和权限。单项直达专业能力；跨阶段核对接入条件后转 [pipelines](../pipelines/SKILL.md)。

## 按需读取

1. [共用只读加载器](scripts/runtime/load_capability.py)按声明直接取包，每批先附[公共保护](modules/01-guard.md)。不可用时先读公共保护，再按表读适用全文。
2. 影视与 3D 工程新建、恢复或写入前须先读[制作工程规约](modules/20-production-projects.md)，再核专项条件；不写项目的单项方法不加载整篇。
3. 开发项目的目录、记录与保护范围按[软件项目规约](modules/30-software-projects.md)。接手、查设计约束或复核变更范围用 `rules.continuity`，沿用原有权威，不自动建索引或改工作区。
4. 续作自动核对[只读接手](references/project-handoff.md)加 `rules.common:handoff=true`；换根或环境改用 `rules.common:handoff=relocate`（含[复工核对](references/project-relocation.md)）。单项诊断只核本项，不按旧待办执行。
5. 超预算按依赖分批。同任务原文仍完整可见且摘要一致才可用 `--seen SHA256`。仅余摘要须重取，缺必需条款暂停。加载不替代验收。

以下为在本 Skill 根目录运行的独立示例。加载器只返回资料，不建立或修改项目。部分安装可用 `--check` 查看缺少的入口；实际请求须具备所选依赖，完整分发须通过 `--check-suite`。

```text
python -B scripts/runtime/load_capability.py rules.project rules.asset
python -B scripts/runtime/load_capability.py rules.software rules.testing
```

## 规约索引

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `rules.guard` | [公共保护](modules/01-guard.md) | — |
| `rules.common` | [任务分流、授权与证据](modules/00-common.md) | `handoff=true/relocate`；`coordination=true` |
| `rules.project` | [制作工程规约](modules/20-production-projects.md) | — |
| `rules.product` | [产品视频接入与质检](references/production/product-video-conditions.md) | — |
| `rules.video` | [短剧与 MV 接入、交接及专项判据](references/production/video-conditions.md) | — |
| `rules.video-qc` | [短剧与 MV 共用质检](references/production/shared-video-conditions.md) | — |
| `rules.asset` | [3D 资产接入与验收](references/production/3d-asset-conditions.md) | — |
| `rules.input` | [资产输入与兼容字段](references/production/asset-input-contract.md) | — |
| `rules.review` | [结项只读复盘](references/production/review-conditions.md) | — |
| `rules.retention` | [过程工程保留与存储复核](references/production/engineering-retention.md) | — |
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
<!-- capabilities:end -->

## 配套资源

- [规约声明](assets/capabilities.json)用于生成上表。新建制作项目按实际布局使用[新项目导航模板](assets/production/templates/project_readme.md.template)。
- 查询人工区与共享区时使用[工作区索引](scripts/production/workspace_scope.py)，`--kind` 可选 `shared`、`docs` 或 `deliverables`。
- 核对 Agent 受管内容及台账时使用[状态校验器](scripts/production/validate_state.py)。存储复核使用[保留候选规划器](scripts/production/plan_retention.py)，不执行清理。

## 执行限制

1. 仅审查 Agent 受托范围。人工原件默认只读，不得将索引作为人工生产台账。
2. 开发项目沿用原有布局。既有制作项目不得自动迁移。
3. 规约规定检查依据和通过条件。校验结果不构成制作、发布或清理授权。
