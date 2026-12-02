# 产品视频流水线（Pipeline · 编排层）

## 路径适用边界（新v2优先）

先按规约层识别布局。新v2唯一共同要求在容器DOCS/project_spec.md（Agent状态引用../DOCS/project_spec.md），已采用brief／设计／剧本／分镜及业务评审归DOCS，Agent草稿可留01_DOC。共享资产归ASSETS，发布版归DELIVERABLES，工程／未发布输出和状态仍在Agent工作区。
下文阶段表及恢复示例中的00_SPEC/project_spec.md、01_DOC和04_ASSETS只适用于旧布局的具体落点，不要求新v2复制共同事实。新任务渲染／读取实际共同要求，恢复时v2读../DOCS/project_spec.md、旧布局读00_SPEC/project_spec.md；状态／决定仍读Agent的00_SPEC。新文件名使用ASCII安全slug。旧schema、历史路径和角色ID不自动改写。


> **本 skill 是 Harness工作体系中的「Pipeline 层」，只做编排。**
>
> - 顺序、关卡、门禁、产物契约、状态推进 → **本 skill**
> - 目录骨架、命名、状态文档、落盘规则、校验器 → `conventions/modules/20-production-projects.md`（**本 skill 不重述**）
> - 每件事具体怎么做 → Capability 层各能力 skill（**本 skill 不实现**）
> - 主Agent负责状态和整合；必要的子任务与模型在当前流程声明，遵循公共规约原生子代理规则，不建立独立协作层。
>
> **本 skill 已不再持有任何方法论内容。**
>
> 为什么这么定／踩过什么坑：见开发仓库的项目 spec **D-007**。
>
> ⚠️ **落盘路径已同步到 「project-conventions」 v1.5（2026-09-28）。** 本管线全部产物落在六块骨架里：（历史名称；当前入口与方法按六入口路由。）
> 状态与决策 → `00_SPEC/`，文档 → `01_DOC/`，工程与 AIGC → `02_PROJ/`，质检 → `03_QC/`，
> 旧项目资产 → `04_ASSETS/`，新项目共享资产 → 容器根ASSETS，渲染输出 → Agent工作区`05_OPS/`；不预留协作目录。
> 文档类型一律 `<品牌>_<产品>_<文档类型>_V<N>.md`，**版本号用大写 `_V<N>`**。
> 本 skill 若还残留 `00_docs/` / `07_qc/` 这类旧路径，那是没改干净的 bug —— 请报告，不要照做。

---

## 1. 入口边界

- 已结束项目的复盘/回归先走 `modules/shared/80-completed-review.md`；人工完成而未回填的工作不按旧待办重新制作。
- 需要产品身份锁定、多个确认关卡、可恢复项目状态 → 使用本 skill；
- **只要某一个能力**（只写提示词 / 只做分镜 / 只修图 / 只生成 3D）→ **直接加载对应能力 skill**，
  不要走完整流水线；有项目时顺手按 `conventions/modules/20-production-projects.md` 落盘即可；
- **产品保真的要求决定制作路线**（全 AI / 3D 合成 / 按镜混合）→ 见 §5。
  路线**必须在 ② 就锁定、③ 回检**，因为它决定 ④⑤⑥ 的产物形态；拖到 ⑦ 才改等于三个关卡作废；
- 本 skill 只调用能力 skill 并维护项目状态，**不复制任何能力 skill 的规范**。

---

## 2. 任务 → 能力路由表

先判断任务属于哪一关、需要哪个能力，再加载对应 skill。
**能力 skill 的加载由本表负责；本表是路由的唯一所有者。**

