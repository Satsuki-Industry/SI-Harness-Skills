# 资产任务分流

本节点用于 `asset-planning`。单项分析返回建议后结束，不启动制作或写入项目状态。

1. **确认任务**：制作方式已指定时，直接调用[对应能力](asset-routing-contract.md)。需要判断参考用途或选择制作方式时，调用[资产技术分析](../../../blender/references/production/reference-reconstruction/asset-analysis.md)。
2. **按结果分支**：缺少必要输入时，调用[资产输入检查](../../../conventions/references/production/asset-input-contract.md)并返回缺项；需要新设计时，调用[影视美术](../../../film-design/modules/20-art-direction.md)。未获授权不得启动生成。
3. **返回路线**：原生加工指向 [Blender 制作](../../../blender/modules/10-production.md)，生成式建模指向[模型生成](../../../model-generation/modules/20-3d-generation.md)，无需制作的对象返回排除结论。跨阶段任务将建议返回 [3D 资产流程](../../modules/30-3d-assets.md)或所属视频节点。
