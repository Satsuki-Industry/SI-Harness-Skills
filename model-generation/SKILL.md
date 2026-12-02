---
name: model-generation
description: 用于文本、单图、多视图生成3D模型，Tripo官方CLI适配、原任务恢复、下载与模型技术记录。按实际输入选择，不默认付费提交；原生建模加工找blender，完整资产推进找pipelines。
---

# 生成式3D制作

| 当前任务 | 方法 |
|---|---|
| 输入类别与当前模型服务的参数边界 | [输入检查](modules/01-input-validation.md) |
| 文本／图像／多视图生成模型 | [模型生成](modules/20-3d-generation.md) |
| 指定Tripo、查询task_id、下载或转换 | [官方CLI适配](modules/generation/tripo.md)及[CLI参考](references/generation/tripo-cli.md) |
| 准备已确认的front与side输入 | [标准视图准备](scripts/generation/prepare_tripo_views.py) |
| 资产技术证据和来源／metadata | [模型检查](modules/30-asset-review.md) |

图片准备复用media-generation，跨能力选择见pipelines共享参考；不重复维护图像算法或另外创建主管。
付费提交须明确授权，未知结果先查原task_id；保持既有metadata／generator／owner标识，不重写旧项目。
实际打开、材质绑定、打印／拓扑或原生加工进入blender；管线放行归pipelines，记录格式归conventions。
