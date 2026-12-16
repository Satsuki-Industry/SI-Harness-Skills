
# 制作工程规约

本模块规定制作工程的目录、命名、版本、状态和证据要求。专项验收条件见[规约索引](../SKILL.md)。管线安排调用和返回，专业能力提供执行方法，主 Agent 负责状态与结果。

其他模块应引用本规约，不得重复定义。确需偏离时，按第 7 节声明 `override`。

---

## 0. 适用范围

新建或恢复制作项目、确定产物路径与版本、更新状态与决策、登记质检结果或核对磁盘产物时，须执行本规约。只需单项技术方法时，直接调用相应能力。开发项目适用[软件项目规约](30-software-projects.md)。

### 0.1 责任范围

主 Agent 维护受托范围内的状态与证据，负责验收及整合。按[公共约定](00-common.md)使用原生子代理，不按专业名称建立独立角色或写入权限。自审记录为 `self`，子代理复核不自动构成独立审查。历史字段见 §5。

---

## 1. 制作工程布局

新建非开发项目采用 ASCII 路径。共享资料放在容器根的共享目录，人工与 Agent 分别维护各自的工作区。新建项目以本节结构为准，旧目录仅用于兼容读取。

```text
project-name/
├─ README.md          navigation and explicit layout marker
├─ DOCS/              shared adopted requirements, design and reviews
├─ DELIVERABLES/      published versions and handover packages
├─ ASSETS/
│  ├─ PRODUCT/       shared approved product masters and print sources
│  ├─ REF/           shared reference inputs
│  └─ RES/           shared reusable models, textures and resources
├─ HUMAN/            human projects and exports, freely organized
└─ AGENT/            Agent-owned audit and task-state root
   ├─ 00_SPEC/
   ├─ 01_DOC/
   ├─ 02_PROJ/
   ├─ 03_QC/
   ├─ 05_OPS/
   └─ _work/
```

| 范围 | 归属及限制 |
|---|---|
| `DOCS/` | `DOCS/project_spec.md` 是共同要求的唯一权威，须可直接读取。本目录也存放已采用设计和评审结论。草稿留在工作区，不另建可独立修改的共同规格副本。 |
| `ASSETS/` | `PRODUCT/` 保存产品母版与印刷源，`REF/` 保存参考，`RES/` 保存可复用素材。不得将整库复制至 `HUMAN/` 或 `AGENT/`。 |
| `DELIVERABLES/` | 只存放已发布版本及交接包，注明用途、来源和可编辑制作源；不得镜像全部工作输出。发布指针见 §2.1。 |
| `HUMAN/` | 人工自行组织。仅按授权读取或引用，不审查其命名、版本、阶段、时间戳或目录结构。 |
| `AGENT/` | 仅检查受托工作。先在本区生成候选；获准后另存新版本到共享区，只登记实际变更，不覆盖唯一母版。 |

根 `README.md` 仅作导航，不复制状态表。共享区与人工区不参加 Agent 全树检查；仅核对本轮引用的输入。使用[只读索引](../scripts/production/workspace_scope.py)时，默认仅列有限深度和数量的文件名与类型，不读取内容哈希或写入人工文件。索引截断或陈旧不证明人工工作缺失。

### 旧布局兼容

旧单根及旧中文双区保持原路径。旧共同规格在 `00_SPEC/project_spec.md`，文档和资产分别按原布局读取 `01_DOC/`、`04_ASSETS/{PRODUCT,REF,RES}/`。不得因目录名称相似而套用 v2 或迁移原件。

### Blender 工程版本（新旧布局通用）

1. 每项任务仅在 `02_PROJ/blender/` 根部保留一个当前工程，文件名须含版本号，例如 `S5_Track_V4.blend`。
2. 升版时应归档旧版，不得覆盖。例如，V5 保留在 `blender/`，V4 归入 `S5_Track_IP/`。参数对照、窗口扫描及试验解算等过程文件直接存入对应的 `_IP/` 目录。

### 1.1 目录编号

编号仅表示受管顶层目录的类别，不表示阶段或子目录顺序。阶段顺序见 `00_SPEC/pipeline_state.md`。管线差异由 `stages`、`qc` 和 `artifact_placement` 声明（§1.6，D-006）。