| 任务 | 加载能力 skill |
|---|---|
| TVC / 产品广告策略、卖点转视觉符号、概念与分镜包 | `film-design/modules/60-commercial.md` |
| 导演方案、镜头覆盖、blocking、关键帧计划、剪辑意图、连续性 | `film-design/modules/10-directing.md` |
| 美术基调、视觉世界、资产母版卡、资产树与分级 | `film-design/modules/20-art-direction.md` |
| 电影风格基因选择、电影感关键帧、风格检索（20 位导演 + 风格库） | `film-design/modules/50-cinematic-style.md` |
| 情绪表演、哭戏与崩溃、拟人动物表演 | `film-design/modules/40-performance.md` |
| 场景空间账本、机位与轴线、四视图、可插入位分级 | `film-design/modules/30-spatial-layout.md` |
| 首尾帧图生视频提示词 | `media-generation/modules/prompting/00-entry.md` → `media-generation/modules/prompting/20-first-last-frame.md` |
| 视频提示词的规划 / 验证 / 失败诊断（运镜方向、空间因果、约束冲突）**（任何提示词任务的第一步）** | `media-generation/modules/prompting/00-entry.md` → `media-generation/modules/prompting/00-reasoning.md`（**必经**） |
| 编译为 Seedance / Higgsfield 提示词、参考绑定与镜头锁定 | `media-generation/modules/prompting/00-entry.md` → `media-generation/modules/prompting/10-seedance.md` |
| 声音、对白、口型、音效与音乐层 | `media-generation/modules/prompting/00-entry.md` → `media-generation/modules/prompting/21-audio.md` |
| 继续上一段、段间续接、漂移重锚 | `media-generation/modules/prompting/00-entry.md` → `media-generation/modules/prompting/22-continuity.md` |
| MiniMax H3 提示词（T2VA / I2VA / FL2VA / L2VA / Ref2VA） | `media-generation/modules/prompting/00-entry.md` → `media-generation/modules/prompting/11-h3.md` |
| 修复 AI 影视画面（噪点、伪影、透视粘连、结构崩溃） | `media-generation/modules/repair/00-entry.md` |
| 镜头编号、连续性台账、依赖与生成队列、返工范围 | `pipelines/modules/video/70-shot-coordination.md` |
| 路线 B：相机跟踪、世界标定、产品落地与光照匹配、合成出段 | `blender/modules/20-composite.md` |
| 出图执行 | `pipelines/references/shared/asset-routing-contract.md` |
| 3D 生成与加工 | `model-generation/modules/20-3d-generation.md` / `blender` |

**纪律**：凡"写 / 改 / 诊断视频提示词"的请求，一律走 `media-generation/modules/prompting/00-entry.md` ——
**先读 `media-generation/modules/prompting/00-reasoning.md`（必经），再按任务读平台模块（`10-seedance` / `11-h3`）
与关注点模块（`20-first-last-frame` / `21-audio` / `22-continuity`）**。
**不得凭本 skill 的关卡表臆造写法。**

> **旧 skill 名已全部作废，不要再去找**（六个提示词 skill 已于 2026-09-24 合并为 「prompt-compiler」）。（历史名称；当前入口与方法按六入口路由。）
>
> 为什么这么定／踩过什么坑：见开发仓库的项目 spec **D-008**。

---

## 3. 关卡与产物契约

**关卡编号固定为 ①–⑦**，与 `conventions/assets/production/templates/pipeline_state.md.template`
和校验器的 `product-video` schema 一致。**不要再引入 ②.5 之类的中间编号**
（历史事故：skill 用 ②.5、项目用 ①–⑦，导致状态机对不上、文档失准）。

每关声明四件事：**输入 / 输出 / 自检项**。这是本 skill 与能力 skill 的唯一耦合点。

