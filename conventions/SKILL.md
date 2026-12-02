---
name: conventions
description: 用于跨专业工作的基线、授权、目录、命名、状态、证据及恢复规约；非开发项目共享资产置根、HUMAN/AGENT分区和ASCII路径，开发项目保留原布局。流程推进找pipelines，专业制作找对应能力。
---

# 工程规约入口

先按任务选择模块，不加载全部领域。公共约定见[公共规约](modules/00-common.md)。

| 任务 | 方法 |
|---|---|
| 影视／3D项目共享事实、发布成果与工作区 | [制作工程规约](modules/20-production-projects.md)及[新项目导航模板](assets/production/templates/project_readme.md.template) |
| 只列人工或共享内容，不审核整树台账 | [只读索引](scripts/production/workspace_scope.py)，`--kind shared/docs/deliverables`分别列共享资产／文档／发布区 |
| 校验Agent受管内容与台账 | [状态校验](scripts/production/validate_state.py) |
| 过程工程回滚保留、结项后存储清理 | [保留规则](references/production/engineering-retention.md)及[只读候选规划器](scripts/production/plan_retention.py)，不自动删除 |
| 资产输入类别、兼容字段与必要证据 | [公共输入契约](references/production/asset-input-contract.md) |
| 软件工作区、记录、Git与部署保护边界 | [软件项目规约](modules/30-software-projects.md)；开发推进进入pipelines |

仅审查Agent受托范围；人工原件默认只读，索引不是人工生产台账。旧单根项目不自动搬迁。
阶段放行归pipelines，专业方法归对应能力；本入口不判断成片审美或自动推进项目。