| 类别 | 受管内容 |
|---|---|
| `00_SPEC/` | 主状态、技术架构、决策、门记录与按日过程记录（§2） |
| `01_DOC/` | 工作草稿；旧项目沿用既有文档位置 |
| `02_PROJ/` | 按工具区分：`aigc/images/`、`aigc/video/`、`blender/`、`tripo/<object_id>/`。配套 CSV、JSON 随工程保存。 |
| `03_QC/` | 门记录、证据及质检工具（§4） |
| `04_ASSETS/` | 仅用于旧布局；v2 使用容器的 `ASSETS/` |
| `05_OPS/` | 工作渲染、视频、序列帧及通道图；v2 不作为发布域 |

### 1.2 命名规则

**受管顶层目录**（不含容器共享区与人工区）

| 规则 | 说明 |
|---|---|
| 目录名 | 须匹配 `^\d{2}_[A-Z][A-Z0-9]*$`：两位数字、下划线及以大写字母开头的类别代号 |
| 类别代号 | 见 §1.1。新增类别须先核准并更新 schema，再建目录 |
| 自由区 | `_` 前缀与 `_IP` 后缀目录的适用范围见 §1.5 |

**文件**

| 规则 | 说明 |
|---|---|
| 分隔符 | 一律 `_`（下划线）。**禁用空格**（含中文空格）、禁用 `-` 与 `.`（扩展名除外） |
| 版本号 | `<名称>_V<N>`，**大写 V**、N 从 1 起、**无前导零**（`_V1` `_V2` `_V3`） |
| 任务名 | `<镜头名>_<类别名>`，如 `S5_Track`、`S1_Layout`。镜头名 `S` + 数字，**不补零**（`S5` 不写 `S05`） |
| 过程归档夹 | `<任务名>_IP/` —— 该任务的**旧版本 + 过程文件**（§1.5 的自由区） |
| 门记录 | `gate_<门名>_V<N>.md` |
| 日期 | 一律 `YYYY-MM-DD`；时间戳一律 `YYYY-MM-DD HH:MM` |
| 禁止 | 空格、`final`/`最新`/`new`/`副本`/`最终版` 这类无版本语义的词；嵌套同名目录 |
| 忽略 | `*.blend1`（Blender 自动备份）不入规范、不做版本管理 |

**路径与词表**

1. 新目录与文件名限 ASCII 字母、数字、下划线、连字符及点。项目容器可含连字符；产物的字段分隔、版本、扩展名及日期仍按上表。不得使用空格、Windows 保留字符或设备名、尾随点及越界路径。正文、显示名和对象备注可使用中文。
2. 调用插件前核对完整绝对路径，包括父目录和用户名。相对路径或目录链接不能保证兼容。旧中文原件不得自动改名或搬迁。确需兼容副本时，须获授权并在可写 ASCII 根保留来源。
3. Blender 类别名首字母大写：`Layout`、`Track`、`Light`、`Comp`、`Final`。`Final` 仅为类别名，不代替版本号。示例：`S5_Track_V4.blend`。
4. 渲染文件须带任务名前缀，以 `_` 分隔任务名、通道和对象或帧号，如 `S5_Track_RGBA_0170.png`。通道保留 `RGBA`、`IDPASS`、`Cryptomatte`、`Texmatte` 的大小写；`阴影捕捉` 为旧名。新增类别及通道须先登记，不自行翻译旧标识。
5. `00_SPEC/journal/` 下的日期日志和 `decisions.md` 为追加记录，按日期或条目 ID 定位，不加 `_V<N>`。

### 1.3 首次创建项目

1. 新制作项目使用 ASCII 项目容器。根 `README.md` 前 4096 字符须包含 `<!-- layout: shared-project-v2 -->`。此标记只声明布局；无标记的存量项目沿用原布局，不因存在 `DOCS/` 而迁移。
2. 按实际需要建立 `DOCS/`、`ASSETS/`、`DELIVERABLES/`、`HUMAN/` 和 `AGENT/`。下文的工程、质检、Agent 状态与临时文件路径相对 `AGENT/`。已采用的文档引用 `../DOCS/`，共享资产引用 `../ASSETS/`，已发布成果引用 `../DELIVERABLES/` 内的版本文件或非空包。
3. 仅在新任务视图中将旧模板的 `04_ASSETS/` 映射为 `../ASSETS/`。范围工具的 `--render-template <template-file>` 只向标准输出渲染副本。不得修改旧 schema、历史项目或原模板，不在 `AGENT/` 建立共享副本。

