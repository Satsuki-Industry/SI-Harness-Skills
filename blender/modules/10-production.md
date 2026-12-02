# Blender Production

按任务协调Blender内部制作方法和证据。本模块是 Blender 工具内部制作流程与状态调度入口；项目阶段与放行由 `pipelines` 管理。内部按路由加载 modules/production/ 下的 14 个领域模块。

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

只加载路由选中的模块；不要全量读入。

## 状态权威

本模块 独占 `task_route.json`、`stage_state.json`、重试预算、回滚目标、视觉暂停点与任何项目删除问题。模块可报告证据与局部修复请求，但不得重新路由任务、重启完整分析、推进阶段、消耗重试或回滚工作。几何验证报告 `PASS/WARN/FAIL`；由本模块 决定响应。

## 监督优先级

路由模块前先选择一个主要成功标准：

- 参考锁定镜头：优先可见帧 `P0` 保真，再对象/材质身份，再技术完整，再产物与指标。
- 参考引导环境：优先连贯空间区域、可穿越或结构有效的连接、尺度、参考机位四者一起。
- 可复用/动画资产：优先形变/导出完整性，再可见形态，再展示证据。
- JSON、截图、验证器输出只是工作的证据，不是工作本身。

需求冲突时：保留最后一次被视觉验收的检查点，换一种实现。绝不为降低验证器警告而移动已验收的机位/剪影/层级/灯光方向。具体几何 `FAIL` 仍阻断该可见对象；辅助对象上的咨询性 `WARN` 不高于主要成功标准。

## 开工流程

先按[局部任务契约](../references/production/router/existing-task-contract.md)分清新建／重建、已有工程局部修改与只读诊断。后者不初始化完整制作产物，不把参考效果图误当重建指令；检视、范围、最小预览、受影响检查与交付登记仍须完成。需要新建／重建时再执行下列完整流程。

1. 改动前先检视当前场景；除非请求明确替换，保留现有 World、相机、集合、对象与材质。
2. 缓存缺失或 Blender 版本变化时，用 `scripts/production/router/probe_blender_capabilities.py` 探测能力。
3. 建模前先分类请求：交付物（固定镜头/可复用资产/可漫游环境/动画环境）、机位区域/空间轴/连接区域/高程/隐藏支撑空间、唯一静态形、拓扑或体量连接、可预测形变、机械运动、重复或分布、时间依赖物理现象、材质或着色外观、参考锁定重建；并为每个主要形体分类构造语法（减法开孔/加法融合/固定矢量重复/路径重复/扫掠轮廓/回转轮廓/可预测形变/一次性吸附放置/持续贴合/采样浮雕/唯一形/物理响应）。
4. 参考图定义目标时，路由到 modules/production/02-reference-reconstruction.md；在可逆 Blockout 前通过最小分析检查，正式拓扑或系统前完成 Gate R0 与受影响零件分析。
5. 对版本敏感或不熟悉的系统，只用 `scripts/production/router/search_official_blender_docs.py` 查询官方源；缓存见「缓存」段（工作区 `.cache/blender-production/`），离线时用已验证缓存 + RNA 探测并把文档验证标为 cached。
6. 非平凡任务先运行 `scripts/production/router/route_blender_task.py` 建立公开产物；初始骨架化，只扩展改变路由/关卡/修复/最终交接的字段。
7. 用户明确请求本地资产/节点预设/Asset Browser 条目，或路由为节点中心/可复用节点系统时，加载 modules/production/14-local-asset-library.md 做只读发现与源检查；通过的运行时探针是资格证据，最终由对应模块检查并场景内验证真实图。
8. 只加载路由选中的模块（见路由表）。

## 路由规则（简要）

