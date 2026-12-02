---
name: blender
description: 用于 Blender 建模、概念图场景还原与混合资产重建、材质灯光、绑定动画、几何节点、模拟、资产检索，以及视频相机跟踪、世界尺度标定和产品合成。也处理 Blender 环境、无头调用与设置问题。先按任务进入基础、资产制作或跟踪合成模块，只加载相关方法。不负责产品视频、短剧或 MV 的整片策划与阶段推进。
---

# Blender 专业入口

这是一个专业 Skill。基础、资产制作、跟踪合成是内部模块，不是三个独立技能。
本文件及下级模块中的 `modules/`、`references/`、`scripts/`、`assets/` 裸路径均相对本 Skill 根目录；Markdown 链接相对所在文件。

## 1. 先选任务

| 请求 | 加载内容 |
|---|---|
| 环境、版本、无头启动、用户设置、通道、色彩或坐标问题 | [基础模块](modules/00-basics.md)，按其中导航读取相关参考 |
| 建模、参考重建、UV/材质、灯光、绑定、动画、模拟、几何节点、NPR、本地资产库 | [基础模块](modules/00-basics.md) + [资产制作模块](modules/10-production.md)，再选择一个主要领域模块 |
| 视频相机跟踪、解算诊断、地面定向、尺度标定、产品落地或渲染合成 | [基础模块](modules/00-basics.md) + [跟踪合成模块](modules/20-composite.md)，按当前步骤进入方法文件 |
| 已有工程只改辉光／Alpha／字号／视变换／UV／动画；或只读诊断 | 先读[局部任务契约](references/production/router/existing-task-contract.md)，再按相关基础或专业模块执行；不初始化完整制作状态 |
| 只要求某一步，例如仅导出通道、仅标定尺度 | 直接进入对应模块的该步骤，不启动完整制作流程 |

不要因进入本 Skill 就读取全部模块、全部参考库或运行全部脚本。一个任务跨分支时，先完成当前步骤，再加载下一步所需内容。

## 2. 公共约束

- 先按基础模块确认环境；新建场景默认保留用户启动设置。已有工程先检视其用途与现状。
- 保留已接受的场景、相机、产品身份和上游方案；改动范围由当前任务决定。
- 项目目录、命名、版本与证据归 `conventions/modules/20-production-projects.md`。资产制作模块已有的领域状态格式与 override 保留；本次聚合不迁移生产项目。
- 资产制作的路由状态由 [制作模块](modules/10-production.md) 管理；跟踪合成提供测量和证据，整片制作的阶段放行归 `pipelines` 的具体管线。
- `blender-production-router` 等已有 JSON 中的 owner 字符串是兼容保留的内部角色标识，不是要求另找一个顶层 Skill。
- 当前仍按单 Agent 模式执行。模块中的专业角色不自动启用多个 Agent。

## 3. 边界与交接

| 需要解决的问题 | 入口 |
|---|---|
| 产品视频、短剧、MV 的阶段、依赖和交付 | `pipelines` |
| 导演、美术、空间或表演方案 | `film-design` 的对应模块 |
| 图像与视频提示词 | `media-generation/modules/prompting/00-entry.md` |
| Tripo 生成模型或图像资产生产 | `pipelines/references/shared/asset-routing-contract.md` |
| 文件与状态的工程约定 | `conventions/modules/20-production-projects.md` |

## 4. 执行资源

- 基础脚本位于 `scripts/basics/`；设置审计入口为 [audit_blender_settings.py](scripts/basics/audit_blender_settings.py)。
- 制作脚本位于 `scripts/production/`；路由入口为 [route_blender_task.py](scripts/production/router/route_blender_task.py)。局部／诊断模式仅输出计划，不写生产状态；类别与契约检查见[只读实现](scripts/production/router/existing_task.py)，需要机器检查时使用[未确认模板](assets/production/templates/existing_task_contract.template.json)。
- 概念图到混合场景还原见 [工作流](references/production/reference-reconstruction/scene-reconstruction-workflow.md)；[box/归位工具](scripts/production/reference-reconstruction/scene_assembly.py)和[计划模板](assets/production/reference-reconstruction/scene_assembly.plan.template.json)只操作明确登记对象，不代替参考重建门。
- 跟踪合成脚本位于 `scripts/composite/`；自动尝试入口为 [track_autopilot.py](scripts/composite/track_autopilot.py)。先读取模块中的使用条件，不因找到入口就直接运行。

本机环境档案名为 `environment.local.md`，位于 `references/basics/`（可选、本机维护）；发现流程见 [environment.md](references/basics/environment.md)。公共发布不携带本机档案，缺少它时按发现流程建立。
