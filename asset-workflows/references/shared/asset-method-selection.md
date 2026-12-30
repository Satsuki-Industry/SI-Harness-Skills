# 资产任务分流

`asset-planning` 与 `flow.plan` 只返回建议，不启动制作或更新工程。先判断用户指定的范围，再核对对应能力是否可用。缺少某项专业能力时，暂停该项执行，仍可给出路线和缺口。

1. 制作方式已指定时，按[任务定位](asset-routing-contract.md)返回对应能力。需要判断参考用途或选择制作方式时，调用[资产技术分析](../../../asset-contracts/references/shared/asset-analysis.md)。
2. 缺少必要输入时，调用[资产输入检查](../../../asset-contracts/references/production/asset-input-contract.md)并返回缺项。需要新设计时选用 `film.art-direction`，未获授权不得启动生成。
3. 原生加工指向 `blender.production-router`，生成式建模指向 `model.plan`，无需制作的对象返回排除结论。跨阶段任务将建议返回 [3D 资产流程](../../modules/30-3d-assets.md)或所属视频节点。
