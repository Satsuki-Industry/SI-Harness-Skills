# 短剧与 MV 的影视生成检查

产品广告的门禁仍由产品视频模块定义。本文件供短剧/MV 共用，不引入产品保真或广告卖点要求。
检查内容的唯一来源是 `film-design/assets/directing/qc-checklist.md`、其关键帧模板，以及相关表演/空间/声音专业规则；记录格式遵循 `conventions/modules/20-production-projects.md`。

| 时点 | 放行条件 | 记录 |
|---|---|---|
| ⑤ 完成后、⑥⑦ 执行前 | 提示词推演已完成，`reasoning_gate.status == passed`；PRE ≥80/100 且无 blocker | `00_SPEC/gates.json` + `03_QC/Doc/gate_pre_V<N>.md` |
| 每张关键帧后 | 关键帧模板的适用检查全过；身份、空间、文字与表演无关键漂移 | `03_QC/Doc/gate_keyframe_<镜号>_V<N>.md` |
| 每段视频后 | POST ≥80/100 且无 blocker；按项目检查声音口型和实际起终态 | `03_QC/Doc/gate_clip_<镜号>_V<N>.md` |
| 完成组接后 | SEQUENCE ≥85/100 且无 blocker；短剧查叙事/表演连续性，MV 查音乐时间与节奏 | `03_QC/Doc/gate_sequence_V<N>.md` |

把适用项、证据、未通过原因写进门记录，汇总到 `03_QC/Doc/scorecard_index.md`。非适用项说明原因，不虚构满分。
同一镜同一门连续三次不过，停止同类生成重试，记录失败归因并提出改方向或拆镜的选择；已有授权不扩展为无限付费重试。
`validate_state.py` 检查记录和产物一致性，不替代视觉判门，也不单独构成执行生成的授权。
