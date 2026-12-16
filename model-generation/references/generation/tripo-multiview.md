# 多视图生成模型

仅在[新建条件](../../modules/generation/new-task.md)和上传、付费授权均满足后适用。须按[视图规则](tripo-views.md)确认身份、比例、正面与物体侧别。下例只适用于已批准正面与右侧且要求贴图和 PBR 的情况，不得将左侧标记为右侧。

```text
tripo --json --no-open generate multiview-to-model <CLI输入目录/front.png> <CLI输入目录/right.png> --model tripo-v3.1 --param texture=true --param pbr=true --no-wait --out <新任务输出根>
```
