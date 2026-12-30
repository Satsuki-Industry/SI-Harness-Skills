# 资产能力定位

本节点仅返回所需能力。已知任务 ID 时，使用[任务定位器](../../scripts/shared/resolve_asset_route.py)查询[任务表](../../assets/shared/asset-task-routes.json)。不得依据旧角色名称推定任务。下表选装标记表示包可按需安装。选定某项后必须具备其能力，缺失时只暂停该项，禁止擅自换用其他技术路线。

| 请求 | 调用入口 |
|---|---|
| 参考用途、原生与生成方式选择、复杂场景依赖 | [资产任务分流](asset-method-selection.md) |
| 输入类别、兼容字段和必要证据 | [资产输入契约](../../../asset-contracts/references/production/asset-input-contract.md) |
| 图像制作、元素提取、正侧视图、修复及图像或视频提示词 | 媒体制作（选装 `media-generation/SKILL.md`） |
| 生成式建模的输入与方案 | 模型入口（选装 `model-generation/SKILL.md`） `model.validate`、`model.plan` |
| 已有 Tripo 任务、状态未知或等待中断 | 查询（选装 `model-generation/modules/generation/tripo.md`） `model.status` 或恢复（选装 `model-generation/modules/generation/recover.md`） `model.recover`，不得转入新建 |
| 跨工具技术检查 | [通用资产验收](../../../asset-contracts/references/shared/asset-review.md) `rules.asset-review` |
| 取回现有成果、转换或模型来源专项验收 | 按模型入口（选装 `model-generation/SKILL.md`）分别选择 `model.download`、`model.convert` 或 `model.review` |
| 既有工程局部调整或只读诊断 | Blender 局部任务（选装 `blender/SKILL.md#任务直达`） `blender.local` |
| 原生建模、UV、材质、动画、渲染及工程检查 | Blender 能力目录（选装 `blender/SKILL.md#能力选择`），路线未定时调用 `blender.production-router` |
| 影视设计的创建与修改 | 影视设计（选装 `film-design/SKILL.md`） |

单项任务返回调用方。跨阶段任务返回所属流程。沿用已确认的资产、指定目录、原任务标识和预算。切换能力不得重置重试次数、扩大费用授权或建立第二套项目状态。接口调用成功不代表身份、视觉或业务验收通过。