- 场景视觉论点/焦点层级/景深/视觉流/机位机动/表现与性能预算 → modules/production/01。
- 图像定义可见帧构图/对象/材质身份/灯光/老化/摄影处理 → 先 modules/production/02。
- 唯一静态形 → 直接拓扑/细分控制笼/Boolean/Remesh/Sculpt/重拓扑。
- 一体墙的门/窗/拱/壁龛/门户 → 一个宿主体 + 可复用 Boolean 差值切割器；只有真正独立构件才单独建门楣/贴脸。
- 规则直梯 → 已验收方向骨架 + 一个源 + Array 常量偏移；先解 抬升/踏面/数量/轴/平台归属。
- 恒定截面扶手/管/线/软管/线脚 → Bezier/NURBS 路径 + 倒角深度/对象；仅已有网格需形变才用 Curve Modifier。
- 一次性精确放置 → 吸附；持续贴合 → Shrinkwrap/Surface Deform。
- 可编辑或影响剪影的采样浮雕 → 足够拓扑 + Displace；微观凹凸/法线留在 Shader。
- 可预测形变/机械运动 → 原生形变修改器/曲线/晶格/骨骼/约束/形态键/驱动。
- 重力/惯性/碰撞/柔性/流动/压力/破碎 → 布料/软体/刚体/流体/粒子/力场。
- 重复/分布/字段/有状态程序化 → Array/实例/曲线/几何节点/粒子，选保留所需控制的最小者。
- 基材身份/UV/金属/木质/粗糙/法线/凹凸/置换/透射/体积吸收/湿润/老化 → modules/production/09 + Shader。
- Eevee toon → modules/production/11；Cycles 5.2+ Raycast 描边 → modules/production/12；Line Art/Freestyle 用于相机感知线。
- 字段/上下文感知变化/协调源/可缩放实例/可复用程序化拓扑/复杂曲线数据/节点模拟 → Geometry Nodes（modules/production/08）。

## 生产阶段与关卡

以下完整阶段与四个视觉门适用于新建／重建；已有工程的局部修改按已确认基线裁剪，只复核受影响门，既有相关阻塞不因裁剪而失效。只读诊断不推进阶段。

阶段顺序：分析就绪 → Blockout → 正式拓扑 → 结构形 → 过渡形 → 功能件 → 表面细节 → 系统 → 着色 → 灯光 → 最终。详细关卡见 `references/production/router/production-protocol.md`；建模任务前必读 `references/production/router/topology-first-production-contract.md`；产物结构见 `references/production/router/artifact-contract.md`；构造方法前读 `references/production/router/native-component-contract.md`；每次"直接组件 vs 节点系统"决策读 `references/production/router/system-choice-contract.md`。

- 参考引导工作的 Gate R1 是硬性生产锁：中性 blockout 失败时先定位是投影还是空间布局失败，重建该假设后再做 hero 材质或次级细节；不用灯光/景深/裁切/加道具/后期表面打磨补偿失败的 R1。
- 四个视觉关卡需用户批准：Blockout、主表面（结构+过渡之后）、系统（存在可见模拟/绑定/程序化结果时）、Final。每关前完成技术检查并展示唯一证据；关卡内最多三轮技术修复循环，再重建失败假设或报告真实阻塞。

## 部件评审与受限恢复

用 `scripts/production/router/score_part_review.py` 对每个可建部件在 分析就绪/Blockout/正式拓扑/结构过渡/系统/着色/Final 打分：
- 80–100 通过；60–79 通过本关并记录修复；40–59 就地修复重评、不推进该部件；<40 从语义锚或构造路由重建该部件。
- 同一部件同一阶段连续两次 <60：停止重评，仅将该部件标 `needs_user_review`。
- 独立部件可在非关键部件暂停时继续；失败的关键主部件只关闭其当前关卡；部件失败绝不授权删除项目，也不计入整 Blockout 的 <40 删除策略。不做第三次自动评分尝试。

## 硬规则（要点）