局部任务沿用明确指定的目录，不初始化完整项目。按下表逐项选择模板。主状态采用所属流程指定的模板，不得用产品视频模板替代其他流程。

| 模板 | 复制为 |
|---|---|
| `assets/production/templates/project_readme.md.template` | 容器根`README.md`，保留v2布局标记和导航，不复制执行状态 |
| `assets/production/templates/project_spec.md.template` | 新v2：`../DOCS/project_spec.md`；旧布局：`00_SPEC/project_spec.md` |
| `assets/production/templates/pipeline_state.md.template` | 产品视频的 `00_SPEC/pipeline_state.md`；其他流程使用其专项模板 |
| `assets/production/templates/decisions.md.template` | `00_SPEC/decisions.md` |
| `assets/production/templates/brief.md.template` | 新v2采用稿：`../DOCS/Brand_Product_Brief_V1.md`；草稿保留`01_DOC/`，旧中文命名只作兼容 |
| `assets/production/templates/qc_gate_record.md.template` | 每次过门时复制为 `03_QC/Doc/gate_<门名>_V<N>.md` |
| `assets/production/templates/qc_scorecard_index.md.template` | `03_QC/Doc/scorecard_index.md` |

仅在实际需要时建立工程、证据、输出和 `<任务名>_IP/` 目录。未指定门状态模板时，首次过门按 §3.3 创建 `gates.json`；有专项模板时以专项为准。主状态标记见 §2.1。

### 1.4 产物归属与保护

| 类型 | 位置与版本 | 引用及保护 |
|---|---|---|
| 发布交付 | 按实际布局登记（§2.1），冻结版本及依赖 | 默认保护，销毁已发布版须另行取得明确授权 |
| 正式产物 | 按 §1.1 和 §1.3 存放。未被引用的同轮候选可按授权替换，跨版本只新增 | 可登记为阶段成果或门证据，引用后不得覆盖 |
| 工作产物 | 按 §1.5 就近存放；无明确归属时用 `_work/` | 保留活动检查点。采用的依赖须升格或明确保护。清理见 §3.4 |

**归属与引用要求：**

1. `pipeline_state.md` 须以唯一的 `最终交付物` 字段登记当前版本，按 §2.1 核对其实际相对路径。新 v2 只登记已发布的成果；旧布局按原 schema 读取。工作输出、制作源及人工原件不自动发布。
2. 工程、正式证据与试验文件应分别存放。作为交付或 `gates.json` 的 `evidence` 引用时，先冻结或升格到正式位置，确保可复验。
3. 仍须在原位置使用的工作依赖，应在任务记录或规划器 `--keep` 中明确保护。不得删除引用来隐瞒依赖；依赖保留不代表阶段验收通过。

### 1.5 过程目录（自由区）

- **任务内**：将旧版本及试验结果放入同级 `<任务名>_IP/`，例如 `02_PROJ/blender/S5_Track_IP/` 或 `03_QC/Evidence/Track_IP/`。
- **无归属**：跨任务临时结果放入 `_work/`。既有 `_raw/` 保留原件，不因目录命名自动清理。
- **豁免范围**：任意层级的 `_` 前缀或 `_IP` 后缀目录不参与编号、状态新鲜度与正式产物落位检查。豁免不授予删除权。未完成或高风险任务须保留可用检查点。设计依据：D-001。

### 1.6 目录与产物声明

`scripts/production/schemas/<管线>.json` 的 `doc_dirs` 声明受管顶层目录（校验项 C10）。应双向核对实际目录与声明，分别报告未声明的目录及缺失的目录。