| 关卡 | 输入 | 输出（落盘位置见 `conventions/modules/20-production-projects.md` §1） | 自检项 |
|---|---|---|---|
| **① 需求梳理** | 需求文档 / 口头描述 | `01_DOC/<品牌>_<产品>_brief_V1.md` + `00_SPEC/project_spec.md` | 有需求一句话、目标、非目标、成功标准 |
| **② 视频设计**（锁画幅 + 定风格 + **锁制作路线**） | `brief` + `project_spec` | `01_DOC/<品牌>_<产品>_设计契约_V1.md`（脚本并入 ④ 的**分镜脚本**） | 画幅已定死；风格基因已带版本与变更记录；**保真等级与制作路线已锁定**（见 §5.1）；本关起画幅与路线不再改动 |
| **③ 产品资产锁定** | 产品图（+ B/混合时的 3D 模型） | `04_ASSETS/PRODUCT/product_master_V1.md` | 身份锚点/正侧背/材质/颜色/尺寸参照/禁止漂移齐备；锁定后成为唯一产品身份来源；**回检通过**（见 §5.1） |
| **④ 镜头设计** | `design_spec` + `product_master` | `01_DOC/<品牌>_<产品>_分镜脚本_V1.md` | 每镜有编号、覆盖、空间与轴线；分段规划标注时长上限、首状态→动作→尾状态、段边界类型 |
| **⑤ 分镜提示词** | `shotlist` + `design_spec` + `product_master` | `01_DOC/<品牌>_<产品>_分镜提示词_V1.md` | 提示词引用已锁母版与画幅；有表演的镜已定情绪合同 |
| **⑥ 分镜图生成** | ⑤ 的提示词 + 参考图 | `02_PROJ/aigc/images/` | 产品身份/构图/数量/文字无漂移 |
| **⑦ 视频生成** | ⑥ 的图 + ⑤编译并在本阶段按实际参考复检的视频提示词 | `02_PROJ/aigc/video/` | 每段有首状态→动作→尾状态；段间连接方式与"有无画面切换"一致 |

### 3.1 文档类型只有四种

`brief` · `设计契约` · `分镜脚本` · `分镜提示词`（`conventions/modules/20-production-projects.md` §1.2）。
旧骨架里的 `script_v1.md`（脚本）与 `shotlist_v1.md`（分镜表）**在新骨架里合并成一种**：

> **`分镜脚本`** —— 它们回答的是同一个问题"**画面上发生什么**"。
> **② 只锁契约**（画幅 / 风格 / 制作路线），**脚本与分镜表在 ④ 一起定稿**。
> 而"每个镜头怎么写成提示词"是另一件事，落在 `分镜提示词`，**不要混进 `分镜脚本`**。

### 3.2 跨界面的两条硬规则

1. **能力 skill 不得改上游已锁产物**：画幅 / 风格契约、产品身份锚点、已过门的关卡结论。
   需要改就必须回到对应关卡，开 `D-00N` 决策记录。
2. **能力 skill 不得自行放行**：门的**通过线**由本 skill 的 §4 定义，能力 skill 只提供检查项与判断标准。

---

## 4. 质检门

**门不是建议，是关卡的一部分：不过门，不得进入下一关。**

清单内容**不在此重述**（同一份清单写两遍必漂移），一律指向**唯一所有者**：

- **影视制作三道门（Gate 1 PRE / Gate 2 POST / Gate 3 SEQUENCE）** → 能力 skill `film-design/modules/10-directing.md`
  的 `film-design/assets/directing/qc-checklist.md`（含一票否决 blockers 与 F 码）
- **产品 / TVC 硬门与红旗** → 能力 skill `film-design/modules/60-commercial.md` 的 `film-design/references/commercial/qa-checklist.md`
  （§5 产品保真、§6 跨镜连续性、§7 证据合规、§8 时长画幅与可制作性、§10 红旗速查）
- **记录格式与落盘** → `conventions/modules/20-production-projects.md` §4

