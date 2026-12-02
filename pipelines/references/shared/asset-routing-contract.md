# 跨能力资产定位契约

本页只定位当前专业方法，不制作资产、不创建项目或拥有另一个任务状态。

| 请求 | 当前入口 |
|---|---|
| 参考职责、原生／生成选择、复杂场景依赖 | [方法选择](asset-method-selection.md) |
| 输入类别、兼容字段和基本证据 | conventions的asset-input-contract；实际检查按当前能力 |
| 图像、提取、正侧视图、修复或图像／视频提示词 | media-generation |
| Tripo等生成模型、原任务查询／恢复、技术来源记录 | model-generation |
| 原生建模、UV、材质、动画、渲染和DCC检查 | blender |
| 需要创作／修改影视设计 | film-design |

已有设计／人工资产直接复用，独立单项沿用用户指定目录。原object_id/task_id/schema/owner保留；[原任务ID表](../../assets/shared/asset-task-routes.json)的执行路径用[显式任务定位器](../../scripts/shared/resolve_asset_route.py)，不按旧角色名猜新任务。费用和累计重试由执行能力的唯一规则维护，切模块不清零；API成功不代替身份、视觉或业务验收。图像输出契约在media-generation，模型metadata与检查在model-generation，主阶段只由pipelines决定。