- 不把场景重置/World 重设当作默认清理；不打开第二个可见 Blender 实例（复用当前 MCP 实例，后台 Blender 仅用于隔离测试）。
- 不从色块推断零件边界：按制造/运动/材质界面/实例化/导出归属/真实接缝拆分对象。
- 不把 Blockout 代理直接带入结构形（替换/转换/显式重新分类）。
- 不把 Join Objects/父级/集合/共享材质当拓扑融合；不把 Shade Smooth/加权法线/倒角 shader/角插入当倒角几何。
- 结构/过渡形通过前不建功能件与表面细节；不把低置信参考假设变成确定对象/材质。
- 不把一个匹配机位视图当作深度/支撑/连接有效的证明；空间假设与跨视角 blockout 通过前不锁机位。
- 楼梯/扶手/窗/柱/板/栅格等规则件不逐一复制：保留一个源，用 Array/链接实例/曲线系统/几何节点暴露数量/偏移/端点/适配策略。
- 连续扶手/管/线/线脚不用重叠直线段近似：用连续轮廓路径或刻意焊接拓扑。
- 存在语义顶点/边/面/网格/连接面时不用肉眼对齐：用吸附或持续贴合修改器并验证测量间隙。
- 拓扑过稀时不施加 Displace；Bump 不能作为剪影/碰撞/导出几何有意义的证明。
- 不因直接脚本更容易就拒绝 Boolean/Array/曲线/吸附/Displace；只有记录失败前置条件或下游冲突与替代构造路由后才拒绝原生生成器。
- 普通硬表面/建筑开孔保持在已评估的原生 Boolean Modifier 下；图可生成或分布切割器但不能替代 Boolean 所有权与清理。
- 不用 Python 循环创建规则最终件（台阶/柱/窗/板/远景复制等）：配置原生源与依赖。
- 模块或验证器不得变更路由/阶段/重试/回滚/删除状态。
- 隐藏必需空间/门口/走廊/楼梯平台/门户不用平面暗板替换。
- 深重叠不等于无缝连接；不用 Base Color 或单个 Noise 审批材质（要求物理尺度/映射方向/独立通道响应/中性评审光）。
- 静态封闭水体不走 Fluid（除非时变流动改变结果）；不背熟单一修改器顺序；时不依赖的物理效果不手模（用模拟）；不假设附加组件已装（先探测）。
- 非平凡工作无 `validation_report.json` 不报完成；两个拓扑回滚条件同时出现时停止后期工作、恢复最后验收检查点、回到正式拓扑或结构形。
- 视觉关卡为 WARN/FAIL/REVIEW_REQUIRED 时不宣布完成；Blockout 后不用语义代理替换可见 P0 现象（投影光用 emission 卡、印花用通用噪点、所需布料模拟用自写波、表面贴花用装饰实体等）。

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

这里的00_docs到06_assets是Blender任务内部的既有工具布局，不是视频或独立3D生产项目的顶层骨架。项目根仍遵循project-conventions；任务目录由调用方或用户指定，嵌入生产项目时位于分配的 `02_PROJ/blender/` 任务范围，不另建一套所属管线状态。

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

1. 先分清生产项目根与当前Blender任务目录，核对人工/外部工具已完成范围。
2. 读取任务目标与已锁定决定、task_route.json和stage_state.json，再查看其真实引用的工程和证据。
3. 从当前有效恢复点继续；未登记不等于未制作，不重做已验收关卡。
4. 工具内部视觉门、局部修复与预算按本模块执行；其状态不能代替所属管线的pipeline_state和业务验收。

## 缓存

运行时缓存统一写入宿主工作区 `.cache/blender-production/<major.minor>/`：`blender_capabilities.json` 与 `official_blender_docs_index.json`，Blender 大/小版本变化时重建。缓存是运行时派生数据，不属于项目，不随项目迁移。

## 验收

- 非平凡任务的工具恢复点和证据位于实际分配的任务目录，机器字段符合artifact-contract，所属管线记录与工具内部状态分开。
- 新建／重建的四个视觉关卡有用户批准与唯一证据；局部任务仅核对受影响检查和本轮确认要求，不重开无关审批。技术通过、视觉检查、用户认可分别说明；部件评审与受限恢复按适用范围执行。
- 几何验证报告经 Router 决策；无未解决的阻塞被伪装成完成。
- 模块路径、脚本路径与参考路径解析正确（references/production/router/、scripts/production/router/、modules/production/）。

---

## 规范关系（Harness 架构）

> 本模块 是 Harness **Capability 层**的成员。**产物**的目录骨架、命名、状态文档契约与落盘规则
> 由规约层 `conventions/modules/20-production-projects.md` 拥有，本模块 **不重述**；本模块 只声明自己的**领域专属产物**
> 以及它们与规约层骨架的挂接方式。

### 遵循规约层

生产项目根的六块骨架、 `_V<N>` 文件版本、主状态与质检证据遵循project-conventions。工具内部保留的目录、机器文件名和owner是兼容契约，不是对项目根的另一套规约。

### 本模块 的领域专属产物

以下落点均相对Blender任务目录，保留既有机器布局：

