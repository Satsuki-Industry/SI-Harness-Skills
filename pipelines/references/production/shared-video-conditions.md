# 短剧与 MV 共用质检规约

仅适用于短剧与 MV，不附加广告卖点或产品保真要求。产品广告适用[产品视频规约](product-video-conditions.md)。评分方法见影视质检清单（选装 `film-design/assets/directing/qc-checklist.md`）；记录格式与证据落位遵循[制作工程规约](../../../production-projects/modules/20-production-projects.md)。

## 提示词与 PRE 门

按提示词编译方法（选装 `media-generation/modules/prompting/00-entry.md`）完成推演，`reasoning_gate.status == passed`，PRE ≥80/100 且无 blocker。⑤完成后及⑥、⑦执行前核实实际输入与授权。记录于 `00_SPEC/gates.json` 与 `03_QC/Doc/gate_pre_V<N>.md`。

## 关键帧门

逐张核实关键帧模板（选装 `film-design/assets/directing/keyframe-prompt-template.md`）的适用项，须全部通过。身份、空间（选装 `film-design/modules/30-spatial-layout.md`）、文字和表演（选装 `film-design/modules/40-performance.md`）不得出现关键漂移。记录于 `03_QC/Doc/gate_keyframe_<镜号>_V<N>.md`。

## POST 门

逐段核对实际起终态，按项目要求检查声音及口型；使用 Seedance 时参照声音与口型方法（选装 `media-generation/modules/prompting/21-audio.md`）。POST ≥80/100 且无 blocker。记录于 `03_QC/Doc/gate_clip_<镜号>_V<N>.md`。

## SEQUENCE 门

按实际组接结果复核，短剧检查叙事与表演连续性，MV 检查音乐时间与节奏。SEQUENCE ≥85/100 且无 blocker。记录于 `03_QC/Doc/gate_sequence_V<N>.md`。

## 停止与复验

各门记录适用项、实际证据和未通过原因，汇总至 `03_QC/Doc/scorecard_index.md`。不适用项注明原因，不计为满分。[状态校验](../../../production-projects/scripts/production/validate_state.py)仅核对记录与产物一致性，不替代视觉判定或生成授权。

同一镜同一门连续三次未通过，停止同类生成重试，记录失败归因并请用户决定调整方向或拆镜。门检失败、输入修正与实际提交分别计数；三次门检不是付费授权。既有授权不得扩展为无限重试，各项限制先触发者先停。仅复验受影响的步骤。