1. 启动项目前按目标结构维护 schema。不得将未经核准的实际目录加入 `doc_dirs` 以消除告警。
2. 确需新增类别时，先更新 schema，再登记 `D-00N`，最后建立目录。C10b 按 §1.2 核对目录名，不要求类别与关卡一一对应。
3. `artifact_placement` 按扩展名声明非自由区的允许位置，可使用顶层目录名、相对路径前缀或 glob。
4. 多阶段共用目录时，用 `stages[].artifacts` 区分产物模式。旧布局示例：`01_DOC/*_分镜脚本_V*.md`。不产生文件的阶段可声明 `[]`，须以 `artifacts_note` 说明理由。

> 设计依据：D-002。

---

## 2. 状态文档契约

| 记录 | 位置 | 用途 |
|---|---|---|
| `project_spec.md` | v2：`../DOCS/`；旧：`00_SPEC/` | 目标、非目标、成功标准、画幅、风格及身份等约束 |
| `Architecture.md` | `00_SPEC/` | 技术结构、依赖、关键参数及已否决方案 |
| `pipeline_state.md` | `00_SPEC/` | Agent 受托范围内的唯一主状态 |
| `decisions.md` | `00_SPEC/` | `D-00N` 决策链、取舍及否决原因 |
| `gates.json` | `00_SPEC/` | 可机检的门状态和证据引用，不另立主状态 |

### 2.1 `pipeline_state.md` 是Agent受托范围内的状态权威

**必须包含**（缺一即视为状态文档不合格）：

```
最后更新：YYYY-MM-DD HH:MM
当前阶段：<关卡号与名称>
最终交付物：<当前版本的唯一相对路径；未发布时填“未产出”>
已完成关卡：<勾选清单，用 - [x] ① 需求梳理 形式>
待确认项：<列表；没有就写"无">
文档版本：project_spec V<N> / 设计契约 V<N> / brief V<N> / 分镜脚本 V<N>
下一步唯一动作：<一句话，必须是单数>
```

顶部须有管线标记 `<!-- pipeline: <管线名> -->`。`最终交付物` 只定位本轮受托交付；不代表人工最终成片、全部项目成果或业务验收通过。

- **v2**：以 `AGENT/` 为基准，明确发布后填 `../DELIVERABLES/Asset_V2.glb` 或 `../DELIVERABLES/Package_V2/` 等实际文件或非空版本包。不得指向根目录、空包、链接、工作工程或 `05_OPS/`。未发布填 `最终交付物：未产出`，不以其他版本替代。
- **旧布局**：沿用原 schema 的交付范围，例如 `02_PROJ/blender/Asset_V1.blend` 或 `05_OPS/Video_V1/`。不得因 v2 规则迁移旧成果。

未同步的人工工作不要求全量补录。用户声明结项、Agent 阶段状态与各门结论分别记录。旧待办或人工新导出均不触发复工，也不得据此补签验收。

> 设计依据：D-003。

### 2.2 关卡编号由管线声明，且必须一致

管线、状态模板与 schema 的阶段编号和名称须一致。已登记的编号不得插入 `②.5` 等中间阶段；子任务返回原阶段。

### 2.3 状态与产物必须一致

状态须与实际采用的产物、版本和证据一致。发生变更时，按 §3.1 同步记录。

### 2.4 旧协作架构的兼容边界

`video-agent-division` 的阶段角色、写权和交接协议仅作历史读取（§5），不用于新任务。

---

## 3. 写入与保留

### 3.1 写入要求

1. **阶段顺序**：未满足当前流程的前置条件时，不得进入依赖节点。发生冲突时先登记问题，不越权修改。
2. **同轮同步**：产物变化后，须在本轮汇报前更新 `pipeline_state.md` 或 `decisions.md`，同步实际版本与证据，不得延至下一轮。
3. **决策记录**：以下事项须立即追加 `D-00N`，相关待决内容同步至主状态，不等阶段结束：
   - 场景、风格或配色方向改变；
   - 方案被否决，须列明对象和原因；
   - 产品身份或表面文字确认、变更；
   - 单镜关键帧或视频定稿。
