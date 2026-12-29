# 已结束项目的只读复盘

## 流程摘要

确认[只读边界](../../../conventions/references/production/review-conditions.md#只读边界)后分流，复盘不进入生产流程。

- 仅获准回答或读取范围不足以完整检查 → 按[报告规约](../../../conventions/references/production/review-conditions.md#报告与后续)核对已有记录，返回结论并结束。
- 完整检查与项目外报告均获准 → 已指定位置时进入下列复盘流程，否则先核对输出位置。

## 复盘流程

1. **核查记录**：按[检查规约](../../../conventions/references/production/review-conditions.md#执行与解释)调用[只读检查](../../scripts/video/inspect_completed_project.py) → 执行失败时停止并报告原因；执行成功后核对实际成果，保留历史问题。
2. **复核工程**：需要工程证据时，按适用范围对副本调用 [Blender 制作检查](../../../blender/modules/10-production.md)或[跟踪合成检查](../../../blender/modules/20-composite.md)，两项可并用 → 将结果及未验证项返回报告。无需工程复核时直接汇总。
3. **汇总与结束**：需要存储复核时调用[只读保留规划](../../../conventions/references/production/engineering-retention.md) → 按[报告规约](../../../conventions/references/production/review-conditions.md#报告与后续)提交项目外报告并结束。补登记、续作或清理仅在另获授权后转入独立任务。
