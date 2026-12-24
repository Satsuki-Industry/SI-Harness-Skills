# 镜头统筹

## 流程摘要

确认版本 → 核对依赖与连续性 → 排定队列并交接 → 返回调用节点。仅受托核查时，提交核查结果即结束；不得据此启动生成或整片制作。

## 主流程

- **确认版本**：调用 `film.coordination`，依据已批准的稿件、导演方案与美术成果编制[场次生产卡](../../../film-design/references/directing/video-shot-coordination.md#场次生产卡) → 核对镜号与版本；批准范围冲突 → 暂停相关镜头并请求确认。
- **核对依赖**：依据[镜头交接卡](../../../film-design/references/directing/video-shot-coordination.md#镜头交接卡)核对[统筹与返工条件](../../../conventions/references/production/video-conditions.md#统筹与返工) → 依赖齐备后检查连续性；缺项 → 返回对应设计或资产节点。
- **可选预演**：导演指定且获准试拍 → 按 [Blender 场景设计](../../../blender/modules/production/01-scene-design.md)调用[三维预演](../../../blender/references/production/workshop/previs.md) → 争议返回导演或空间设计，确认后回本节点检查连续性；仅审稿或无需试拍则跳过。
- **检查连续性**：对照[原故事事实与可见证据](../../../film-design/assets/directing/shot-plan-template.md)核对交接结果，不把计划尾态写成已观察结果 → 一致时排期；覆盖缺口或无因重置 → 转入问题处理。
- **排期与交接**：按[连续性与队列](../../../film-design/references/directing/video-shot-coordination.md#连续性与队列)组织任务 → 将交接卡、队列及待补项返回所属流程；需要连续运动且首尾帧获批 → 由[提示词编译](../../../media-generation/modules/prompting/00-entry.md)调用[首尾帧方法](../../../media-generation/modules/prompting/20-first-last-frame.md)。

## 问题处理

- 按[连续性问题单与返工范围](../../../film-design/references/directing/video-shot-coordination.md#连续性问题单与返工范围)定位原因 → 戏剧动作、覆盖或轴线问题返回[导演与分镜](../../../film-design/modules/10-directing.md)；身份或材质问题返回[影视美术](../../../film-design/modules/20-art-direction.md)；光色或表演问题分别返回[电影风格](../../../film-design/modules/50-cinematic-style.md)或[表演设计](../../../film-design/modules/40-performance.md)。
- 生成、声音或剪辑问题 → 返回所属制作节点；需改变已确认方案 → 暂停并提交用户决定。修正后仅复核受影响镜头及其依赖，按原流程返回。