| 门 | 何时跑 | 依据（唯一所有者） | 通过线 | 落盘 |
|---|---|---|---|---|
| **方向门** | 场景 / 风格 / 配色方向**定稿前**，以及**每一次方向变更** | `film-design/modules/60-commercial.md` 的 `film-design/references/commercial/qa-checklist.md` §4 + §10 | 沿用已确认方向与视觉依据；需要补方案时制作1–2张概念图，由用户确认后放行 | `03_QC/Doc/gate_direction_<主题>_V<N>.md` |
| **PRE 门** | 进 ⑥ 生成**之前**（⑤ 完成后） | `film-design/modules/10-directing.md` 的 `film-design/assets/directing/qc-checklist.md` **Gate 1** | **≥ 80 / 100** | `03_QC/Doc/gate_pre_V<N>.md` |
| **关键帧门** | ⑥ **每一张**关键帧生成后 | `film-design/modules/10-directing.md` 的 `film-design/assets/directing/keyframe-prompt-template.md` 的 tick-box 门 **＋** `film-design/modules/60-commercial.md` 的 `film-design/references/commercial/qa-checklist.md` §5 / §6 | tick-box **全过**，且产品硬门**全过** | `03_QC/Doc/gate_keyframe_<镜号>_V<N>.md` |
| **POST 门** | ⑦ **每一段**视频生成后 | `film-design/modules/10-directing.md` 的 `film-design/assets/directing/qc-checklist.md` **Gate 2** **＋** `film-design/modules/60-commercial.md` 的 `film-design/references/commercial/qa-checklist.md` §5 / §10 | **≥ 80 / 100** 且 **无 blocker** | `03_QC/Doc/gate_clip_<镜号>_V<N>.md` |
| **SEQUENCE 门** | 粗剪完成后 | `film-design/modules/10-directing.md` 的 `film-design/assets/directing/qc-checklist.md` **Gate 3** | **≥ 85 / 100** | `03_QC/Doc/gate_sequence_V<N>.md` |
| **提示词门（reasoning_gate）** | ⑤ 出提示词后、进 ⑥⑦ 生成前 | `media-generation/modules/prompting/00-entry.md` 的 `00-reasoning` 模块 | `gates.json` 的 `reasoning_gate.status == passed` | `00_SPEC/gates.json` |
| （B 与混合的 B 镜：五道附加门） | 见 §5.3 | `blender/modules/20-composite.md` 提供方法与实测阈值 | 见 §5.3 | `03_QC/Doc/gate_track_*` / `gate_align_*` / `gate_light_*` / `gate_position_*` / `gate_timing_*` |

### 4.1 门的铁规则

1. **不过门不下一关**。不过 ⇒ 改**一条**输入后重出；**一次只改一处**，否则学不到是哪条在起作用。
2. **blocker 优先于分数**：总分再高，只要带 blocker 就不放行（qc-checklist 原话：
   "carrying any of these does not ship, even at 95"）。
3. **失败必须归因**：记录是**哪条输入**导致失败——提示词字段 / 产品母版 / 参考图 / 模型 / 时长，
   并写入门记录与 `decisions.md`。这一步把"返工"变成"可修"。
4. **重试上限**：同一镜、同一门连续 **3 次**不过 → 停止自转，**回报用户**，并给两条可选路径
   （改方向 / 拆镜）。
5. **分数要挂回记录**：所有门记录汇总进 `03_QC/Doc/scorecard_index.md`，形成可跨镜、跨版本比较的标尺。
6. **门的记录也是产物**：按 `conventions/modules/20-production-projects.md` §3.1-2「同轮收尾」，过门记录必须与产物在同一回合落盘。

---

## 5. 制作路线：全 AI / 3D 合成 / 按镜混合

**路线不是实现细节，是 ② 就要锁定的契约** —— 因为它决定 ④⑤⑥ 的**产物形态**（见 §5.2）。
拖到 ⑦ 才改，等于 ④⑤⑥ 三个关卡的产物作废，而且推翻的是已经过门、用户已点头的东西。

### 5.1 时点：① 问需求 → ② 锁契约 → ③ 回检

| 关卡 | 该做什么 | 落盘 |
|---|---|---|
| **① 需求梳理** | **问需求**（不是问手段）：产品上的 logo / 丝印 / 纹理是否需要**逐像素可辨**？ | `project_spec.md` |
| **② 视频设计** | **锁契约**：保真等级 + 制作路线，与画幅同级、全流程继承 | `01_DOC/<品牌>_<产品>_设计契约_V<N>.md` 的「产品保真等级与制作路线」段 |
| **③ 产品资产锁定** | **可行性回检** —— 到这一步才知道 3D 资产从哪来 | 同段落的「③ 回检结论」 |

**③ 回检不通过就必须回 ② 重决，不得硬走。** 不通过的典型情形：选了 B 或混合，但没有可用的高保真
3D 资产，而 **AI 生 3D（Tripo 类）还原不了细节纹理**（见 `blender/modules/20-composite.md`）。
正确动作是回 ② 改选（改全 AI / 降低保真等级 / 改拍法避开纹理特写），
**而不是到 ⑦ 才发现合成不出想要的产品**。

