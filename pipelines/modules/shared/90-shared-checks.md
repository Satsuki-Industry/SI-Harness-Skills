# 短剧与 MV 共用检查流程

适用于[短剧](../video/short-drama.md)与 [MV](../video/music-video.md)。各节点通过后返回所属管线；未通过时按[停止与复验规约](../../../conventions/references/production/shared-video-conditions.md#停止与复验)暂停或返回受影响节点。

- **⑤完成后、⑥及⑦执行前**：调用[提示词与 PRE 门](../../../conventions/references/production/shared-video-conditions.md#提示词与-pre-门) → 通过后进入相应生成节点；未通过则返回⑤或修正上游输入。
- **每张关键帧完成后**：调用[关键帧门](../../../conventions/references/production/shared-video-conditions.md#关键帧门) → 所需关键帧均通过后进入⑦前检查；未通过则返回⑥，提示词问题返回⑤。
- **每段视频完成后**：调用[POST 门](../../../conventions/references/production/shared-video-conditions.md#post-门) → 通过后进入组接；未通过则返回⑦或对应上游节点。
- **组接完成后**：调用[SEQUENCE 门](../../../conventions/references/production/shared-video-conditions.md#sequence-门) → 通过后返回所属管线交付；未通过则返回组接或对应片段。尚未组接时返回所属管线的素材交接分支。
