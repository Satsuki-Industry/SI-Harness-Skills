---
name: asset-contracts
description: 跨工具的资产输入、用途、拆装与模型交接判据。
---

# 资产输入与技术判断

## 适用范围

先读[公共保护](../conventions/modules/01-guard.md)，按需查表。指定来源或制作时还须核对应专业及授权，通用技术判断不代替实测。

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `rules.input` | [资产输入与兼容字段](references/production/asset-input-contract.md) | — |
| `rules.asset-analysis` | [资产用途与路线判断](references/shared/asset-analysis.md) | — |
| `rules.asset-review` | [资产通用验收与技术交接](references/shared/asset-review.md) | — |
<!-- capabilities:end -->

[能力声明](assets/capabilities.json) · [加载器](../conventions/scripts/runtime/load_capability.py)预览

```text
python -B ../conventions/scripts/runtime/load_capability.py --plan rules.input
```

## 执行限制

只处理已授权的输入。指定方法缺失或证据不足时暂停相关动作，保留既有成果。工具输出不代替项目验收。
