# 视频管线选择

## 流程摘要

按[任务分流](../../conventions/modules/00-common.md#1-先分任务不自动扩大范围)确定范围 → 核对作品类型 → 按对应规约接入 → 从已确认的节点推进。

## 主流程

- **范围**：仅需单项制作或诊断 → 直接调用对应能力；已结束项目的复盘 → [结项复盘](../../production-projects/modules/shared/80-completed-review.md)；其他只读审阅 → 按委托范围检查后返回。仅跨阶段制作进入以下选择。
- **类型**：新建项目按主要交付目标选择；续作先核对[既有标记与变更范围](../references/production/video-conditions.md#类型与变更)。类型不明且影响流程 → 暂停并澄清。
- **产品介绍、品牌广告或 TVC**：[产品视频接入条件](../references/production/product-video-conditions.md#接入条件)满足 → [产品视频](video/product-video.md)。
- **以角色、对白或连续叙事为主的作品**：[短剧接入条件](../references/production/video-conditions.md#接入条件)满足 → [短剧](video/short-drama.md)。出现商品不构成转入广告流程的条件。
- **以音乐时间轴组织画面的作品**：[MV 接入条件](../references/production/video-conditions.md#接入条件)满足 → [MV](video/music-video.md)。仅使用背景音乐不构成转入 MV 的条件。
- **独立模型、资产组或场景** → 3D 资产管线（选装 `asset-workflows/modules/30-3d-assets.md`）；视频中的资产子任务 → 资产路由（选装 `asset-workflows/references/shared/asset-routing-contract.md`） → 返回原视频节点，沿用主状态。
- **中断与恢复**：接入条件不满足 → 暂停相关节点；切换阶段或会话 → 按[执行交接](../references/production/video-conditions.md#执行交接)保存进度，恢复时重新核对所属管线的接入条件。
