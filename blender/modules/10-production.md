# Blender 资产制作

本模块协调 Blender 内部任务。先区分只读诊断、局部修改和新建／重建，再按需调用下列 14 个专业模块。

## 模块路由表

| 能力/请求 | 加载模块 |
|---|---|
| 视觉意图/焦点层级/景深/表现保真/性能预算 | modules/production/01-scene-design.md |
| 概念图/场景还原 → 空间假设、box、原生/生成资产分流与归位、收敛关卡 | [参考重建](production/02-reference-reconstruction.md)；完整混合流程按该模块导航 |
| 直接拓扑/BMesh/Boolean/Remesh/Sculpt/重拓扑 | modules/production/03-direct-surface-modeling.md |
| 制造式零件图/装配/接缝/约束/层级 | modules/production/04-assembly-structure.md |
| 形变/骨骼/形态键/约束/驱动 | modules/production/05-deformation-rigging.md |
| 布料/软体/刚体/流体/粒子/破碎 | modules/production/06-simulation-effects.md |
| Array/实例/曲线/散射/程序化系统 | modules/production/07-procedural-systems.md |
| Geometry Nodes 图/字段/实例/模拟区 | modules/production/08-geometry-nodes-studio.md |
| PBR 材质/金属/木材/水体/老化/表面变化 | modules/production/09-material-surfacing.md |
| 参考光推断/主光与世界灰光/生产光验证 | modules/production/10-lighting-analysis.md |
| Eevee Shader-to-RGB toon + 反向外壳描边 | modules/production/11-npr-eevee.md |
| Cycles 四向 Shader Raycast 描边 | modules/production/12-npr-cycles.md |
| 拓扑/连接/碰撞/模拟/性能/场景保护验证 | modules/production/13-geometry-validation.md |
| 只读检索本地 Blueish 资产库 | modules/production/14-local-asset-library.md |

只加载当前路线所需模块，按[专项索引](../references/production/workshop/index.md)补充方法，不改变领域职责。

## 状态权威

| 范围 | 职责与限制 |
|---|---|
| Blender 工具任务 | 仅 Router 维护 `task_route.json`、`stage_state.json`、阶段、路线、预算、回滚目标和暂停点。只采用当前任务的证据。见[产物契约](../references/production/router/artifact-contract.md)。 |
| 所属管线阶段与业务放行 | 管线安排调用与返回，制作规约和项目规格规定判据。工具状态及局部视觉检查不得替代 `pipeline_state.md`、业务验收或用户批准。 |
| 专业模块与验证器 | 仅报告本域证据、`PASS/WARN/FAIL` 及局部修复建议。不得重启分析、变更路线、推进阶段、消耗重试、执行回滚或删除。 |

## 监督优先级

路由模块前先选择一个主要成功标准：

- 参考锁定镜头：优先可见帧 `P0` 保真，再对象/材质身份，再技术完整，再产物与指标。
- 参考引导环境：优先连贯空间区域、可穿越或结构有效的连接、尺度、参考机位四者一起。
- 可复用/动画资产：优先形变/导出完整性，再可见形态，再展示证据。
- JSON、截图及校验结果仅为证据，不替代实际成果。

发生冲突时保留最后通过视觉验收的检查点，调整实现。不得为消除警告改变已确认的机位、剪影、层级或光向。具体几何 `FAIL` 仍阻断该可见对象；辅助对象的咨询性 `WARN` 不优先于主要成功标准。

## 开工流程

依据[局部任务契约](../references/production/router/existing-task-contract.md)确定范围。只读诊断仅检查并报告。局部修改须核实基线、范围、最小预览、受影响检查与交付登记，不初始化完整制作状态。参考效果图不构成重建授权。仅新建或重建执行以下流程。

1. 改动前先检视当前场景；除非请求明确替换，保留现有 World、相机、集合、对象与材质。
2. 缓存缺失或 Blender 版本变化时，用 `scripts/production/router/probe_blender_capabilities.py` 探测能力。
3. 建模前按三项分类：
   - 交付与空间：固定镜头、可复用资产、可漫游或动画环境；机位区域、空间轴、连接、高程与隐藏支撑。
   - 任务性质：唯一静态形、拓扑或体量连接、可预测形变、机械运动、重复或分布、时间依赖物理现象、材质或着色、参考锁定重建。
   - 主要形体构造：减法开孔、加法融合、固定矢量或路径重复、扫掠轮廓、回转轮廓、可预测形变、一次性吸附放置、持续贴合、采样浮雕、唯一形或物理响应。
