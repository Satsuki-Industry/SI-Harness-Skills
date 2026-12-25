# 场景对账与视觉批准

[Router 工具](../../../scripts/production/router/scene_progress.py)只为参考锁定重建提供四个视觉边界的批准动作。它不选择采用版，不补历史签，不代替[制作协议](../router/production-protocol.md)的逐阶段技术检查，也不改所属管线、参考门或工程。诊断和旧工程恢复仅用 `review`。以下从 Blender Skill 根运行，所有相对路径均按调用时工作目录解析。使用独立 Python 3.10+，不在 Blender 内执行。

## 先只读对账

`review(data)` 或 `python -B scripts/production/router/scene_progress.py review request.json`。在原主状态中核对当前子任务采用项，摘录唯一包含工程名的原文为 `pipeline_anchor`；另据主状态及决策填写对应的 `modeling_stage`，不得从 Router 自动抄入。示例为离线合成数据，实际摘要从已核实的冻结凭据取值，不能在发现差异后刷新期望值消除告警。

```json
{
  "artifact_dir": "Task/01_analysis",
  "pipeline_state": "Project/pipeline_state.md",
  "pipeline_anchor": "Task: Entry V8.blend (blockout)",
  "modeling_stage": "blockout",
  "adopted_blend": "Task/02_blockout/Entry V8.blend",
  "blend_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "reference": "Task/06_assets/target.png",
  "reference_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
}
```

`pipeline_anchor` 须为唯一的单行原文摘录，含完整文件名。对账检查其所在原行，不能用短摘录截去文件名前缀或备份后缀。采用项可独占一行、使用 `Task:`、`采用版：` 等明确标签或写成 `| 采用版 | 文件名 |`，可加成对的引号或反引号及示例中的阶段后缀。裸文件名须完全一致；写明路径时按调用目录做路径比对，不打开摘录中的路径。历史或未知标签、同一行多个候选、边界不明或版本不符，均须复核。

对账只读磁盘，核主状态原文、候选及主参考字节、观察记录、Router 所有权及阶段对应。不会从自由文本推断业务批准、区分未写路径的同名文件、判断 GUI 未保存改动或分析图像。`PASS` 仅表示本次对账未发现冲突；`REVIEW_REQUIRED` 先核对来源、作用域和变更；`FAIL` 处理错误或阻塞。历史记录缺少来源摘要时回到人工核对，不改旧工程。两种非通过结果 CLI 均非零退出。

## 技术通过后才请求批准

|原 modeling_stage|Router visual_gate|参考证据|唯一目标|
|---|---|---|---|
|blockout|blockout|R1|topology_construction|
|transition_forms|primary_surface|R2|functional_parts|
|systems|systems|R2，且有仿真或程序化实测|surfacing|
|final|final|R4|原阶段的 gate_status 改为 passed，不自动发布|

- 仅对有可见系统的第三行另填 `visible_systems: true`。纯绑定、无可见系统、非视觉技术边等不适用，按原协议处理。不得为调用工具伪造可见系统、切换阶段或解除中断锁。
- 参考门须已由技术证据支持为 `passed`，Router 单独为 `waiting_for_user`，无独立禁改、回滚或修复阻塞。参考门仍等确认、证据不全或工程状态落后时停止，不把历史 `waiting_for_user` 改成通过。需已应用白模评分、正式分析、主件及对应评分、正确阶段的几何原始报告（含 production_stage、网格记录、无未测、无手工覆盖），无修改后的旧报告。新参考契约还核对内联 `scene_review.candidate` 的工程路径和摘要。关卡检查及白模评分中的 evidence 须列真实文件路径。
- `prepare` 复验当前公开契约、累计参考检查和临时目录内的下一阶段契约，无生产写入；`advance` 独立重算，唯一写入目标是 Router 状态。运行前先核实证据与实际工程的归属，保存独立检查点，保证单写者。工具不能鉴证原始报告是否由该工程产生，亦不能证明用户身份或授权。

```text
python -B scripts/production/router/scene_progress.py prepare request.json
python -B scripts/production/router/scene_progress.py advance request.json --approval approval.json --confirm-user-approval
```

两个命令不得串联。`prepare` 成功后展示本次视觉证据、范围及返回的 `challenge`；只有用户明确同意且本人完整回复该挑战串时，才可取可信对话原始消息的 `role`（须为 `user`）、非空 `message_id`、`content`（逐字匹配，含起止阶段及摘要）作为批准 JSON，并经授权单独执行第二条。不可由 Agent 拼接批准、用模糊答复代签或根据工程版本推定。挑战用于核对内容而非数字签名。输入变更须重验并另获批准。

批准记录和新阶段同存一份 `stage_state.json`，独占创建同目录 `.scene-progress.pending`，写完复核输入后原子替换。中断时先只读核实状态内的消息 ID、检查点和候选，残留 pending 阻止继续；不得直接将其改名顶替正式状态或盲重试。恢复或清理须另获授权。成功后由主管线按实际进度单独登记，再对账；不绕过后续审批。
