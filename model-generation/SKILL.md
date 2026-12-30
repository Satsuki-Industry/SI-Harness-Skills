---
name: model-generation
description: 用于生成式 3D 的输入检查、视图准备、文本／单图／多视图建模，以及 Tripo 官方 CLI 原任务查询、等待恢复、下载、格式转换和模型技术验收。原生加工由 blender 负责。
---

# 生成式 3D 制作

## 适用范围

已有任务优先核对原 `task_id`。仅查状态、恢复等待或下载现有成果时，不进入新建分支。目标不明确时先区分“取回已有文件”与“创建新成果”，不得以转换替代下载。

生成模型需要再加工时，按授权交给 Blender 做贴图烘焙（选装 `blender/references/production/workshop/bake.md`）或用途检查（选装 `blender/references/production/workshop/delivery.md`）。远端任务完成、文件可读和目标软件回读分别判定；发现问题不自动重生成。

## 能力选择

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `model.validate` | [模型输入检查](modules/01-input-validation.md) | `multiview=true` |
| `model.views` | [Tripo 标准视图准备](references/generation/prepare-views.md) | — |
| `model.plan` | [生成路线与费用预检](modules/20-3d-generation.md) | — |
| `model.generate` | [Tripo 新建模型](modules/generation/new-task.md) | `input*=text/image/multiview` |
| `model.status` | [查询原任务](modules/generation/tripo.md) | — |
| `model.recover` | [恢复查询与等待](modules/generation/recover.md) | — |
| `model.reconcile` | [缺少原任务 ID 时只读对账](modules/generation/reconcile.md) | — |
| `model.download` | [下载原任务成果](modules/generation/download.md) | — |
| `model.convert` | [Tripo 新建转换任务](modules/generation/convert.md) | — |
| `model.review` | [模型技术验收与来源记录](modules/30-asset-review.md) | `source=tripo/blender` |
<!-- capabilities:end -->

## 按需读取

在本 Skill 根目录使用[共用加载器](../conventions/scripts/runtime/load_capability.py)。仅传能力 ID 和表中选项，不传真实任务 ID、文件、密钥或账户。实际服务操作与资料读取分开。

```text
python -B ../conventions/scripts/runtime/load_capability.py model.status
python -B ../conventions/scripts/runtime/load_capability.py model.recover
python -B ../conventions/scripts/runtime/load_capability.py model.validate model.plan
```

- 已有任务：单次查询用 `model.status`。无 ID 时用 `model.reconcile` 对账，匹配不唯一则停止。等待中断用 `model.recover`，不得将超时视为未提交。
- 下载与转换：原任务成功、目标明确且获准下载时才用 `model.download`。`model.convert` 会新建处理任务，须另核授权与费用。
- 新建模型：先核输入和预算。旧 `3d-generation` 与 `tripo-generation` 只提供规划资料。确认新建后，按输入类型选 `model.generate:input=text`、`input=image` 或 `input=multiview`。
- 多视图：只检查用 `model.validate:multiview=true`。获准制作本地副本后才可用[视图准备工具](scripts/generation/prepare_tripo_views.py)。新制输入图像调用媒体入口（选装 `media-generation/SKILL.md`）。技术检查不自动修复。

### 手动读取

1. 按宿主要求加载入口。核对[公共保护](../conventions/modules/01-guard.md)，再按上表链接选择资料。[能力声明](assets/capabilities.json)生成表格；`*` 为必填，`/` 为任选其一。
2. 检查输入、准备视图、规划及新建前核对[资产输入规约](../asset-contracts/references/production/asset-input-contract.md)。涉及 Tripo 时适用[服务保护](modules/generation/tripo.md)。新建与转换另读[版本参考](references/generation/tripo-cli.md)，不得仅凭示例执行。

## 执行限制

1. 付费提交须经明确授权。结果未知时，应查询原 `task_id`，不得重复提交。
2. 应保留既有 `metadata`、`generator` 和 `owner` 标识，不得重写旧项目记录。
3. 模型打开、材质绑定、打印与拓扑检查、原生加工转交 blender（选装 `blender/SKILL.md`）。技术证据按[工程规约](../conventions/SKILL.md)记录，跨阶段任务返回所属管线（选装 `pipelines/SKILL.md`）。
4. 加载器只提供资料，不读取服务状态或授予权限。查询与恢复可合并；下载、转换、新建、视图准备和技术验收按不同范围分开。跨专业仅规划及输入检查可附加 `media.image.validate`，不附带图像生成。资料缺失、命令参数未核实或授权不足时暂停，不切换到其他付费通道。

标有“选装”的资料按所选任务查阅。对应分支缺少必需能力时暂停该分支，不静默替换方法。
