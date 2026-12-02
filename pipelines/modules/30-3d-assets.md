# 3D 资产生产管线

用于单个模型、资产组或场景的端到端制作；只需某一步时直接调用图像、Tripo 或 Blender 能力。本模块管理需求、阶段、依赖、业务验收和交付，不操作几何或另设角色调度 Skill。当前由一个 Agent 按需加载方法。

## 新建、嵌入或恢复

- 落盘遵循 `conventions/modules/20-production-projects.md`。独立新项目使用 `<!-- pipeline: 3d-asset -->`、[状态模板](../assets/video/3d-asset/pipeline_state.md.template)、[需求模板](../assets/video/3d-asset/asset_brief.md.template)及[门状态模板](../assets/video/3d-asset/gates.json.template)；project_spec、decisions、README 与证据按规约层建立，四个阶段名称与 `3d-asset` schema 一致。阶段按工作内容命名；旧项目状态按原编号读取，保留其原文，不要求改名或重做。
- 视频项目需要 3D 资产时，作为当前视频阶段的子任务执行：沿用其项目根、管线标记和主状态，不改成 3D 管线、不复制一套视频状态。资产需求、路径和技术结果挂回对应资产条目。
- 恢复前运行 [上下文检查](../scripts/video/inspect_asset_context.py)：`python -B <本 Skill>/scripts/video/inspect_asset_context.py <项目根>`。它只读识别独立 3D、其他管线内的资产子任务、旧扁平项目或尚未初始化目录。
- 旧 `concepts/split/views/review_logs/output` 项目以原日志、metadata、现存成果与用户说明恢复，不自动搬目录、补状态、改 owner、重跑人工已完成工作。用户要求后再做显式登记/迁移；没有已知状态的项目不静默套 schema。
- 现代项目运行 `conventions/scripts/production/validate_state.py <项目根> --schema <实际主schema>`；先核对登记与人工完成范围，再决定下一步。已结束项目先进入 `modules/shared/80-completed-review.md`。

## 阶段契约

| 阶段 | 输入与动作 | 产物与放行条件 |
|---|---|---|
| ① 需求整合 | 明确用途、交付格式、对象范围、身份锚点、预算和已确认成果；区分风格参考、参考还原或单项加工 | `project_spec`、资产 brief、必要的决定；关键缺口和截断处理有依据，未决项不得伪装为已确认 |
| ② 图像资产制作 | 仅制作当前路线需要的图像；风格参考可先出概念供用户选择，已给定目标则沿用 | 图像、自审证据和身份/比例/方向约束；已有合格母版可复用。纯建模路线明确记录该项不适用的范围，不强制生成图片 |
| ③ 3D资产制作 | 参考重建、程序化直建、生成补充或已有模型加工；方法选择见 `references/shared/asset-method-selection.md` | 原始生成物、工程、metadata 与技术验证；格式/尺度/方向、适用拓扑/UV/动画等满足需求，失败返回最小受影响任务 |
| ④ 部署与验收 | 对照 brief 检查需求覆盖、风格/身份、完整性和下游可用性，整理交付指针 | 正确版本、依赖文件、技术证据与业务结论；明确已通过、未验证和用户待决项。“部署”按本项目指定目标执行 |

整景概念还原采用 `blender/references/production/reference-reconstruction/scene-reconstruction-workflow.md`：指定图直接锁定；文字/参考探索先制作多方案并等用户选择；空间分析与路线表后先 box，再按原生和生成支线制作，合格资产逐件归位并验整景。图像拆分/双视图/Tripo只服务需要生成的资产，不是所有对象的必经串行阶段。概念选择属①②的输入确认，box/原生制作/归位属③；不增加主阶段或更换schema。

②③可按依赖交叉：先做 Blender blockout 再识别待生成物体时，记录两个阶段的实际进展与范围，不把视觉阶段虚假标为全部完成。整体场景可采用原生重建底座加生成补充；用户只要单个 Tripo 模型、已有模型精修或某步出图时，不强制先还原整景。

## 调用与记录

| 当前任务 | 能力与输入 |
|---|---|
| 参考意图、资产范围、截断与制作方法分析 | `references/shared/asset-method-selection.md`；影视美术已锁定时继承 `film-design` 的美术产物 |
| 概念、元素拆分、双视图 | `pipelines/references/shared/asset-routing-contract.md`；传 brief、目标参考、object_id、描述、completeness、crop_quality 与已确认约束 |
| Tripo 生成/转换 | `model-generation/modules/generation/tripo.md`；输入契约与现有 API 字段不变 |
| 资产技术检查与记录 | `model-generation/modules/30-asset-review.md`；只返回技术证据与来源，不拥有项目阶段状态 |
| Blender 建模/参考重建/精修 | `blender` 基础与制作模块；其 `task_route.json`、`stage_state.json` 等工具内状态仍由该模块维护 |
| 业务验收 | [资产验收](../references/video/3d-asset/acceptance.md)；不能用一次 API 成功或技术自检代替需求对齐 |

新v2项目共同要求／采用文档放容器DOCS、母版／参考／资源放ASSETS/{PRODUCT,REF,RES}、明确发布版本／交接包放DELIVERABLES；不归人工或Agent一方。以下制作工程／未发布输出路径相对AGENT：图像进 `02_PROJ/aigc/`，Tripo原始产出进 `02_PROJ/tripo/`，Blender工程进 `02_PROJ/blender/`，证据进 `03_QC/Evidence/`，门记录进 `03_QC/Doc/`。新增路径用ASCII，旧模板复制为新任务时按规约渲染共享路径；版本化与目录定义仍只归规约层。将明确的实际任务目录传给执行能力，不把ASSETS复制成AGENT/04_ASSETS或重建旧扁平结构。

metadata 的 `object_id/task_id/params/files/quality_note` 等现有字段保持可读；`files` 中记录实际相对路径，不假设 original/processed/final 必须共处一处。管线状态是阶段登记，metadata 是技术来源，两者不互相替代。

已有授权按原范围继续有效；未覆盖的生成或重试先明确成本与范围。技术失败按执行能力预算返回，业务返修说明根因和受影响对象，不把一层返回当作新预算重新无限重试。

本编排已做离线状态与兼容检查，尚待真实资产项目端到端验证；模板初始化或技术脚本完成不构成制作质量验收。