### 5.2 三档路线

| 档 | 何时用 | 代价 |
|---|---|---|
| **A 全 AI**（默认） | 产品**形似即可**，不要求 logo / 丝印 / 纹理逐像素可辨 | 最快最省；产品细节会漂 |
| **B 3D 合成**（全片） | 当前AI结果达不到已确认的产品保真要求，需要用可核验3D资产控制细节 | 需高保真 3D 资产；⑥ 只出场景图；渲染成本按当前设备、场景和输出设置试渲估计 |
| **混合（按镜）** | **大部分镜全 AI，只有需要产品特写 / logo / 丝印的几支走 3D 合成** —— 真实项目里最常见 | 需额外保证**跨路线产品身份一致**（见 §5.5） |

**A 与 B 的产物形态差异**（这正是必须早定的原因）：

| 关卡 | A 全 AI | B 与混合中的 B 镜 |
|---|---|---|
| ③ 产品资产锁定 | 产品图 → 资产母版卡 | **外加**：产品 3D 模型 + 控制根结构；3D 模型成为唯一产品身份来源 |
| ④ 镜头设计 | 同左 | 同左，但每镜必须标注**可插入位**与**相机运动类型** |
| ⑤ 分镜提示词 | 含产品 | **明确写成无产品**：不放产品、留可插入位、相机运动平滑可跟踪、**光照全段连续** |
| ⑥ 分镜图生成 | 含产品 | **只出场景图**（画面不含产品） |
| ⑦ 视频生成 | 视频模型直接出段 | AI 只出**场景视频** → `blender/modules/20-composite.md` 跟踪相机 → 产品落地 → 渲染序列帧 → 合成；**场景视频落 `02_PROJ/aigc/video/`，渲染序列帧与合成成片落 `05_OPS/`** |

**关卡编号仍是 ①–⑦，不新增编号**；B 与混合只改 ③ 与 ⑤⑥⑦ 的**产物形态**与**附加门**。

### 5.3 ⑦ 的附加门（B 与混合中的 B 镜）

**⑦仍过POST门，并检查五类附加门。** 下表保留当前管线的既有取值；指标定义、样本与局限见 `blender/references/composite/gates-and-metrics.md`。换素材或材质时先明确适用门限并登记，不能将旧样本阈值当物理常数，也不追改旧项目结论。

| 门 | 何时跑 | 通过线 |
|---|---|---|
| **跟踪门** | 相机跟踪解算后 | 解算误差 ≤ **1 px** |
| **对齐门（硬门）** | 世界尺度标定后 | 尺度反解比例稳定 + 参考物体贴地 |
| **光照门** | 产品摆放后 | 接触阴影最强扇区压暗 > **0.10** 且延展 > **40 px**；产品明度落在视频亮度分布 **1%–60%** 分位 |
| **位置门** 🔴 | 产品摆放后 | **产品族三轴包围盒与基准工程一致**（容差 1e-4 m） |
| **时序门** | 导出序列帧前 | `scene.render.fps == clip.fps` 且帧范围覆盖整个 clip |

> 🔴 **位置检查与光照检查分开。** 以下为历史案例：
> 光照门曾在产品**水平偏了 9.174 cm** 的情况下测出 **PASS 5/5**：
> up 轴误判成 Y 而在 Z-up 世界里 Y 是水平方向，产品不会浮起来、阴影也正常，**只有位置错了**。
> **光照门能证明"阴影和明度对"，证明不了"东西在正确的位置"。**
> 位置正确性只能靠与基准**逐物体比对**。

### 5.4 成本必须在 ② 就摆上桌

制作路线确认时说明资产与执行成本。下表区分通用约束和历史样本，当前工期仍按实际资产、设备与短段测试估计：