4. 参考图定义目标时，路由到 modules/production/02-reference-reconstruction.md；在可逆 Blockout 前通过最小分析检查，正式拓扑或系统前完成 Gate R0 与受影响零件分析。
5. 对版本敏感或不熟悉的系统，只用 `scripts/production/router/search_official_blender_docs.py` 查询官方源；缓存见「缓存」段（工作区 `.cache/blender-production/`），离线时用已验证缓存 + RNA 探测并把文档验证标为 cached。
6. 非平凡任务先运行 `scripts/production/router/route_blender_task.py` 建立公开产物；初始骨架化，只扩展改变路由/关卡/修复/最终交接的字段。
7. 用户明确请求本地资产/节点预设/Asset Browser 条目，或路由为节点中心/可复用节点系统时，加载 modules/production/14-local-asset-library.md 做只读发现与源检查；通过的运行时探针是资格证据，最终由对应模块检查并场景内验证真实图。

## 生产阶段与关卡

以下完整阶段与四个视觉门适用于新建／重建；已有工程的局部修改按已确认基线裁剪，只复核受影响门，既有相关阻塞不因裁剪而失效。只读诊断不推进阶段。

阶段顺序：分析就绪 → Blockout → 正式拓扑 → 结构形 → 过渡形 → 功能件 → 表面细节 → 系统 → 着色 → 灯光 → 最终。详细关卡见 `references/production/router/production-protocol.md`；建模任务前必读 `references/production/router/topology-first-production-contract.md`；产物结构见 `references/production/router/artifact-contract.md`；构造方法前读 `references/production/router/native-component-contract.md`；每次"直接组件 vs 节点系统"决策读 `references/production/router/system-choice-contract.md`。

- 参考引导工作的 Gate R1 是硬性生产锁：中性 blockout 失败时先定位是投影还是空间布局失败，重建该假设后再做 hero 材质或次级细节；不用灯光/景深/裁切/加道具/后期表面打磨补偿失败的 R1。
- 四个视觉关卡需用户批准：Blockout、主表面（结构+过渡之后）、系统（存在可见模拟/绑定/程序化结果时）、Final。每关前完成技术检查并展示唯一证据；关卡内最多三轮技术修复循环，再重建失败假设或报告真实阻塞。

## 部件评审与受限恢复

在分析就绪、Blockout、正式拓扑、结构过渡、系统、着色及 Final 阶段，用 `scripts/production/router/score_part_review.py` 对可建部件逐项评分：
- 80–100 通过；60–79 通过本关并记录修复；40–59 就地修复重评、不推进该部件；<40 从语义锚或构造路由重建该部件。
- 同一部件同一阶段连续两次 <60：停止重评，仅将该部件标 `needs_user_review`。
- 独立部件可在非关键部件暂停时继续；关键主部件失败只阻断当前关卡。不做第三次自动评分尝试，部件失败不计入整 Blockout 的低分次数，也不授权删除。
- 整 Blockout 按[生产协议](../references/production/router/production-protocol.md)另判：只有完成整轮重建后仍连续第二次 `<40` 才停止场景修改，就明确的任务路径与保护清单请用户决定；从不自动删除。

## 环境与跨模块保护

- 核实实例与文件。已有可用交互实例时直接复用，不另开可见实例。仅 CLI 时按[基础模块](00-basics.md)使用已核实的无头入口和副本；磁盘状态不代表未保存的 GUI。测试与真实工程分离，不默认重置场景或 World。
- 不从色块猜零件，不把参考假设写成确定结构，不把 Blockout 代理当成正式结构。机位验证与可见 P0 保真仍按参考重建模块；不以遮挡、平面暗板或替代光效把失败的空间／形体写成已通过。
- 构造细节按路由表进入领域模块；跨领域构造优先用可编辑的原生组件，见[原生组件契约](../references/production/router/native-component-contract.md)及[生产协议](../references/production/router/production-protocol.md)。拒绝可用的原生路径前记录实际前提冲突及替代方案。不要把 Join 或着色外观当拓扑合格证据。
- 两个拓扑回滚条件同时出现时按[拓扑契约](../references/production/router/topology-first-production-contract.md)停止后期，恢复最后验收检查点并回到正式拓扑或结构形。非平凡任务无 `validation_report.json` 不报完成，视觉门未通过不宣布完成。

## 脚本

- scripts/production/router/probe_blender_capabilities.py：不改场景检视 Blender RNA/算子/节点/约束/引擎/设备/已启附加组件。
- scripts/production/router/search_official_blender_docs.py：构建并检索版本化 Blender 手册/API Sphinx 清单。
- scripts/production/router/route_blender_task.py：分类请求并建立路由/构造/阶段产物。
- scripts/production/router/score_part_review.py：通过 Router 状态 API 应用受限的逐部件阶段评分。
- scripts/production/router/apply_blockout_score_decision.py：应用参考模块记录的 R1 决策到 `stage_state.json`。
- scripts/production/router/router_state.py：共享所有权检查与原子 Router 状态变更。
- scripts/production/router/apply_validation_decision.py：应用验证器证据到 Router 拥有的回滚状态。
- scripts/production/router/validate_public_artifacts.py：强制产物 schema 与必填字段。
- scripts/production/router/run_route_evals.py：运行确定性路由回归测试。
- [路由回归用例](../assets/production/evals/route_evals.json)：运行路由回归时使用；只验证选择与资源定位，不执行建模或渲染。
- 各领域模块自带脚本见对应 modules/production/<N>-<name>.md 的 Scripts 段（scripts/production/<name>/）。

