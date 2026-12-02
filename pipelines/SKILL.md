---
name: pipelines
description: 用于开发、视频及独立3D资产／场景等大型任务的阶段、依赖、验证、交付与恢复。按任务加载开发、视频或3D模块；单项制作直入能力，目录和状态定义找conventions。
---

# 任务管线入口

先加载conventions当前任务所需规约，再选唯一主要交付方向，不把全部工作套同一阶段。

| 目标 | 模块 |
|---|---|
| 开发Skill、插件、脚本或应用 | [开发入口](modules/10-development.md)，再读[统一开发流程](modules/development/00-development-workflow.md) |
| 产品视频／TVC、短剧、MV | [视频管线](modules/20-video.md) |
| 独立模型／资产组／场景 | [3D资产管线](modules/30-3d-assets.md) |
| 已结束项目或只读复盘 | [结项复盘](modules/shared/80-completed-review.md)，不续生产 |
| 镜头队列、连续性和返工范围 | [视频统筹](modules/video/70-shot-coordination.md) |
| 参考资产的方法与原生／生成选择 | [方法选择](references/shared/asset-method-selection.md) |
| 明确资产任务ID与跨能力定位 | [定位契约](references/shared/asset-routing-contract.md) |

视频内3D子任务沿用视频主状态，不创建第二项目状态。用户结项、Agent阶段与人工成果分别说明。
单项Blender、图像、提示词、模型查询直接进入对应能力，不初始化完整管线。
本入口拥有放行和返工顺序，不重写设计意图或替代能力工具；默认单主Agent，必要的子任务／模型在当前流程声明并遵循公共规约，不另建多Agent交接架构。
