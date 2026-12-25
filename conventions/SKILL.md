---
name: conventions
description: 用于任务分流、授权、工程目录、项目状态、证据、质量判定和恢复。支持软件项目跨会话接手、Spec 维护与设计偏移复核，也适用于影视和 3D 制作。跨阶段编排由 pipelines 负责。
---

# 工程规约

## 适用范围

调用管线前，按[公共约定](modules/00-common.md#1-先分任务不自动扩大范围)确认交付目标和授权范围。单项任务直接调用专业能力；跨阶段任务按适用规约核对接入条件，再转交 [pipelines](../pipelines/SKILL.md)。

## 按需读取

1. [共用只读加载器](scripts/runtime/load_capability.py)按请求组合各入口声明，每批先附[公共保护](modules/01-guard.md)。无需先查询目录。工具不可用时先读公共保护，再按下表链接读取适用全文。
2. 影视与 3D 制作项目新建、恢复或写入前须先读[制作工程规约](modules/20-production-projects.md)，再核对专项条件。只需单项方法且不涉及项目写入时，不加载完整制作工程规约。
3. 开发项目的目录、记录和保护范围适用[软件项目规约](modules/30-software-projects.md)。跨会话接手、定位设计约束或复核变更范围时用 `rules.continuity`。沿用原有权威，不自动创建索引或改写工作区。
4. 超出预算时按任务依赖分批读取。仅当完整正文仍在当前上下文可见且摘要一致时，才可复用。缺少必需条款时暂停，不得以摘要或加载成功替代验收。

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
| `rules.common` | [任务分流、授权与证据](modules/00-common.md) | — |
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