## 任务目录与恢复

这里的00_docs到06_assets是Blender任务内部的既有工具布局，不是视频或独立3D生产项目的顶层骨架。项目容器与已采用成果按[制作规约](../../conventions/modules/20-production-projects.md)的实际布局归属；任务目录由调用方或用户指定，嵌入生产项目时位于分配的 `02_PROJ/blender/` 任务范围，不另建一套所属管线状态。

### 既有任务内部布局

```
<Blender任务目录>/
├── 00_docs/            工具任务目标、锁定决定与局部决策
├── 01_analysis/        task_route.json / stage_state.json / 分析与参考证据
├── 02_blockout/        Blockout工程与评审
├── 03_scene/           .blend与正式几何
├── 04_renders/         唯一命名的评审渲染
├── 05_validation/      工具验证与局部门记录
└── 06_assets/          参考、派生指南与资产来源快照
```

已使用此布局的任务沿用原路径，不为统一外观搬文件或改schema。需要初始化工具任务说明时使用 [project_spec.md.template](../assets/production/templates/project_spec.md.template) 与 [decisions.md.template](../assets/production/templates/decisions.md.template)，它们只描述当前工具任务；已有合格目标和决策不重复创建。

路由与阶段机器恢复点在01_analysis；任务决定在00_docs，时间戳沿用YYYY-MM-DD HH:MM。评审渲染与验证不覆盖已引用版本。供所属管线验收或交付使用的工程与证据按规约层登记稳定指针，不能仅留在可清理区域。

### 恢复

1. 区分项目根与 Blender 任务目录，核对人工及外部成果。
2. 核对目标、锁定决定、task_route.json、stage_state.json、采用工程与证据。参考重建恢复、保存及过门见[对账与批准](../references/production/reference-reconstruction/scene-progress.md)。
3. 沿有效恢复点继续。未登记不等于未制作，不重做已验收关卡。
4. 内部视觉门、局部修复和预算按本模块执行；状态职责见上表。

## 缓存

运行时缓存统一写入宿主工作区 `.cache/blender-production/<major.minor>/`：`blender_capabilities.json` 与 `official_blender_docs_index.json`，Blender 大/小版本变化时重建。缓存是运行时派生数据，不属于项目，不随项目迁移。

## 验收

- 画面合格不代表工程完成；须另验[制作源复用](../references/production/workshop/handoff.md)。

- 非平凡任务的恢复点与证据须在分配目录，字段符合 artifact-contract。工具状态与主管线分开。
- 新建／重建核对上述四门的用户批准与唯一证据；局部任务只复核受影响项和本轮确认。分列技术、视觉及用户结论，按需执行部件评审与受限恢复。
- 几何验证报告由 Router 判定；存在未解决的阻塞时，不得声明完成。
- 模块路径、脚本路径与参考路径解析正确（references/production/router/、scripts/production/router/、modules/production/）。

---

## 规范与交接

- `override: conventions/modules/20-production-projects.md —— 仅 Blender 工具任务内部沿用既有 00_docs…06_assets、机器文件名及恢复状态；不改变项目根布局或旧 owner，不替代主状态与业务门。` 工程、证据、发布和版本按实际布局登记，不覆盖已引用版本。
- 用 [工具产物校验器](../scripts/production/router/validate_public_artifacts.py) 检查局部契约；所属管线按实际主 schema 用 [conventions/scripts/production/validate_state.py](../../conventions/scripts/production/validate_state.py)。路由回归属于套件开发检查，不是每个生产任务的交付门。
- 仍为单 Agent 按需使用专业模块；不恢复历史协作写权。

## 已有或生成资产的加工与交付

按已明确的精修、UV、材质、绑定、动画或导出要求选择专业模块，不自动初始化整条资产管线。接收原模型、贴图依赖、对象 ID、用途、方向、尺度、交付格式及工作目录，仅补充影响当前工作的缺项。

按[基础模块](00-basics.md)核实环境。无头调用不依赖 MCP。能力不足时报告限制，不得擅自改用付费生成或将原始模型作为加工结果。编辑前复制原始输入，保留既有场景和版本；按实际工作区登记，不强制创建旧 `output` 目录。

预算与用途按[资产规格](../references/production/asset-specs.md)核查。保留 `object_id`、`task_id`、生成参数、费用和文件来源。跨工具交接按需采用[模型记录契约](../../model-generation/modules/30-asset-review.md)，不修改主项目阶段或新增状态。单项任务直接交付。