| 项 | 事实 |
|---|---|
| 3D 资产 | 产品纹理精度的**天花板由 3D 资产决定**，不由本路线决定；**AI 生 3D（Tripo 类）同样无法准确还原细节纹理** |
| ⑥ 的形态 | **只出场景图**，画面里不能有产品 |
| ⑦ 的渲染耗时 | 历史97帧样本在当时GPU与场景设置下每帧90–131秒，总计约2.5–3.5小时；不能据此估算新项目。当前用短段试渲核对设备、采样、输出和预计工期 |
| 光照 | AI 场景视频**必须全段连续**，否则合成后光影穿帮 —— 原文："**比产品漂移更刺眼**" |
| 可跟踪性 | 相机求解需要可靠的静态参照，可来自画面其他区域；产品区域可以遮挡，但需另做遮罩、深度与接触关系验证 |
| 手 / 人拿产品 | 按镜头选择实拍matte、rotoscope、深度遮罩或3D重建；复杂形变与接触阴影需单独评估，不把遮挡直接等同于必须建3D手 |

### 5.5 混合路线的额外约束：跨路线产品身份一致

按镜混合时，**AI 生成的产品**（A 镜）与 **Blender 渲染的产品**（B 镜）必须在同一支片子里
看起来**是同一个东西**。做法：

- ③ 的**产品母版卡是两条路线的共同约束** —— 不是只给 AI 用，也不是只给 3D 用
- 产品身份锚点（轮廓 / 比例 / 颜色 / 材质 / 不可替换细节）在两条路线上都要逐条对照
- 两条路线各自出片后，做一次**并排比对**：把 A 镜的产品与 B 镜的产品放在同一屏上看
- 发现不一致时，让**内容漂移最小的一方让路** —— 改 3D 材质/光照去匹配 AI，或改 AI 提示词去匹配 3D

> 混合路线还需核对跨路线身份、光照、遮挡、版本与组接成本；是否比全片3D合成更省，以当前镜头和真实测试为依据。

### 5.6 逐镜判定：什么时候该走哪一档

初期讨论时问这 5 个问题就能定：

| 问题 | 若"是" |
|---|---|
| logo / 丝印 / 纹理需要逐像素可辨吗？ | 相关镜走 B，或改拍法避开特写 |
| 有现成的高保真 3D 模型吗？ | 没有 → 路线 B 成本大增，且 Tripo 补不上纹理 |
| 需要产品特写的镜有几支？占比多少？ | 少 → **混合**；多 → 全片走 B |
| 有手 / 人拿产品的镜头吗？ | 有 → 该镜优先"实拍手部 + AI 场景替换" |
| AI 场景视频能保证光照全段连续吗？ | 不能 → 先解决生成条件，否则合成必穿帮 |

方法与脚本（`track_camera2.py` / `align_world.py` / `place_product.py` / `check_position_gate.py` 等）
全部在 `blender/modules/20-composite.md`，本 skill 不重述。

---

## 6. 工作模式

### 模式 A：新项目
用户给需求 / 产品名，未检测到项目文件夹或 `pipeline_state.md`。
1. 按 `conventions/modules/20-production-projects.md` §1 创建标准文件夹结构；
2. 从 `project-conventions/assets/templates/` 逐个点名复制初始化模板到 `00_SPEC/`
   （**不要只按目录去找，否则容易漏建**）；
3. 填写 `project_spec.md`、`pipeline_state.md`、`decisions.md`、`brief.md` 初值；
4. 从关卡 ① 开始。

**设计契约**模板由本 skill 提供：`assets/video/product-video/templates/design_spec.md.template` →
`01_DOC/<品牌>_<产品>_设计契约_V<N>.md`（② 视频设计时复制）。
它含三段：**画幅**（定死）、**产品保真等级与制作路线**（② 锁 + ③ 回检，见 §5.1）、**风格契约**。

### 模式 B：恢复续作
检测到 `pipeline_state.md`，或用户说"继续上次的项目"。
0. **先跑校验**（不要跳过）：
   ```
   python <conventions>/scripts/production/validate_state.py <项目根目录> --schema product-video
   ```
   出现 `[BLOCK]` 说明上次收尾漏了落盘（或状态与产物已不一致）——**先把状态文档改成与产物一致，
   再继续**，否则会从错误的起点出发。
