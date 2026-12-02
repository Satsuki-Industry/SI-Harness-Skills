
# prompt-compiler · 提示词编译台

> **本 skill 是 Harness Capability 层的「提示词编译族」聚合入口。**
> 图像、视频与图像修复的提示词按目标进入内部模块。
>
> **守则（决定什么能进来）**：只吸收**「怎么写提示词」**；
> 不吸收**「写什么」**（风格选择、画幅决策、剧本与美术设计）与**「谁去执行」**（实际出图出片、付费重试）。
> 违反这条守则，本 skill 就会退化成杂物间。

本入口与模块中的资源裸路径相对本Skill根目录；其他Skill的资源以其名称限定，Markdown链接相对所在文件。

---

## 0. 边界（先读，避免误触发）

| 含 | 不含 |
|---|---|
| **视频生成**提示词：平台适配、首尾帧、声音口型、续接 | **通用大模型**系统提示词、业务与文案提示词、Agent 与工具提示词 |
| **图像生成**提示词：关键帧 / 电影感 / 三联镜头 / 画幅适配 / 反 AI 质感；**通用图像**（电商 / 海报 / 品牌 / UI / 信息图 / 建筑 / 插画 / 角色 / 古风 / 出版物…） | **选风格与定画幅**（那是设计决策）→ `film-design/modules/50-cinematic-style.md` |
| **图像修复**提示词：去噪点伪影塑性、同时锁构图与身份 | **实际图像执行** → `media-generation/modules/images/10-image-production.md`；视频生成执行 → 当前生成平台 |
| 提示词的决策顺序与约束自洽性验证 | **重写剧本 / 分镜 / 美术设计** → `film-design/modules/10-directing.md`、`film-design/modules/20-art-direction.md` |
| 对已有提示词的诊断与压缩 | **臆造**平台参数；把"更漂亮"当作质量提升 |

> ⚠️ 本 skill 的 description 覆盖三类目标，触发面天然偏宽。
> **进来后第一件事是 `00-reasoning` 的第 0 步：判目标类型**；不属于上述三类就**直说"不适用"**，不要硬套。

---

## 1. ★ 必经模块：`modules/prompting/00-reasoning.md`

**任何分支动手之前，先读 `modules/prompting/00-reasoning.md`。** 这是硬规则，不是建议。

理由：它给出写作的**决策顺序**（**判目标类型** → 定意图 → 定起终点与证据 → 分配变化 → 建过程 →
选观察方式 → 推演与验证 → 写正文 → 成稿复核），并负责**约束自洽性检查**。
该顺序**跨目标通用**（视频 / 图像 / 图像修复都适用）；视频专有的运镜、首尾帧、景别等检查
已**下沉**到对应视频模块，由它指路。
跳过它直接照平台格式填字段，正是"提示词没逻辑"的根因。

> 该模块同时是管线**提示词门**（`gates.json` 的 `reasoning_gate`）的依据提供者：
> 进 ⑥⑦ 生成前，`reasoning_gate.status` 必须为 `passed`，其 `skill` 字段记
> `"prompt-compiler#00-reasoning"`。
> ⑥⑦是相应视频管线的阶段编号；独立提示词任务只做编译和检查，不为此创建主项目或门文件。

---

## 2. 一级路由：任务 → 读哪些模块

模块横跨**三条轴**，所以一个任务常需读 **2 个**模块（目标 + 关注点）—— 这是设计如此，不是冗余。

| 任务 | 读哪些模块 |
|---|---|
| **任何提示词任务的第一步** | **`00-reasoning`（必经）** —— 先判目标类型 |
| 目标类型**不明** | 先读 `00-reasoning` 的第 0 步；判不出来就问用户，不要默认套某个平台 |
| 投给 **Seedance / Higgsfield Seedance** | `00` + `10-seedance` |
| 投给 **MiniMax H3**（T2VA / I2VA / FL2VA / L2VA / Ref2VA） | `00` + `11-h3` |
| 投给 **GPT Image 系列**（含 GPT Image 2 / 2.5 / 1.5 / 1 / mini）、ChatGPT 生图或图像编辑 | `00` + `12-gpt-image` + 对应图像目标模块 `30` / `31` / `32`；普通定向编辑走 `32`，已诊断缺陷修复走 `31` |
| 给了**首帧 / 尾帧**参考图，或要关键帧转视频、图片动画 | `00` + `20-first-last-frame` +（目标平台模块） |
| 涉及**对白 / 中文口型 / 旁白 / 环境声 / 拟音 / 音乐** | `00` + `21-audio` +（目标平台模块） |
| **继续上一段 / 段间续接 / 尾部修复** | `00` + `22-continuity` +（目标平台模块） |
| 投给**图像生成模型**：关键帧 / 电影剧照 / 三联叙事 / 横竖屏 | `00` + `30-image-keyframe`（风格与画幅决策来自 `film-design/modules/50-cinematic-style.md`） |
| **图像修复**提示词：去噪点伪影、保构图与身份 | `00` + `31-image-repair` |
| **投给图像生成模型**：电商主图 / 海报 / 品牌 / UI / 信息图 / 建筑 / 摄影 / 插画 / 角色 / 场景 / 古风 / 出版物（**非影视关键帧**） | `00` + `32-image-general`（先按它的一级路由定领域） |
| 只做**诊断**：提示词没逻辑、约束冲突、想压缩 | 通常只需 `00-reasoning` |

