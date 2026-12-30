# 3D 资产生产管线

## 流程摘要

按[接入条件](../references/production/3d-asset-conditions.md#接入条件)确定起点，按[能力定位](../references/shared/asset-routing-contract.md)选分支。归属、输入或所需专业未就绪时只暂停相关操作。

- 独立新建 → [需求](../assets/video/3d-asset/asset_brief.md.template)、[状态](../assets/video/3d-asset/pipeline_state.md.template)与[门记录](../assets/video/3d-asset/gates.json.template) → ①。
- 已有项目 → [上下文检查](../scripts/video/inspect_asset_context.py) → 从已核实的断点继续。
- 视频内资产 → 沿用视频主状态 → 受托节点。

## 主流程

- **① 需求整合**：按[方法选择](../references/shared/asset-method-selection.md)继承已确认的美术方案，关键决定未明时请用户确认 → [需求与路线](../references/production/3d-asset-conditions.md#阶段依据)明确后进入②，无需图像直达③。
- **② 图像资产制作**：按[输入契约](../../asset-contracts/references/production/asset-input-contract.md)复用合格母版，或调用图像制作、元素提取、双视图制作（选装 `media-generation/SKILL.md`） → 输入就绪进入③。方案未定暂停，需求冲突返回①。
- **③ 3D资产制作**：整景用 `blender.reference-reconstruction:mixed=true`，原生加工按 Blender 入口（选装 `blender/SKILL.md`），生成分支按模型入口（选装 `model-generation/SKILL.md`） → [通用技术检查](../../asset-contracts/references/shared/asset-review.md)及所需专项检查通过进入④，失败返回受影响步骤。
  - 新建 → `model.plan` → 缺图返回②，输入与授权明确后选 `model.generate`。
  - 原任务 → `model.status`，结果不明或等待中断用 `model.recover`。无法核实则暂停，不返回新建。
  - 取回成果 → `model.download`。另需转换且已授权才用 `model.convert`。单项完成即返回调用方。
  - 生成来源专项 → `model.review`，缺记录返回来源核对。
  - Blender 产品分材质前与交接前分别调用规划与复用验收（选装 `blender/references/production/workshop/handoff.md`） → 未决返回对应部件。
  - 进入④前按需调用材质灯光对照（选装 `blender/references/production/workshop/lookdev.md`）、用途检查（选装 `blender/references/production/workshop/delivery.md`）或交换回读（选装 `blender/references/production/workshop/exchange.md`） → 缺必要证据则暂停。
- **④ 部署与验收**：按[验收入口](../references/video/3d-asset/acceptance.md)调用[业务验收](../references/production/3d-asset-conditions.md#业务验收) → 通过后按[交付规约](../references/production/3d-asset-conditions.md#记录与交付)交付或返回所属视频阶段。失败按根因返回①、②或③。超出授权或预算时暂停。
