# MV 与音乐视频管线（试行）

## 流程摘要

①音乐需求 → ②段落设计 → ③视觉资产 → ④节拍与镜头 → ⑤提示词 → ⑥关键帧 → ⑦视频与音乐组接。

按[接入条件](../../../conventions/references/production/video-conditions.md#接入条件)核对 [MV 状态模板](../../assets/video/music-video/pipeline_state.md.template)及授权范围，从①或有效断点开始。各节点执行[MV 判据](../../../conventions/references/production/video-conditions.md#mv-判据)；生成与组接调用[共用检查](../shared/90-shared-checks.md)。不通过时返回受影响节点，达到[停止条件](../../../conventions/references/production/shared-video-conditions.md#停止与复验)时暂停。

## 主流程

- **① 音乐与制作需求**：依据[项目定义](../../../conventions/assets/production/templates/project_spec.md.template)核对音乐文件与制作目标 → 确认音乐版本、使用区间及交付范围 → ②。
- **② 段落与视听设计**：调用[导演设计](../../../film-design/modules/10-directing.md) `film.directing` 与[电影风格](../../../film-design/modules/50-cinematic-style.md) `film.cinematic-style` → 段落时间与视听方案获确认 → ③。
- **③ 视觉资产锁定**：调用[影视美术](../../../film-design/modules/20-art-direction.md)；需要三维资产或程序化视觉时调用 [Blender 制作](../../../blender/modules/10-production.md) → 视觉母版获确认 → ④。
- **④ 节拍与镜头设计**：按音乐时间轴调用[分镜设计](../../../film-design/modules/10-directing.md) `film.directing:mode=shots`，涉及表演时调用[表演设计](../../../film-design/modules/40-performance.md) `film.performance` → [镜头统筹](70-shot-coordination.md)确认时间映射与镜头依赖 → ⑤；音乐版本或剪辑区间变更 → 返回①，复核②与④。
- **⑤ 提示词编译**：按已确认分镜分别调用[关键帧编译](../../../media-generation/modules/prompting/00-entry.md) `media.image.prompt:target=keyframe`、[视频与音频适配](../../../media-generation/modules/prompting/21-audio.md) `media.video.prompt:audio=true`。单项交稿返回⑤；合并交接 → [提示词与 PRE 门](../../../conventions/references/production/shared-video-conditions.md#提示词与-pre-门)通过 → ⑥；时间映射冲突 → 返回④。
- **⑥ 关键帧生成**：调用[图像制作](../../../media-generation/modules/images/10-image-production.md) `media.image.generate` → 逐张通过[关键帧门](../../../conventions/references/production/shared-video-conditions.md#关键帧门) → ⑦；未通过 → 修正相关镜头或返回⑤。
- **⑦ 视频与音乐组接**：以已确认的关键帧与锁定音乐复核 `media.video.prompt` 的稿件；连续镜段调用[续接方法](../../../media-generation/modules/prompting/22-continuity.md) → 复核[生成条件](../../../conventions/references/production/shared-video-conditions.md#提示词与-pre-门) → 调用获准的视频生成通道，需要合成时调用 [Blender 合成](../../../blender/modules/20-composite.md) → 逐段通过 [POST 门](../../../conventions/references/production/shared-video-conditions.md#post-门)。

## 交付分支

- 已约定交付素材 → 交付已验片段与时间表。要求成片且工具可用 → 按实际音乐时间轴剪辑、同步与混音 → [SEQUENCE 门](../../../conventions/references/production/shared-video-conditions.md#sequence-门)放行 → 交付。
- 剪辑、同步或混音未完成 → 仅交接实际产出的素材与时间表，注明剩余工作，不认定为成片。
