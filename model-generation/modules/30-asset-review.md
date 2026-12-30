# 模型来源核查与技术交回

按[资产技术检查与结果记录](../../asset-contracts/references/shared/asset-review.md)核实本版实物、实际用途及验收证据。按[拆装动画模型](../../asset-contracts/references/shared/asset-review.md#拆装动画模型)复核活动件和保护区，使用[原有记录字段](../../asset-contracts/references/shared/asset-review.md#模型metadata兼容契约)交回。检查不授权生成、转换、下载、发布或修改工程。

## 来源专项

- 生成模型须区分原始任务、转换任务与后加工版本。使用 Tripo 时按[版本参考](../references/generation/tripo-api.md)核实实际响应。CLI 回执不能替代模型技术检查或视觉验收。
- 明确要求 Blender 来源时，使用 `model.review:source=blender` 加载资产规格。按 Blender 交付检查、交换回读和几何验证核对网格、预算及目标端结果。试动同帧可用 `scene-roots.md` 核对父链归组，贴图与外链按 `scene-dependencies.md` 核实。不具备专项条件时标明未验证，不能以通用检查替代。
- 另需检查图像时使用媒体能力的图像标准和一致性清单。按其字段说明用 `review-log.blank.json` 新建日志，缺该能力时只交回模型范围的结论。

向所属流程交回时按[返回当前调用方](../../asset-contracts/references/shared/asset-review.md#返回当前调用方)限定接收和授权范围。生成与原生加工分别保留证据，只写既有任务或工程记录。
