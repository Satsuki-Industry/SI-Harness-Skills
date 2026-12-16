# 单图生成模型

仅在[新建条件](../../modules/generation/new-task.md)和上传、付费授权均满足后适用。核实主体、边界、视角及不可见区域的推断范围。已有合格单图时不强制补制双视图。

```text
tripo --json --no-open generate image-to-model <合格单图> --model tripo-v3.1 --no-wait --out <新任务输出根>
```
