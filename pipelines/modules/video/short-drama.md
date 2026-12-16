# 短剧与剧情片段管线（试行）

## 流程摘要

①剧本需求 → ②导演与声音 → ③角色场景 → ④分镜与表演 → ⑤提示词 → ⑥关键帧 → ⑦视频、声音与组接。

按[接入条件](../../../conventions/references/production/video-conditions.md#接入条件)核对[短剧状态模板](../../assets/video/short-drama/pipeline_state.md.template)及授权范围，从①或有效断点开始。各节点执行[短剧判据](../../../conventions/references/production/video-conditions.md#短剧判据)；生成与组接调用[共用检查](../shared/90-shared-checks.md)。不通过时返回受影响节点，达到[停止条件](../../../conventions/references/production/shared-video-conditions.md#停止与复验)时暂停。

## 主流程

- **① 剧本与制作需求**：依据[项目定义](../../../conventions/assets/production/templates/project_spec.md.template)核对剧本、梗概或口述需求 → 确认叙事与交付范围 → ②。
- **② 导演与声音方案**：调用[导演设计](../../../film-design/modules/10-directing.md) `film.directing:mode=sound` → 导演与声音方案获确认 → ③；叙事范围变更 → 返回①。
- **③ 角色场景资产**：调用[影视美术](../../../film-design/modules/20-art-direction.md) `film.art-direction` 和[空间布局](../../../film-design/modules/30-spatial-layout.md) `film.spatial-layout`；需补制资产时调用[资产路由](../../references/shared/asset-routing-contract.md) → 母版获确认 → ④。
- **④ 分镜与表演设计**：调用[分镜设计](../../../film-design/modules/10-directing.md) `film.directing:mode=shots`，重点表演镜头调用[表演设计](../../../film-design/modules/40-performance.md) `film.performance` → [镜头统筹](70-shot-coordination.md)确认分镜依赖 → ⑤；缺少母版 → 返回③。
- **⑤ 提示词编译**：按已确认分镜与资产分别调用[关键帧编译](../../../media-generation/modules/prompting/00-entry.md) `media.image.prompt:target=keyframe`、[视频与口型](../../../media-generation/modules/prompting/21-audio.md) `media.video.prompt:audio=true`。单项交稿返回⑤；合并交接 → [提示词与 PRE 门](../../../conventions/references/production/shared-video-conditions.md#提示词与-pre-门)通过 → ⑥；分镜冲突 → 返回④。
- **⑥ 关键帧生成**：调用[图像制作](../../../media-generation/modules/images/10-image-production.md) `media.image.generate` → 逐张通过[关键帧门](../../../conventions/references/production/shared-video-conditions.md#关键帧门) → ⑦；未通过 → 修正相关镜头或返回⑤。
- **⑦ 视频声音与组接**：以已确认的关键帧与声音方案复核 `media.video.prompt` 的稿件；连续动作调用[续接方法](../../../media-generation/modules/prompting/22-continuity.md) → 复核[生成条件](../../../conventions/references/production/shared-video-conditions.md#提示词与-pre-门) → 调用获准的视频生成通道，需要合成时调用 [Blender 合成](../../../blender/modules/20-composite.md) → 逐段通过 [POST 门](../../../conventions/references/production/shared-video-conditions.md#post-门)；对白或动作冲突 → 返回[镜头统筹](70-shot-coordination.md)定位返工范围。

## 交付分支

- 已约定交付素材 → 交付已验片段。要求成片且剪辑通道可用 → 组接画面与声音 → [SEQUENCE 门](../../../conventions/references/production/shared-video-conditions.md#sequence-门)放行 → 交付。
- 无有效剪辑通道 → 交付已确认素材与剪辑交接包，注明尚未成片。
