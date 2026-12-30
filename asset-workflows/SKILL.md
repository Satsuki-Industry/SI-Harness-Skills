---
name: asset-workflows
description: 编排独立三维资产与场景生产。视频中的资产沿用原主状态。
---

# 资产生产流程

## 适用范围

按[公共约定](../conventions/modules/00-common.md)分流，每批只选一个节点。先选 stage=admit，工程写入前核 [制作工程规约](../production-projects/modules/20-production-projects.md)。[任务定位](references/shared/asset-routing-contract.md)只查方法。未装所选专业或证据不足，暂停相应分支，不改用其他路线。

- 3D ②：默认图像制作。仅检查输入用 `validate`，元素提取用 `extract`，双视图用 `dual-view`，已有拼图切分用 `split`。
- 3D ③：默认仅定位路线，原生制作选 `blender`，生成规划选 `plan`。原任务单查用 `status`，缺 ID 只读核对用 `reconcile`，恢复等待用 `recover`。另获授权后分别选 `download` 或 `convert`；技术检查用 `review`。新建模型另按选装的 model-generation 入口核实输入和费用。

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `rules.asset` | [3D 资产接入与验收](references/production/3d-asset-conditions.md) | — |
| `flow.plan` | [资产路线分析](references/shared/asset-method-selection.md) | — |
| `flow.asset` | [3D 资产与场景](modules/30-3d-assets.md) | `stage=admit/1/2/3/4`；`branch=validate/extract/dual-view/split/blender/plan/recover/status/reconcile/download/convert/review` |
<!-- capabilities:end -->

[能力声明](assets/capabilities.json) · [加载器](../conventions/scripts/runtime/load_capability.py)预览

```text
python -B ../conventions/scripts/runtime/load_capability.py --plan flow.plan
```

## 执行限制

只处理已授权的输入。指定方法缺失或证据不足时暂停相关动作，保留既有成果。工具输出不代替项目验收。

标有“选装”的资料按所选任务查阅。对应分支缺少必需能力时暂停该分支，不静默替换方法。