4. **时间戳**：本轮实际修改且获准写入的主状态或共同规格须注明 `最后更新：YYYY-MM-DD HH:MM`。缺失时视为未完成记录。不得刷新未变更文件的时间戳以通过校验。
5. **核验**：制作写入结束及续作前执行 §6.1 校验，核对原始输入、实际产物和人工或外部完成范围。必要共同规格不可读、证据缺失或交付定位无效时，保留阻塞并列出下一步；即使仅为 `WARN` 也不得推进。
6. **如实登记**：计划不记为已完成，未知项列入待确认。仅在状态确有误、有证据且获准时更正并复验。不得用空副本、目录或状态改写掩盖缺失。只读审阅和结项复盘原样报告 `BLOCK` 与 `WARN`，不修改项目或恢复生产。

### 3.2 版本化只新增（文件与目录同规）

被提示词、生成记录或决策引用过的版本**永不原地覆盖**。返修产出 `_V<N+1>`，保留 `_V<N>`。

- 文件：`<名称>_V<N>.<ext>`；
- 目录：每轮使用 `<任务名>_V<N>/`，保留已引用的旧版本。v2 的 `05_OPS/` 为工作输出目录；发布目录与旧布局的交付位置按 §2.1 区分。

### 3.3 `gates.json` 结构

```json
{
  "reasoning_gate": {
    "status": "pending | passed | failed",
    "skill": "prompt-compiler#00-reasoning",
    "skill_version": "1.0.0",
    "evidence": ["01_DOC/Brand_Product_ShotPrompts_V2.md"],
    "reviewer": "self",
    "reviewed_at": "YYYY-MM-DDTHH:MM:SS+08:00"
  }
}
```

- 在采用提示词门的流程中，`passed` 是进入生成的必要条件，并非费用授权。`failed` 返回受影响节点，`pending` 不得提交生成。
- `reviewer` 记录实际复核者；自审填 `self`，子代理复核注明身份、模型和范围。兼容旧值，不授予写权。技能升级后须重新核实原结论是否适用。

### 3.4 工作产物生命周期、保留与结项清理

1. 区分自动备份、回滚检查点、里程碑与冻结发布。按实际约定保留，不设置通用天数或份数。
2. 结项时按[工程保留规则](../references/production/engineering-retention.md)复核最终可编辑源、依赖、指定里程碑、采用资料、发布版及必要证据。目录名、版本号和日期均不是删除依据。
3. [只读规划器](../scripts/production/plan_retention.py)只列保护项、活动文件、待复核候选及逻辑大小，所有项均为 `delete_authorized=false`。用 `--keep` 保护依赖，用 `--reference` 指明采用文档。未核实的 DCC 依赖不得标为已检查。
4. 清理须另获明确授权，核实路径、当前哈希、依赖及保留工程可打开的证据。发现新改动时停止。不得整树扫描或清理人工区及共享区。
5. 同盘归档不释放空间。压缩或异盘存档须另验目标、实际收益及可恢复性。清理结果写入原任务记录，不另设台账。

---

## 4. 质检门记录格式

适用检查未通过时，不得进入依赖节点。产品视频适用[产品视频规约](../references/production/product-video-conditions.md)，其他管线适用对应专项规约。管线只编排调用与返回；费用及提交授权须单独核对。

| 项 | 规定 |
|---|---|
| 落盘位置 | `03_QC/Doc/`，文件 `gate_<门名>_V<N>.md` |
| 记录格式 | 复制 `assets/production/templates/qc_gate_record.md.template` |
| 汇总 | 所有门记录汇总进 `03_QC/Doc/scorecard_index.md`（可跨镜、跨版本比较的标尺） |
| 证据 | 质检证据放 `03_QC/Evidence/<门名>/`；质检脚本放 `03_QC/Tools/` |
| 同轮落盘 | 过门记录同样受 §3.1 第 2 条约束：**必须与产物在同一回合落盘** |
| blocker | 如实记录各项阻塞、证据和处置；带未解决 blocker 的项不据总分标通过 |
| 失败归因 | 必须记录是**哪条输入**导致失败（提示词字段 / 母版 / 参考图 / 模型 / 时长） |
| 失败计数与停止依据 | 引用适用规约或流程契约的门检计数与停止条件，分别记失败候选、输入改动和实际提交；没有适用的重试上限或授权时先确认，不默认自动重试 |

---

## 5. 历史协作记录兼容

