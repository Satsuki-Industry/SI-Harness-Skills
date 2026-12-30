# 3D 资产接入与验收规约

## 接入条件

按[任务分流](../../../conventions/modules/00-common.md#1-先分任务不自动扩大范围)确定范围。单项加工直达[对应能力](../shared/asset-routing-contract.md)。仅复盘已结束项目时调用[只读复盘](../../../production-projects/modules/shared/80-completed-review.md)。

1. **独立新建**须先确认无可沿用项目并取得授权。按[制作工程规约](../../../production-projects/modules/20-production-projects.md)建立共同规格、决定记录、项目说明及证据目录。采用 `<!-- pipeline: 3d-asset -->`、[状态模板](../../assets/video/3d-asset/pipeline_state.md.template)、[需求模板](../../assets/video/3d-asset/asset_brief.md.template)及[门状态模板](../../assets/video/3d-asset/gates.json.template)。阶段与 [3D 资产 schema](../../../production-projects/scripts/production/schemas/3d-asset.json) 一致。旧状态按编号读取，保留原文。
2. **视频内嵌**时沿用视频项目根、管线标记和唯一主状态，不另建 3D 项目。需求、实际路径与技术结果记入所属阶段的资产条目。
3. **恢复**前先按制作工程规约 §2.3 核对权限。局部授权只定点手读，列明未核项，不运行检查、不定恢复节点。授权覆盖全部访问时先做[上下文检查](../../scripts/video/inspect_asset_context.py)。命令为 `python -B <asset-workflows Skill>/scripts/video/inspect_asset_context.py <项目根>`。只读识别不证明阶段通过。按表核实成果与人工完成范围后再定恢复节点。

| 检查结果 | 处理 |
|---|---|
| `standalone` 或 `component` | 按主管线执行[状态校验](../../../production-projects/scripts/production/validate_state.py)。命令为 `python -B <production-projects Skill>/scripts/production/validate_state.py <项目根> --schema <实际主schema>`。核对共同规格、状态、决定与引用证据。缺必要输入或有阻塞即暂停。 |
| `legacy_read_only` | 旧 `concepts/split/views/review_logs/output` 布局只读核对原日志、metadata、成果及用户说明。未经明确要求，不搬迁、不补登记、不改 owner、不重做人工成果。 |
| `uninitialized` 或识别失败 | 不自动指定 schema。先查明已有状态无法识别的原因，再核实是否须新建。 |

## 阶段依据

- **① 需求整合**：共同规格、资产 brief 与必要决定应覆盖用途、交付格式、对象范围、身份锚点、预算和已确认成果。按[方法选择](../shared/asset-method-selection.md)区分风格参考、参考还原和单项加工。继承已批准的影视美术（选装 `film-design/modules/20-art-direction.md`）约束，明确截断处理依据和未决事项。
- **② 图像资产制作**：按[输入契约](../../../asset-contracts/references/production/asset-input-contract.md)传递 brief、目标参考、`object_id`、`desc`、`completeness`、`crop_quality` 和已确认约束。指定目标直接沿用。整景文字或参考探索应提供多方案，待用户选择后锁定。仅对需要的对象制作图像，核对身份、比例、方向和自审证据。合格母版可复用。纯建模注明不适用范围，不强制出图。
- **③ 3D资产制作**：按实际路线保留原始生成物、工程、metadata 及[技术检查](../../../asset-contracts/references/shared/asset-review.md)证据。整景按场景还原方法（选装 `blender/references/production/reference-reconstruction/scene-reconstruction-workflow.md`）完成空间分析与路线表，先验证可逆布局，再分支制作、逐件归位、复核整景。图像拆分、双视图和 Tripo 只适用于相应生成任务。②③交叉时按对象分别登记实际进度，不增设主阶段或提前标记整阶段完成。
- **④ 部署与验收**：按下列业务验收条款核对实际版本、依赖与交付指针。仅对项目明确指定且已授权的目标执行部署。列明已通过、未验证和用户待决项。

**阶段登记与校验**

1. 整项无需制图时，保留 `- [ ] ② 图像资产制作`，在原状态的“各阶段已做事项与不适用项”下另起一行填写 `② 不适用：纯建模，无需图像`，或注明复用的合格母版及版本。原因须非空。此说明只排除②的跳阶段提示，不等同于完成。已有对象制图时，应按实际进度登记 `[~]` 或 `[x]`，逐对象说明差异，不得同时声明整阶段不适用。
2. ②的图像成果归 `02_PROJ/aigc/images/`，图像专属证据归 `03_QC/Evidence/images/`（兼容 `image/`）。以上位置已有成果而②未开始时仍为 `BLOCK`。共用证据目录中的几何、灯光或其他凭据不能证明已制图。③有产物时按实际进度登记，不得以②不适用免除③检查。
3. ④以当前明确的交付指针核查，不要求可编辑模型另行渲染。v2 已发布时填写 `最终交付物：../DELIVERABLES/Asset_V1.glb` 等真实文件或非空版本包。未发布时填 `最终交付物：未产出`。仅有 `05_OPS/` 工作输出不得视为已发布。已勾选④但无发布定位时，保留提示并说明实际验收范围。旧布局沿用原交付目录。

## 业务验收

技术报告应列出输入、实际文件、检查项、失败项、成本及未验证范围。所属管线按确认的 brief 复核。技术与业务可由同一人或 Agent 检查，依据分记。技术阈值按项目要求和专业方法。原生与生成后加工候选按同一用途验收。换方法不授权替换采用版。

| 项目 | 通过条件 |
|---|---|
| 需求覆盖 | 对象清单、修改要求、用途、格式及版本均符合约定。 |
| 身份与外观 | 结构、比例、颜色、标志及风格符合已批准参考，不以美化替代保真。 |
| 完整性 | `object_id` 对应正确文件。截断推断有据，`truncated_unknown` 已有用户处理决定。 |
| 下游可用性 | 尺度、朝向、坐标、材质贴图、命名、依赖及约定的拓扑、UV、动画、导出均有技术证据。拆装须验证指定部件独立运动且保护区未变。 |
| Blender 制作源 | 只交图也须保留工程与依赖。复用验收（选装 `blender/references/production/workshop/handoff.md`）未过不得称制作完成。留源不授权发布。 |
| 交付范围 | 技术自审、实际视觉检查和用户验收分别记录。API 成功、文件存在、模板初始化或 schema 通过均不能代替业务验收。 |

通过后由所属管线更新阶段或资产条目及门记录。未通过时说明对象、根因、最小返修点与重试边界。对象级 `partial` 应保留已完成部分，不整批重做。仅就影响下一步的方案、截断处理或交付取舍请用户决定。技术失败遵循执行能力的预算。切换模块或业务返修不重置预算。既有授权限于原范围，未覆盖的生成或重试须先确认成本与授权。

## 记录与交付

目录、时间戳、版本、门记录及证据遵循[制作工程规约](../../../production-projects/modules/20-production-projects.md)。新 v2 项目使用 ASCII 路径，按实际布局渲染模板中的共享引用。共同要求及采用文档归 `DOCS/`，母版、参考、资源归 `ASSETS/{PRODUCT,REF,RES}/`，明确发布的版本或交接包归 `DELIVERABLES/`。不得另建 `AGENT/04_ASSETS` 副本。

传给执行能力的实际任务目录相对 `AGENT/`：图像 `02_PROJ/aigc/`、Tripo 原始产出 `02_PROJ/tripo/`、Blender 工程 `02_PROJ/blender/`、证据 `03_QC/Evidence/`、门记录 `03_QC/Doc/`。

metadata 保留 `object_id`、`task_id`、`params`、`files`、`quality_note` 等字段及原接口。`files` 记录实际相对路径，不要求原件、加工版和最终版同处一处。技术来源不替代阶段状态。`task_route.json`、`stage_state.json` 等工具状态由 Blender 模块维护。历史质量字段与日志格式保持不变，仅在获准迁移时显式转换。

本编排仅有离线状态和兼容检查，尚待真实资产项目端到端验证。