| 产物 | 内容（依本模块 正文） | 挂接位置 |
|---|---|---|
| `task_route.json` / `stage_state.json` | Router 的路由与阶段状态，脚本写入，**本模块 独占**（「状态权威」段），机器恢复点 | `01_analysis/` |
| `production_analysis.json` / `reference_derivatives.json` | 生产分析与参考图派生（深度图 / 中性白模等）证据 | `01_analysis/` |
| Blockout 场景与评审证据 | Gate R1 的投影 / 空间布局判断证据 | `02_blockout/` |
| `.blend` 工程与正式几何 | 正式拓扑及之后各阶段的工程文件 | `03_scene/` |
| 评审渲染与最终渲染 | 四个视觉关卡的唯一证据 | `04_renders/`（唯一命名，不覆盖同路径旧图） |
| `validation_report.json` / `reference_gate.json` / `part_review_scores.json` | 几何验证 `PASS/WARN/FAIL`、参考门、逐部件评分（80–100 / 60–79 / 40–59 / <40） | `05_validation/` |
| 参考图、派生指南、本地资产来源快照 | 输入侧证据（需要时由图像能力制作派生指南，只是假设） | `06_assets/` |
| `project_spec.md` / `decisions.md` | 从 `assets/production/templates/` 逐个复制初始化；决策带 `D-00N` + 状态 + 修订链 | `00_docs/`（仅工具任务内部，不替代00_SPEC） |
| `.cache/blender-production/<major.minor>/` | `blender_capabilities.json` / `official_blender_docs_index.json`：运行时派生缓存，**不属于项目**，不随项目迁移 | 当前工作区缓存目录，**不参与**项目骨架编号 |

任务目录由调用方或用户指定，不固定为某台机器的blender-projects路径。历史任务可整体恢复，不静默改变原目录。

### override（仅工具内部的兼容挂接）

- `override: project-conventions §1.1 / §1.2 —— Blender任务内部保留00_docs…06_assets和既有机器文件名，工具工程、评审渲染及JSON按唯一文件名保存；项目根与对外发布版本仍遵守六块骨架和_V<N>规则，不覆盖已引用文件。`
- `override: project-conventions §2.1 / §3.3 —— 任务内部用task_route.json、stage_state.json及reference_gate/part_review记录恢复与局部门；它们不替代主项目的00_SPEC文档或gates.json，不改旧owner和机器字段。`
- `override: project-conventions §3.1 / §4 —— 工具产物用validate_public_artifacts.py核对，局部检查在05_validation；所属管线仍用project-conventions/scripts/validate_state.py校验实际主schema，业务门记录按规约层登记。路由回归是套件开发检查，不要求每次制作交付都重跑。`

### 层间边界
- 顺序、关卡与门通过线：Blender 管线的 11 阶段顺序与四个视觉关卡由本模块「生产阶段与关卡」段定义；模块与验证器只报告证据（`PASS/WARN/FAIL`），不得改写路由 / 阶段 / 重试 / 回滚（见「状态权威」段）
- 当前单Agent；专业模块是方法，不要求创建角色Agent。历史video-agent-division不作为当前写权约束。
- 领域模块和验证器提供局部证据，工具阶段响应由本制作模块决定；所属管线业务放行另行记录。


## 已有或生成资产的加工与交付

用户明确要求模型精修、UV、材质、绑定、动画或导出时直接在本模块选择对应领域，不先创建资产生产管线或寻找3D艺术家。接收原模型、贴图依赖、对象ID、用途、方向/尺度、交付格式与实际工作目录；缺少影响当前步骤的信息时再补齐。

环境按 `modules/00-basics.md` 确认，可用无头命令执行不要求MCP；能力不足返回具体缺口，不能静默改走付费生成或以原始模型冒充完成加工。编辑前复制原始输入，保留已接受场景与版本。输出按当前实际目录与规约层登记，不强制建立旧output骨架。

模型预算与用途检查按需读 `references/production/asset-specs.md`，几何证据进入现有验证方法，局部修复仍受本模块状态和预算控制。跨工具任务保留原object_id/task_id、生成参数、费用和文件来源；需要兼容metadata时使用 `model-generation/modules/30-asset-review.md` 的字段，不修改主项目阶段或增加一套工具状态。直接任务完成后向用户交付。