旧 `06_COLLAB`、`reviewer`、`owner`、消息和会话汇总仅用于追溯。不得据此创建协作目录、重建旧协议、分配写权或转换、删除、补建原记录。必要子任务执行[公共约定](00-common.md)。

---

## 6. 校验工具

[状态校验器](../scripts/production/validate_state.py)检查项目记录与产物；[引用检查](../scripts/production/audit_reachability.py)核对 Skill 资源可达性。两者均不代替业务验收。

### 6.1 状态校验与管线声明

从本 Skill 根目录运行：

```text
python -B scripts/production/validate_state.py <实际项目根>
python -B scripts/production/validate_state.py <实际项目根> --schema <管线名>
```

优先按主状态顶部标记识别；无标记时按实际产物与声明的匹配情况判断。存在歧义时先核实主流程，再指定 `--schema`。退出码 0 仅表示无 `[BLOCK]`，仍可能有 `[WARN]`。不得据此认定必要输入、人工工作或验收已完成。

| 检查 | 依据与限制 |
|---|---|
| 状态与证据 | 检查最后更新时间、新鲜度（默认容差 1 小时）、引用路径、门状态、阶段与实际产物。不得将 `_work/` 当作正式证据。 |
| C10 目录 | 核对顶层类别、名称、未声明目录及缺少的阶段目录。 |
| C11 产物 | 声明 `artifact_placement` 后检查相应扩展名的位置，自由区按 §1.5 处理。 |
| C12 交付 | 声明 `deliverable_dirs` 时核实交付位置；兼容旧 `deliverable_dir`。v2 使用 §2.1 的实际发布路径。 |

`dir_topology_severity`、`dir_name_severity`、`placement_severity` 和 `work_ref_severity` 分别控制适用检查的 `warn` 或 `block` 级别，不能覆盖明确的交付阻塞。新管线宜采用 `block`。存量项目沿用原级别，收紧前明确时间与影响范围，不自动改写旧 schema。

**管线声明**：[产品视频](../scripts/production/schemas/product-video.json)、[短剧](../scripts/production/schemas/short-drama.json)、[MV](../scripts/production/schemas/music-video.json)、[3D 资产](../scripts/production/schemas/3d-asset.json)。[跟踪验证](../scripts/production/schemas/tracker-test.json)仅用于能力验证项目，沿用素材准备、相机跟踪、独立验证、分段窗口解算、交付和尾段恢复六个阶段。

v2 按实际布局映射历史声明。独立 3D 项目的图像证据、不适用说明、建模证据和交付定位按[阶段依据](../references/production/3d-asset-conditions.md#阶段依据)区分。新增管线须同步模块、状态模板与 schema。兼容示例不作为初始化指令。设计依据：D-005。

校验时使用 `-B`，不向技能库写入 Python 缓存。缓存不属于发布内容，排除项不构成清理许可。

---

## 7. 偏离机制：`override`

偏离本规约时，须用 `override:` 标明原条款、替代方式和原因，不得以重复定义代替显式声明。示例：

```markdown
override: project-conventions §3.1-4 —— 本项目由外部系统写入时间戳，改用 ISO-8601 带时区格式
```

审查时按 `override:` 检索适用的偏离声明，核对范围与依据。

---

## 8. 常见违规情形

| 违规情形 | 影响 |
|---|---|
| 复制通用规约或并行维护不同状态格式 | 版本分歧，无法确定适用规则 |
| 规则缺少可执行的检查 | 偏差无法及时发现 |
| 依据未核准的目录反向修改 `doc_dirs` | 校验无法识别目录偏差（§1.6） |
| 交付位置分散且未登记 `最终交付物` | 最终版本无法定位（§1.4） |
| 实验文件与正式成果混放 | 无法识别当前采用版（§1.4） |
| 所有实验文件集中存入全局 `_work/` | 任务归属与归档范围不明确（§1.5） |
| 仅禁止覆盖，未规定判废条件 | 无法判定版本保留范围（§3.4） |
| 将计划事项登记为已完成 | 恢复依据失实 |
| 用 `final` / `最新` 命名 | 无法版本化，无法回溯 |
| 状态文档滞后于产物 | 跨会话恢复从错误起点出发 |
