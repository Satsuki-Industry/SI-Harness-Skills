---
name: blender
description: 用于 Blender 环境配置、建模、概念图场景还原、混合资产重建、材质灯光、绑定动画、几何节点、模拟、资产检索、相机跟踪、尺度标定和产品合成。支持既有工程的局部修改与只读诊断。
---

# Blender 专业能力

## 适用范围

先区分已有工程、制作任务和跟踪合成。仅获取当前任务所需的方法，不因读取资料启动 Blender 或写入工程。资源路径以本 Skill 为基准，Markdown 链接以所在文件为基准。

## 任务直达

已加载本入口且具备 Python 3.10+ 时，可从本 Skill 根目录直接调用[共用只读加载器](../conventions/scripts/runtime/load_capability.py)，无需先查询目录。宿主要求加载的 Skill 不得省略。工具不可用时先核对[公共保护](../conventions/modules/01-guard.md)，再按下表链接手动读取相同的必要约束与方法。

```text
python -B ../conventions/scripts/runtime/load_capability.py "blender.local:mode=diagnose,kind=compositing"
python -B ../conventions/scripts/runtime/load_capability.py "blender.local:mode=local-edit,kind=material" blender.surface:topic=metal
python -B ../conventions/scripts/runtime/load_capability.py blender.tracking:step=solve
```

1. **已有工程**：只读检查用 `diagnose`，局部修改用 `local-edit`。先读取局部契约、[公共约定](../conventions/modules/00-common.md)、基础及所选专业方法。诊断只检查并报告；改为实施时须重新核对授权、基线及适用契约。仅改辉光或 Alpha 选 `kind=compositing`，不调用相机跟踪。曝光和灯光无对应机器类别，应按局部契约另定范围，不得套用视图变换或转为重建。
2. **制作任务**：按实际路由选择领域，未定时先用 `blender.production-router`。手动读取时先确认基础及制作约束。建模前须读拓扑契约；节点编辑、资产检索及专业检查按对应方法补齐。`blender.surface` 和 `blender.protocol` 仅补充资料，不替代任务入口。
3. **跟踪与合成**：按步骤加载基础、合成模块、输入契约及专项方法。交付工程与检查指标分别用 `step=delivery`、`step=gates`；不得以解算成功代替验收。
4. **批量读取**：`/` 表示选择其一，`*` 不写入命令。可并列兼容请求；诊断、局部修改、制作与跟踪合成不得混合。诊断或局部修改不得与其他专业合批。超限时用 `--plan` 核对依赖，分步读取。仅确认完整正文仍可见时可传 `--seen <sha256>`。缺少必读资料时暂停。仅返回路径的工具不得自动执行。

三维预演、UV 烘焙、用途 QA、材质灯光对照、表情口型、动作、环境毛发、缓存、风格和交换回读按[专项索引](references/production/workshop/index.md)选读。例如 `blender.scene-design blender.workshop:topic=previs`。专项只补充方法，不替代任务入口或授权。

只交渲染图也须留可复用制作源。合并模型先分清部件和材质；规划用 `blender.workshop:topic=handoff`，按需补 `parts`（分件与双 ID）、`inventory`（实际绑定与复用）、`ink`（透明印刷）。交接按[工程质量](references/production/workshop/handoff.md)复核。只读任务不转入制作。