1. 按上文布局边界读取唯一project_spec（v2为../DOCS，旧为00_SPEC），再读Agent的pipeline_state和decisions；
2. 确认当前阶段、已锁定内容、下一步唯一动作；
3. 从"下一步唯一动作"继续，不重做已确认关卡。

---

## 7. 状态与落盘

**规则本身不在此重述**，一律遵循 `conventions/modules/20-production-projects.md`：

| 事项 | 归属 |
|---|---|
| 目录骨架、命名、版本化 | `conventions/modules/20-production-projects.md` §1 |
| 四个状态文档的分工与 `pipeline_state.md` 契约 | `conventions/modules/20-production-projects.md` §2 |
| 六条落盘铁规则（同轮收尾 / 最后更新时间 / 不越权代改 …） | `conventions/modules/20-production-projects.md` §3 |
| 门记录格式与汇总 | `conventions/modules/20-production-projects.md` §4 |
| 本项目管线专属目录清单与关卡 schema | `conventions/scripts/production/schemas/product-video.json` |

### 本管线专属：关卡 → 落盘映射

| 关卡 | 产出 | 落盘 | 同步更新 |
|---|---|---|---|
| ① 需求梳理 | 需求理解文档 | `01_DOC/<品牌>_<产品>_brief_V1.md` + `00_SPEC/project_spec.md` | `pipeline_state.md` |
| ② 视频设计 | 脚本 + 设计契约（画幅 / **制作路线** / 风格） | `01_DOC/<品牌>_<产品>_设计契约_V1.md`（脚本并入 ④ 的**分镜脚本**） | `decisions.md` |
| ③ 产品资产锁定 | 产品资产母版卡 | `04_ASSETS/PRODUCT/product_master_V1.md` | `decisions.md` |
| ④ 镜头设计 | 分镜文档（含分段规划） | `01_DOC/<品牌>_<产品>_分镜脚本_V1.md` | `decisions.md` |
| ⑤ 分镜提示词 | 关键帧提示词 + 视频提示词 + `gates.json` | `01_DOC/<品牌>_<产品>_分镜提示词_V1.md` | `decisions.md`（提示词版本变更各记一条） |
| ⑥ 分镜图生成 | 分镜图 + 每张关键帧的门记录 | `02_PROJ/aigc/images/` + `03_QC/Doc/` | `pipeline_state.md` |
| ⑦ 视频生成 | 视频片段 + 每段 POST 门记录（粗剪后 SEQUENCE 门） | `02_PROJ/aigc/video/` + `05_OPS/` | `pipeline_state.md` |

### 新 Agent 接手流程

0. 跑 `validate_state.py`（有 `[BLOCK]` 先修状态）→ 1. 读 `project_spec.md`（项目是什么、锁定了什么）
→ 2. 读 `pipeline_state.md`（做到哪、下一步）→ 3. 读 `decisions.md`（为什么这么定）
→ 4. 读最新版 01/02/03（继续上游）→ 5. 从"下一步唯一动作"继续。

---

## 8. 验收

- 项目文件夹存在且符合 `conventions/modules/20-production-projects.md` §1 的骨架；
- 每道确认关卡都有对应 spec 落盘，`pipeline_state.md` 与实际情况一致；
- **`validate_state.py <项目根目录> --schema product-video` 无 `[BLOCK]`**（退出码 0）；
- 画幅 / 风格 / **制作路线** / 产品母版被所有下游引用且未漂移；B 或混合时，受影响镜的 ⑤ 确为"无产品"、
  ⑥ 确为"仅场景图"；混合路线的 **A 镜与 B 镜产品身份已并排比对**（见 §5.5）；
  分段规划与段边界类型明确，尾帧续接只在连续镜头段间使用；
- **每一张关键帧、每一段视频都有对应的门记录**，`03_QC/Doc/scorecard_index.md` 已汇总最新分数，
  **没有带 blocker 却已放行的记录**；`00_SPEC/gates.json` 的 `reasoning_gate.status` 为 `passed`；
- 项目迁移后，仅凭 `00_SPEC/` 的状态三件套（`project_spec` / `pipeline_state` / `decisions`）即可恢复制作。