---

## 3. 模块清单

> **编号规则：十位是轴，个位是轴内序号。**
> `00` 方法层（必经）· `1x` 平台轴 · `2x` 关注点轴 · `3x` 目标轴·图像。
> 新增模块归入已有轴，**不要另起一个新的十位**。

| 模块 | 轴 | 职责 | 按需读取 |
|---|---|---|---|
| `modules/prompting/00-reasoning.md` | **方法层（必经）** | 决策顺序、物理与约束验证、失败归因、成稿复核 | `references/prompting/reasoning/physical-checks.md`（运镜/光影/接触/转场/构图锁定的推演）、`validation.md`（失败归因与对照实验）、`cases.md`（信息取舍与控制粒度） |
| `modules/prompting/10-seedance.md` | 平台轴 | 编译为 Seedance / Higgsfield 提示词：参考绑定、首帧占位、站位视线、光学结果、灯光方向、动作物理、时间段；清除旧标签与上下文污染 | `references/prompting/seedance/shot-and-reference-locks.md`（漂移风险）、`optics-physics-lighting.md`、`platform-output-profile.md`（平台语言与输出结构）、`test-prompts.json` |
| `modules/prompting/11-h3.md` | 平台轴 | MiniMax H3 五种输入模式；base 模式三段结构；Ref2VA 六段结构与参考标签一致性 | `references/prompting/h3/base-en.txt`（T2VA/I2VA/FL2VA/L2VA 完整结构）、`ref-en.txt`（Ref2VA 标签规则与保持性分析） |
| `modules/prompting/12-gpt-image.md` | 平台轴 | GPT Image 系列生成/编辑：版本与通道识别、参考分工、精确文字、局部修改、多格/独立图区分、正文与设置分离；不替代图像目标模块 | `references/prompting/gpt-image/model-profiles.md`（型号/参数/规格与来源冲突）、`references/prompting/gpt-image/prompt-patterns.md`（原创结构示范，勿抄内容） |
| `modules/prompting/20-first-last-frame.md` | 关注点轴 | 把参考图当时间边界；先锁不变量，再设计首帧到尾帧唯一、连续、物理可信的变化路径 | `references/prompting/first-last-frame/motion-physics.md`（水/火/烟/风/衣物等环境动态的因果链）、`examples.md`（**结构示范，勿抄内容**） |
| `modules/prompting/21-audio.md` | 关注点轴 | 对白、中文口型、旁白、环境声、拟音、音乐节拍、音频参考角色；诊断错人说话与口型不同步 | 正文自足，无 references |
| `modules/prompting/22-continuity.md` | 关注点轴 | 依据**真实**已接受视频或尾帧续接下一段；记录实际尾态、续接深度；漂移即重锚 | 正文自足，无 references |
| `modules/prompting/30-image-keyframe.md` | 目标轴 · 图像 | 把 `film-design/modules/50-cinematic-style.md` 的电影判断（画幅 / 观众位置 / 主辅风格 ID / 视线流量 / 色彩命题 / 成像介质 / 三联节奏）编译为 1 或 3 幅**目标画幅**的完整图像提示词 + 精简负面约束 | `references/prompting/image-keyframe/anti-ai-film-frame.md`（反 AI 质感的负面约束规则） |
| `modules/prompting/31-image-repair.md` | 目标轴 · 图像修复 | 把诊断结论（保留—削弱—重建分级、最低必要强度路径）编译为**图像修复提示词**，同时锁构图、身份、数量、文字与品牌元素 | `references/prompting/image-repair/prompt-templates.md`（诊断 / 低强度增强 / 受控重建等模板） |
| `modules/prompting/32-image-general.md` | 目标轴 · 图像（通用） | **通用图像与定向编辑**（非影视关键帧）的领域路由：电商 / 海报 / 品牌 / UI / 信息图 / 建筑 / 摄影 / 插画 / 角色 / 场景 / 古风 / 出版物 / 其他，13 域各带必锁项与避坑；用途前置、结构优先、文字分精确/占位/无文字、主体可观察；散文版与结构版（JSON）的分流 | `references/prompting/image-general/domain-index.md`（13 域必锁项与坑） |

---

## 4. 模块间的共同纪律

1. **从差异推导，不从范文扩写。** `20` 的 `examples.md` 是**结构示范**，标注"勿抄内容" ——
   只学参考绑定、事件顺序与表达方式，不迁移角色、场景、参数或负面词。