## 能力选择

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `blender.basics` | [基础操作](modules/00-basics.md) | `topic=environment/cli/color/alpha/render/placement` |
| `blender.local` | [已有工程局部修改或诊断](references/production/router/existing-task-contract.md) | `mode*=local-edit/diagnose`；`kind*=view-transform/compositing/material/texture-transfer/animation/text/geometry` |
| `blender.asset-analysis` | [参考意图与资产技术分析](references/production/reference-reconstruction/asset-analysis.md) | — |
| `blender.production-router` | [制作分流与状态职责](modules/10-production.md) | — |
| `blender.scene-design` | [场景设计](modules/production/01-scene-design.md) | — |
| `blender.reference-reconstruction` | [参考重建与场景归位](modules/production/02-reference-reconstruction.md) | `mixed=true` |
| `blender.direct-surface-modeling` | [直接建模与拓扑](modules/production/03-direct-surface-modeling.md) | — |
| `blender.assembly-structure` | [装配与结构](modules/production/04-assembly-structure.md) | — |
| `blender.deformation-rigging` | [形变与绑定](modules/production/05-deformation-rigging.md) | — |
| `blender.simulation-effects` | [模拟与效果](modules/production/06-simulation-effects.md) | — |
| `blender.procedural-systems` | [程序化系统](modules/production/07-procedural-systems.md) | — |
| `blender.geometry-nodes-studio` | [几何节点](modules/production/08-geometry-nodes-studio.md) | — |
| `blender.material-surfacing` | [材质与表面](modules/production/09-material-surfacing.md) | — |
| `blender.lighting-analysis` | [参考光照与布光](modules/production/10-lighting-analysis.md) | — |
| `blender.npr-eevee` | [Eevee 风格化渲染](modules/production/11-npr-eevee.md) | — |
| `blender.npr-cycles` | [Cycles 风格化渲染](modules/production/12-npr-cycles.md) | — |
| `blender.geometry-validation` | [几何验证](modules/production/13-geometry-validation.md) | — |
| `blender.local-asset-library` | [本地资产库只读检索](modules/production/14-local-asset-library.md) | — |
| `blender.workshop` | [制作专项补充](references/production/workshop/index.md) | `topic*=previs/bake/delivery/lookdev/face/reference/motion/environment/cache/style/exchange/surface/parts/inventory/ink/handoff/cad/assembly/views/finishes/graph` |
| `blender.surface` | [材质专项参考](references/production/material-surfacing/material-production.md) | `topic=metal/wood/water/common` |
| `blender.protocol` | [制作契约补充](references/production/router/production-protocol.md) | `topic=artifacts/topology/native/choice` |
| `blender.tracking` | [相机跟踪与诊断](modules/20-composite.md) | `step*=routing/solve/planar/selection/reference/regression/motion/repeatability/recovery` |
| `blender.composite` | [定面、产品合成与交付](modules/20-composite.md) | `step*=surface/proxy/support/placement/gates/delivery` |
<!-- capabilities:end -->

[能力声明](assets/capabilities.json)用于生成上表。按需查阅[环境检查](references/basics/environment.md)、[设置审计](scripts/basics/audit_blender_settings.py)、[混合场景重建](references/production/reference-reconstruction/scene-reconstruction-workflow.md)、[归位工具](scripts/production/reference-reconstruction/scene_assembly.py)和[计划模板](assets/production/reference-reconstruction/scene_assembly.plan.template.json)。满足跟踪模块的使用条件后方可调用[自动跟踪](scripts/composite/track_autopilot.py)。

## 专业衔接

- 影视创意与设计调用 [film-design](../film-design/SKILL.md)，提示词调用[编译入口](../media-generation/modules/prompting/00-entry.md)，图像资产与生成式建模使用[资产分流](../pipelines/references/shared/asset-routing-contract.md)。
- [制作路由器](scripts/production/router/route_blender_task.py)管理工具内部状态。局部与诊断模式仅输出计划；类别检查见[只读实现](scripts/production/router/existing_task.py)和[未确认模板](assets/production/templates/existing_task_contract.template.json)。
- 项目目录、版本与证据遵循[制作工程规约](../conventions/modules/20-production-projects.md)。跟踪与合成返回测量结果，不替代[所属管线](../pipelines/SKILL.md)的阶段验收。

## 执行限制

1. 操作前应确认环境。新场景默认保留用户启动设置；既有工程应先核实用途和现状，保留已确认的场景、相机、产品身份及上游方案。局部任务不得初始化完整制作状态。
2. 场景归位工具仅可处理已登记对象，其执行结果不得替代参考重建验收。
3. 保留原有领域状态、`override` 和 `blender-production-router` 等 `owner` 标识。专业角色不代表独立 Skill 或子代理。
4. 本机档案 `environment.local.md` 由本机维护，不随公共资源发布。缺失时按环境检查要求处理。
