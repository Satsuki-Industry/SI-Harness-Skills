# 3D 资产生产管线

## 流程摘要

①需求整合 → ②图像资产制作与③3D资产制作按依赖衔接 → ④部署与验收 → 独立交付或返回所属视频阶段。

按[接入条件](../../conventions/references/production/3d-asset-conditions.md#接入条件)选择起点。归属或必要输入不明时暂停。

- 独立新建 → 调用[需求模板](../assets/video/3d-asset/asset_brief.md.template)、[状态模板](../assets/video/3d-asset/pipeline_state.md.template)与[门状态模板](../assets/video/3d-asset/gates.json.template) → ①。
- 已有项目 → 调用[上下文检查](../scripts/video/inspect_asset_context.py) → 从已核实的断点继续。
- 视频内资产子任务 → 沿用视频主状态 → 进入受托节点。

## 主流程

- **① 需求整合**：调用[资产方法选择](../references/shared/asset-method-selection.md)，继承已确认的[美术方案](../../film-design/modules/20-art-direction.md) → [需求与路线](../../conventions/references/production/3d-asset-conditions.md#阶段依据)明确后进入②；无需图像时直接进入③。关键决定未明确时请用户确认。
- **② 图像资产制作**：复用合格母版，或按需要调用[图像制作](../../media-generation/modules/images/10-image-production.md)、[元素提取](../../media-generation/modules/images/11-element-extraction.md)或[双视图制作](../../media-generation/modules/images/12-dual-view.md) → 图像输入就绪后进入③；方案未选定时暂停，需求冲突时返回①。
- **③ 3D资产制作**：整景调用[场景还原](../../blender/references/production/reference-reconstruction/scene-reconstruction-workflow.md) `blender.reference-reconstruction:mixed=true`；原生加工调用 [Blender](../../blender/SKILL.md)。生成式任务按下列分支处理 → [技术检查](../../model-generation/modules/30-asset-review.md) `model.review` 通过后进入④，未通过则返回受影响的制作步骤。
  - 新建 → [模型规划](../../model-generation/modules/20-3d-generation.md) `model.plan` → 缺图返回②；输入和授权明确后按[模型入口](../../model-generation/SKILL.md)选择 `model.generate`。
  - 原任务 → [查询](../../model-generation/modules/generation/tripo.md) `model.status`；结果不明或等待中断 → [恢复](../../model-generation/modules/generation/recover.md) `model.recover`。无法核实则暂停，不返回新建。
  - 原成果需取回 → [下载](../../model-generation/modules/generation/download.md) `model.download`；另需格式转换且授权明确 → [转换](../../model-generation/modules/generation/convert.md) `model.convert`。单项任务完成后直接返回调用方。
  - Blender 产品分材质前与交接前分别调用[规划与复用验收](../../blender/references/production/workshop/handoff.md) → 未决返回对应部件。
  - ③进入④前按需调用[材质灯光对照](../../blender/references/production/workshop/lookdev.md)、[用途检查](../../blender/references/production/workshop/delivery.md)或[交换回读](../../blender/references/production/workshop/exchange.md) → 差异返回受影响步骤，缺必要证据则暂停。
- **④ 部署与验收**：按[资产验收入口](../references/video/3d-asset/acceptance.md)调用[业务验收规约](../../conventions/references/production/3d-asset-conditions.md#业务验收) → 通过后按[交付规约](../../conventions/references/production/3d-asset-conditions.md#记录与交付)交付，或将结果返回所属视频阶段；未通过则按根因返回①、②或③。超出授权或预算时暂停。