2. **不改写上游设计。** 本 skill 是编译阶段：已批准的分镜、美术、空间、动作、情绪设计都**不动**。
   需要改就回到对应关卡开决策记录。
3. **结论强度必须标注**：区分用户反馈 / 直接观察 / 理论推断 / 对照实验。
   **不可兼容的方案不得标为"已验证可执行"。**
4. **加载预算**：单次任务所有协作模块合计最多读 **1–2 个 reference 文件**；
   相关子技能各最多加载一次，同一上下文已读且未变化时不重读。
   优先级：当前阻碍决策的规则 > 平台表达校准 > 结构示例。
5. **平台能力未核实时不臆造参数。** 缺什么就标"待确认"。
6. **只编译，不设计，不执行。** 风格选择、画幅决策、剧本与美术设计由上游能力产出；
   实际出图出片与付费重试由执行 skill 负责。本 skill 两者都不做 —— 见 §0 的守则。

---

## 5. 能力契约（Harness 架构）

> 本 skill 是 Harness **Capability 层**的成员。编排（什么时候做、做完交给谁）由 Pipeline 层负责；
> 目录骨架、命名、落盘与状态由 `conventions/modules/20-production-projects.md` 负责。本 skill 只负责「这件事怎么做才对」。

| 项 | 内容 |
|---|---|
| **加载时机** | 提示词编译能力 · 生成前加载（**所有提示词任务的入口**） |
| **被哪条管线调用** | `pipelines/modules/video/product-video.md` 的**视频提示词分支**：⑤ 分镜提示词阶段产出（落 `01_DOC/<品牌>_<产品>_分镜提示词_V<N>.md`）→ ⑦ 视频生成投喂与复检；图像与修复提示词**可独立触发**，不必走完整流水线 |
| **可独立触发** | 是 —— 见 frontmatter 列出的全部触发短语（视频 / 图像生成 / 图像修复三类） |
| **不负责** | 选风格与定画幅（`film-design/modules/50-cinematic-style.md`）；重写剧本 / 分镜 / 美术设计（`film-design/modules/10-directing.md`、`film-design/modules/20-art-direction.md`）；实际图像执行（`media-generation/modules/images/10-image-production.md`）与视频生成执行（当前生成平台）；通用系统提示词、业务与文案提示词、Agent 与工具提示词 |

### 输入
**视频**：已批准的分镜 / 资产 / 空间 / 动作 / 情绪 / 声音方案；目标平台与输入模式；参考素材编号；
首尾帧参考图（如适用）；实际已接受视频或尾帧（续接时**必须实际查看**）
**图像**：影视关键帧继承 `film-design/modules/50-cinematic-style.md` 的电影判断；通用图像及定向编辑继承当前用途、布局、文字、身份与风格要求，按 `modules/prompting/32-image-general.md` 编译，不强制先做电影风格设计。需要保真的对象使用已批准资产母版与实际参考图。GPT Image 系列再叠加 `modules/prompting/12-gpt-image.md`；型号、界面/工具、基准图与参考职责按实际输入交接。
**图像修复**：待修图 + 诊断结论（保留—削弱—重建分级、最低必要强度路径）+ 上游锁定的构图 / 身份 / 数量 / 文字基准

### 输出
一份可直接复制投喂的提示词（视频 / 图像）或修复提示词 + 必要的参考映射；
**未解决的冲突必须显式说明**，不得掩盖

### 不动项
- 不改上游已锁产物：画幅 / 风格契约、产品身份锚点、已过门的关卡结论
- **编译阶段禁止改写剧本 / 美术 / 空间 / 动作设计；不重新选风格、不重新定画幅**
- 图像修复**不得改写设计**：不改镜头目的、构图、身份、数量、动作、主色、光照方向
- 不把用户此前提供用于讨论的提示词当作范文、少样本或成功依据
- 不把"更漂亮"当作质量提升；内容漂移即失败

### 自检项
1. **目标类型已判定**（视频 / 图像生成 / 图像修复）；不属于这三类时已明说"不适用"
2. 已通读 `00-reasoning` 并走完决策顺序，未跳过约束自洽性检查
3. 目标平台已明确；平台能力未核实的参数**未臆造**
4. 变化归属已分清，未用"完全锁定"混为一谈
5. 参考绑定角色明确；参考标签跨章节一致（H3）；图像提示词已写入目标画幅
6. 修复类：保留项未被改动，改动幅度为最低必要强度
7. 结论强度已标注；不可兼容的方案**未**标为"已验证可执行"

### 规范关系
- 落盘位置、命名、state 契约：遵循 `conventions/modules/20-production-projects.md`，本 skill **不重述**
- 本 skill 的 `00-reasoning` 模块是管线**提示词门**的依据提供者；
  **门的状态字段格式由 `conventions/modules/20-production-projects.md` §3.3 定义，门的通过线由 Pipeline 层定义**
- 若本 skill 需要偏离 `conventions/modules/20-production-projects.md`，必须显式写 `override: project-conventions §X —— 原因`
