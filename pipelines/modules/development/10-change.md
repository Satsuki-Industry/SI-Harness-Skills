# 变更与实现

按 [00 主流程](00-development-workflow.md)的调用目的执行对应节点，完成后返回调用处。

- **定位**：按[基线与变更操作规约](../../../conventions/references/development/10-change.md)核对输入、现存改动、运行实例与保护范围。仅需诊断 → 返回事实、假设与未知项；需修改 → 返回基线、风险和恢复点。涉及宿主 → 转[宿主识别](30-host-integration.md)。
- **变更记录**：按[变更记录规约](../../../conventions/references/development/change-protocol.md)检查范围与任务映射。关键选择未确认 → 暂停并请求确认。
- **实施**：按[局部实施规约](../../../conventions/references/development/10-change.md)完成当前任务，交[分层测试](20-testing.md)复验。基线变化或范围冲突 → 保留现状，返回主流程重新核定。
