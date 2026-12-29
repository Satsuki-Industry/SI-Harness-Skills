# 产品视频管线

## 流程摘要

①需求 → ②设计 → ③母版 → ④分镜 → ⑤提示词 → ⑥关键帧 → ⑦视频与交付。

按[接入规约](../../../conventions/references/production/product-video-conditions.md#接入条件)确认后，从①或有效断点开始。未通过检查时，返回受影响节点或按[停止与复验规定](../../../conventions/references/production/product-video-conditions.md#停止与复验)暂停。

## 主流程

- **① 需求梳理**：[需求模板](../../../conventions/assets/production/templates/brief.md.template)；需广告策略时调用 [TVC](../../../film-design/modules/60-commercial.md) `film.commercial:brief=true` → 共同规格明确目标与保真要求 → ②。
- **② 视频设计**：调用[电影风格](../../../film-design/modules/50-cinematic-style.md)，核对路线、资产与成本 → [方向门](../../../conventions/references/production/product-video-conditions.md#方向门)通过 → 以[设计契约](../../assets/video/product-video/templates/design_spec.md.template)确定画幅、风格、保真要求和路线 → ③。
- **③ 产品资产锁定**：调用[影视美术](../../../film-design/modules/20-art-direction.md)；需要模型时调用[资产路由](../../references/shared/asset-routing-contract.md)，按[资产验收](../30-3d-assets.md#主流程) `flow.asset:stage=4` 接收结果 → 母版可用且路线复核通过 → ④；资产缺陷返回对应制作步骤，路线不成立返回②。
- **④ 镜头设计**：调用[导演与分镜](../../../film-design/modules/10-directing.md) `film.directing:mode=shots`，按需调用[镜头统筹](70-shot-coordination.md) → 提交注明镜号、轴线、时长与首尾态的分镜脚本；B 镜另注明产品插入位置和可跟踪的运镜 → ⑤。
- **⑤ 分镜提示词**：调用[提示词编译](../../../media-generation/modules/prompting/00-entry.md) `media.image.prompt:target=keyframe`。需提前编写视频稿时调用 `media.video.prompt`；单项交稿返回原节点 → [提示词门](../../../conventions/references/production/product-video-conditions.md#提示词门)与 [PRE 门](../../../conventions/references/production/product-video-conditions.md#pre-门)通过 → ⑥。
- **⑥ 分镜图生成**：调用[图像制作](../../../media-generation/modules/images/10-image-production.md) `media.image.generate`，A 镜包含产品，B 镜场景板不含产品且光照连续 → 逐张通过[关键帧门](../../../conventions/references/production/product-video-conditions.md#关键帧门) → ⑦；未通过 → 修正相关镜头或返回⑤。
- **⑦ 视频生成**：依据已确认的关键帧与实际参考调用[视频提示词编译](../../../media-generation/modules/prompting/00-entry.md) `media.video.prompt`，连续镜头调用[续接方法](../../../media-generation/modules/prompting/22-continuity.md) → [提示词门](../../../conventions/references/production/product-video-conditions.md#提示词门)通过 → 按路线调用获准的视频生成通道。

## ⑦的路线分支

- **A 全 AI**：生成方式满足保真要求 → 直接生成含产品的片段 → 逐段通过 [POST 门](../../../conventions/references/production/product-video-conditions.md#post-门)。
- **B 3D 合成**：生成空场景片段 → 按需调用[跟踪](../../../blender/SKILL.md) `blender.tracking` 与 [Blender 合成](../../../blender/modules/20-composite.md) `blender.composite` → [合成门](../../../conventions/references/production/product-video-conditions.md#合成门)通过 → 逐段通过 [POST 门](../../../conventions/references/production/product-video-conditions.md#post-门)。
- **混合**：各镜头分别执行 A 或 B 路线 → [身份并排比对](../../../conventions/references/production/product-video-conditions.md#post-门)通过 → 进入剪辑。
- **汇合**：已验片段 → 粗剪 → [SEQUENCE 门](../../../conventions/references/production/product-video-conditions.md#sequence-门)放行 → 交付；无有效剪辑通道 → 交付已验片段及剪辑交接资料，不认定为成片。
