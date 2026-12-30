# SI-Harness Skills

**SI-Harness 帮助 AI 助手按项目约定完成开发和制作。它把任务规划、专业方法和检查工具组织在一起，让每次修改有明确的范围，交付的结果可以复查，换个会话也能继续工作。**

它适用于软件开发、影视设计、图像与视频生成和生成式 3D。你可以只委托一次检查，也可以让助手跟进一个需要反复改稿、跨工具协作的完整项目。

[项目作用](#它能帮你解决什么问题) · [架构与工作原理](#架构与工作原理) · [项目实例](#项目实例) · [安装与使用](#安装与使用)

## 它能帮你解决什么问题

项目做得越久，试验稿、采用版和人工修改越容易混在一起。换一个助手或工作环境后，光知道“上次做到哪里”还不够。助手还得弄清楚当时为什么这样做，哪些结果仍然有效。

| 你关心的问题 | 助手应当给出的结果 |
|---|---|
| 新项目从哪里开始？ | 结合目标、可用素材和限制，列出制作或开发步骤、每一步的交付物和验收条件。 |
| 接手旧项目，哪一版能继续用？ | 对照项目记录和获准查阅的文件，区分采用版、试验稿、人工改动和待确认事项。 |
| 怎样避免重复上次的错误？ | 从原任务里找出仍有效的要求，用一个能暴露旧错误的例子复验。 |
| 两个会话都在开发，要等对方吗？ | 分清可以独立验证的部分、会改到同一处的操作，以及必须等上游验收才能做的联调。 |
| 只改一处，会不会影响其他地方？ | 找出依赖关系，说明哪些内容可以保留、哪些需要复查，并在授权范围内修改。 |
| 怎么知道真的改对了？ | 对比修改前后的行为或画面，交代验证方法、结果、未测范围和可恢复的版本。 |

## 架构与工作原理

### 工作如何分配

默认由一个主助手理解委托、选择方法、核对结果并维护项目进度。它先核对授权、你指定的方法和验收条件，其余做法按任务选择。普通问题可以直接回答，局部诊断只查相关材料。

| 职责 | 解决的问题 |
|---|---|
| **工程规约** | 确定允许读取和修改的范围、需要保护的内容，以及判断通过的依据。 |
| **任务管线** | 安排跨阶段工作的先后顺序，说明何时调用专业方法、什么情况下暂停、返工从哪一步开始。 |
| **专业方法** | 提供具体的设计、制作与排错方法。单项任务可直接使用对应方法。 |
| **脚本与模板** | 把可以重复执行的操作和检查做成工具，保留输入、结果和验证记录。 |

```mermaid
flowchart TD
    A["目标、输入与授权"] --> B{"主助手按规约判断任务范围"}
    B -->|接手或普通审阅| C["核对获准资料与证据缺口"]
    B -->|单项任务| D["选取适用规约或专业方法"]
    B -->|跨阶段项目| E["选择管线和当前节点"]
    B -->|结项复盘| F["复核已有交付与遗留问题"]
    E -->|需要专业方法| D
    E -->|已有处理步骤| G["按授权执行并验证"]
    D --> G
    G --> H["主助手交回结果、依据与未测项"]
    C --> H
    F --> H
```

### 怎样组合领域

安装时按要交付的工作选目录。**只做软件开发，公共核心 `conventions` 加上 `software-engineering` 就够了。** 后者带有开发流程、测试、版本管理和交接工具。要再做分镜设计，增加 `film-design` 即可，两个领域共用同一份核心。

制作项目使用 `production-projects` 管工作区、状态和结项。视频与独立三维资产分别由 `pipelines` 和 `asset-workflows` 编排。图像、视频和模型生成共用 `asset-contracts` 的输入与验收要求。没有安装具体制作工具时，仍可讨论方案和交付条件。遇到指定工具或所需方法缺席，暂停相应步骤，不能擅自换路线。

### 怎样按需取用能力

Skill 是这些能力当前的封装和分发方式。运行助手的应用称为宿主。宿主通过 `SKILL.md` 发现技能，助手根据你的要求选择具体动作。**入口按职责划分，数量可以随版本调整。** 例如，新增一种分镜方法，可以直接放进影视设计。需要独立发现的专业能力可以新增入口，职责重叠的入口也可以合并。

各技能在 `assets/capabilities.json` 中声明选项、依赖和组合限制。[共用加载器](conventions/scripts/runtime/load_capability.py)补入必要的保护要求，检查冲突、合并重复资料，并返回正文和工具路径。**加载器只读取技能包。** 访问业务项目、运行工具和调用外部服务都需要相应的环境和权限。

**一份任务可以用多种方法。** 例如广告交付按镜头组织，实拍、生成背景和三维产品都能为同一镜头提供素材。项目只维护一份采用记录。查某个方法时可以单独读它，只有需要安排前后工序时才进入管线。

### 项目如何保存进度

**临时步骤可以留在会话里，交给别人继续用的结果要能从项目里查到。** 任务需要且已获授权时，助手可使用宿主提供的看板、子代理或独立工作副本。临时待办无须再抄一遍。宿主没有这些功能时，也可以沿用项目原有的任务单。

软件项目保留设计决定、代码版本和测试依据。制作项目由所属流程记录当前阶段和采用版。看板勾选或消息送达后，主助手还要核对实际交付的版本，以及验收结果是否对应这一版。

**改动要求时，只替换你确认要改的部分。** 如果变化会影响后续工作，助手获准写入后，应在长时间检查或下游开工前，把决定、原因和适用范围记到[原任务](software-engineering/references/development/change-protocol.md#授权与变更)里，标明哪些还没实施。一次试用只在约定范围内有效。恢复一份旧文件也不会自动恢复当时的规则。

换会话时，助手可从宿主记忆里找线索，再回到获准查阅的项目原文核实。[换目录或换机器](conventions/references/project-relocation.md)时，还要区分可沿用的旧证据、本机已验证的依赖和受阻的动作。旧会话的写入、付费或部署许可不会自动延续。

## 项目实例

下方跨会话案例来自较早版本的实测。[本版安装与迁移](docs/installation.md)按独立目录验证，仍需在所用宿主中确认实际加载来源。

下面的请求可以独立使用。已有项目可以直接说要继续哪件事。若目标、版本或权限有变化，补充变化的部分即可。

### 在新会话里接手软件项目

> 继续昨天的导入器开发。

如果当前工作区能确定项目、首读文件和允许查阅的范围，助手会顺着原有记录查找任务。**核对完整的任务范围后，如果只有一项在进行，也可以只说“继续”。** 如果订单和库存两个导入器都在改，旧聊天里提过订单也不足以选定任务。当前会话没有明确指向时，助手只问一句“继续订单导入，还是库存导入？”打开会话本身不会让旧任务自动执行。

此前版本第一轮本机实测用的是离线拣货清单。Codex 准备了新版订单，验收记录却只覆盖旧版。DeepSeek Harness（DSH）在新会话里发现了这个缺口。接到下游开发任务后，它先写测试和汇总模块。整合者运行测试，确认 `0012` 和 `12` 两个货号不会被误合并。等新版订单验收通过、整合者通知继续，DSH 才接入这份订单。

[接手时](conventions/references/project-handoff.md)先读获准的导航，再定点核对原文。缺少可信的项目信息或读权限时，只补问缺项。列出文件名也属于读取，私区应由宿主隔离。可以沿用项目已有的任务记录，无须另建索引。

### 两个会话同时开发，谁等谁

> 另一个会话还在改字段表。导入器这边先做能独立验证的部分。

| 现在的情况 | 导入器会话可以做什么 |
|---|---|
| 字段表还在改 | 在独立副本中用固定样例验证编号读写。隔离临时目录和输出，涉及同一个文件或共享数据库的写入排队进行。 |
| 看板显示新表已完成，验收记录只覆盖旧表 | 继续用样例测试。核对新表的采用版本和对应验收结果后再联调。 |
| 新工作树里找不到同事刚改的用例 | 先确认起点和未提交的修改，保护原副本。即使代码目录分开，共用的输出目录也要单独隔离。 |
| 联调后字段表又变了 | 整合者核对新旧差异，重跑受影响的用例，保留与字段表无关的验证结果。 |

[协作工具](software-engineering/references/development/task-coordination.md)可以核对已声明的依赖和读写冲突。它不会监控其他会话、给文件加锁或自动合并。工作中断后，先查原任务和已有产物，由指定的整合者决定采用哪一版。

**反过来由 DSH 发起项目，Codex 能接手吗？** 在第二轮本机实测中，DSH 设计了门店补货工具。新的 Codex 主会话从项目文件恢复进度，两端在独立副本中并行开发 CSV 导入和库存分配。整合者验收并传递文件后，DSH 完成联调。

我们还做了一个对照。交换两种商品的需求量并同步修改样例预期值后，32 项测试仍全部通过，但相同库存下可发货量从 60 件降到了 52 件。[查看前两轮实测、验收依据和复验方法](docs/cross-host-collaboration.md)。

### 改了主意，换个会话还会按旧要求做吗？

> 为了装订，以后纸质版按优先级从小到大排，同级保持原序。查看版照旧。这次试样可以不带备注。

助手应把纸质版的新顺序记为长期要求，保留查看版原顺序。等你下次说“继续做清单”，正式交付仍要带备注。如果你只是问“能不能把编号改成数字？”，助手应先讨论影响。`09` 和 `9` 仍要分别保留。

在 [Codex 与 DSH 的接力实测](docs/cross-host-collaboration.md#做到一半用户改变了要求)中，两份清单都是 7 条。逐条核对顺序后，整合者只退回了纸质版。DSH 补交新版，查看版原件保持不变。

如果你平时偏爱某个图像模型，只有在本项目确认采用后，助手才应把这项选择写进项目决定。换机器时不需要携带私人偏好文件。具体输入、服务授权或指定模型有变化，就重新核对[提取条件](media-generation/modules/images/11-element-extraction.md)。

### 改一句文案，需要走完整开发流程吗

> 把帮助页的“导人文件”改成“导入文件”，示例里的文件名保持不变。

这类[小修](software-engineering/modules/development/00-development-workflow.md)可以用一条记录说明改了什么、怎么检查、如何撤回。若发现还要改接口或迁移数据，应先重新评估范围和风险。小修可以共用一份文件差异，分别写下两项结论。

- **规格审查**确认错字已经修正，示例中的文件名保持原样。
- **质量审查**确认修改只涉及目标句，能够单独撤回。

### 一支 15 秒台灯广告

> 已有产品正面图和可编辑模型，灯臂比例与商标不能变。请为一支 15 秒横屏广告安排三个镜头，说明哪些画面可直接生成，哪些适合三维合成。只做方案，不上传素材。

下面是一种可供讨论的安排。

| 时间 | 画面 | 制作与复核重点 |
|---|---|---|
| 0–4 秒 | 傍晚，最后一束光落在书页上 | 环境镜头可直接生成，记下窗光方向和书本位置。 |
| 4–10 秒 | 台灯入画，用 1 秒亮起 | 将空场景与灯具分开制作，核对底座接触、阴影和亮度过渡。 |
| 10–15 秒 | 镜头靠近灯臂，停在商标上 | 使用采用版模型和商标贴图，检查轮廓、文字和停留时间。 |

相邻镜头可以保持同一景别。例如上一镜的手伸向开关，下一镜接按下的动作。按[分镜方法](film-design/modules/10-directing.md#交付复核)检查动作、光向和产品位置是否连贯。

**客户要求第二镜开灯慢一点。** 如果镜头仍为 6 秒，可将亮度过渡从 1 秒延长到 2 秒，从全亮停留中扣回 1 秒。修改前先查其他镜头是否共用灯光动画，再核实开灯声应对齐开关按下还是灯完全亮起的时刻。只委托方案时，到这里就可以停。

**客户换了商标。** 先找出实际使用同一份贴图的镜头。若拍摄跟踪也用过商标图案，还要查原来的观测记录。没有足够证据时，只把受影响的合成标为待复查，保留已确认无关的镜头。

**客户还要拍灯罩拆装。** 验收时让灯罩相对灯座移动并复位。只看闭合静帧，很难发现整盏灯其实在一起移动。单独审模型时，列出可用范围、证据和待验证项。把模型交回视频流程时，首段还要写清接收环节、沿用的版本和授权范围。参见[拆装模型验收](asset-contracts/references/shared/asset-review.md#拆装动画模型)和[镜头统筹](pipelines/modules/video/70-shot-coordination.md)。

**竖版换了背景，横版也要重做吗？** 假设两版都用了实拍桌面和同一个三维灯具，只有竖版换了生成背景。先从[镜头交接卡](film-design/references/directing/video-shot-coordination.md#镜头交接卡)找出采用新背景的镜头，复查遮挡、反光和合成。横版输入不变时保留已有验证。即使质检目录里有同编号文件，也要看它对应哪一版。[文件匹配检查](pipelines/references/production/product-video-conditions.md)无法代替这一步。

### 三维资产还没有确定制作工具

> 灯罩需要拆下来做动画。供应商交来的模型能直接用吗？先列出验收办法，暂时别转换文件。

可以单独查[资产判断](asset-contracts/references/shared/asset-analysis.md)和[交付检查](asset-contracts/references/shared/asset-review.md)。先核对部件边界、旋转轴与连接关系，再要求一段移动、复位和复查的证据。没有实际模型或检查结果时，只能给出验收方案。

### 生成任务中断，避免重复提交

> 昨天提交的模型任务超时了，没拿到任务 ID。先告诉我应该核对哪些回执，怎样判断是不是同一次任务。本轮不查账号、不下载、不重提。

超时后原任务可能仍在运行。有 ID 时，经授权查询原任务。缺 ID 时先核对提交回执，无法唯一匹配就停下。恢复等待、下载已有成果、发起转换和新建任务各有前提，之前的付费许可不会自动延续。

### 两份 Skill 都会做同一件事，该留哪一份？

> 只比较这两份已授权的说明。找出旧方法在哪个例子里会出错，新方法能补哪一步，原来的保护条件有哪些要保留。不要安装或运行附件。

先查两份说明是否来自同一上游，再用同一个任务对比。比如“给玻璃贴上水流纹理”和“让水冲入杯中并溅起”都涉及水，前者只需要材质，后者要表现运动。能找到三维工具，还得选对方法。参见[同方向方法的比较与取舍](docs/method-review.md)。

## 安装与使用

[快速上手](#快速上手) · [功能地图](#功能地图) · [部分安装](#部分安装) · [从旧版迁移与回退](docs/installation.md#从旧版迁移) · [命令行指南](#命令行指南) · [版本与来源](#版本与来源)

### 快速上手

#### 在 AI 助手中使用

第一次安装建议从一个任务开始。以软件开发为例，从同一个公开提交取下面两个完整目录，并列放入**空白的测试技能目录**。不要把下载的仓库再套在中间，也不要把 `docs/` 当作技能安装。

```text
skills/
├── conventions/
│   ├── SKILL.md
│   └── …
└── software-engineering/
    ├── SKILL.md
    └── …
```

确认助手支持本地 `SKILL.md`。按宿主说明刷新或重启测试实例，核对两个入口的实际来源。试试这条只读请求。

> 继续核对导入器。编号 `09` 和 `9` 必须保留区别，先告诉我哪些用例能查出误合并。暂时不改文件。

如果没有可信的项目位置或读权限，助手应先澄清缺项。安装技能不会授予项目读取、发布或调用服务的权限。

**旧版用户请先看[迁移指南](docs/installation.md)。** 旧版的 `conventions` 和 `pipelines` 曾同时承载多个领域。覆盖其中一两个目录容易留下重复入口、旧脚本或错误的依赖。

#### 只在本地查看方法

在包含所选目录的根目录运行，用 Python 3.10+ 标准库即可。以下命令不访问软件项目。

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py --check
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "flow.dev:step=continuity"
python -B -X utf8 conventions/scripts/runtime/load_capability.py "flow.dev:step=continuity"
```

第一条列出可用能力和缺少的入口。第二条预览依赖和字节数，`over_budget` 应为空。第三条读取方法，`resources` 给出原文，`tools` 列出工具路径。没有 Python 时，先读[公共保护](conventions/modules/01-guard.md)，再从下表进入对应说明。

### 功能地图

**每种组合都要有 [conventions](conventions/SKILL.md)。** 找到目标行，把第一列的技能目录和第二列的附加目录一起复制。多行取并集，每个目录只留一份。表内依赖均指当前版本。

| 选择的目录 | 除核心外还需 | 能做什么 |
|---|---|---|
| [software-engineering](software-engineering/SKILL.md) | 无 | [开发流程](software-engineering/modules/development/00-development-workflow.md)、接手、测试、交付和[评估外部方法](software-engineering/references/development/method-review.md) |
| [film-design](film-design/SKILL.md) | 无 | 创意、导演、镜头、表演、风格和[镜头表](film-design/assets/directing/shot-plan-template.md) |
| [production-projects](production-projects/SKILL.md) | 无 | 制作工程、[状态检查](production-projects/scripts/production/validate_state.py)、交付证据及结项复盘 |
| [asset-contracts](asset-contracts/SKILL.md) | 无 | 输入要求、路线判断、跨工具交接与验收 |
| [pipelines](pipelines/SKILL.md) | `production-projects`、`film-design` | [产品视频](pipelines/modules/video/product-video.md)、短剧、MV 和镜头统筹 |
| [asset-workflows](asset-workflows/SKILL.md) | `production-projects`、`asset-contracts` | [独立资产与场景流程](asset-workflows/modules/30-3d-assets.md) |
| [media-generation](media-generation/SKILL.md) | `asset-contracts` | [提示词](media-generation/modules/prompting/00-entry.md)、图像与视频生成、加工和修复 |
| [model-generation](model-generation/SKILL.md) | `asset-contracts` | [生成式三维](model-generation/modules/generation/tripo.md)、原任务对账、模型技术检查 |

### 部分安装

- 仅查通用接手、授权与协作条件，可以只用核心。要定位软件任务或核对开发依赖，再加入软件工程。
- 视频策划走视频流程。要再制作生成背景，加媒体生成及其依赖。独立资产若需调用模型服务，加生成式三维及其依赖。软件开发不需要视频流程。
- 本版暂不分发 Blender。授权与依赖边界见[版本与来源](#版本与来源)。短剧、MV 和独立三维流程仍在试行。

**公开版用 `--check` 和实际请求验收。** [目录表](conventions/assets/packages.json)还保留未分发的专业名称。收齐本版公开目录时，预期 `missing_owners` 仅含 `blender`，`complete_suite` 为 `false`。选择更少的目录还会列出其他未选项。`--check-suite` 要求登记的全部专业，不能用作本公开版的通过条件。意外显示完整时请排查旧包混入。

[安装、增减领域、切换版本与恢复](docs/installation.md)列出命令、目录映射和失败时的处理办法。

### 制作项目的目录

以下是**新影视与三维制作项目**的工作目录示意。技能由宿主管理，无须在每个项目里再复制一套。软件项目保留原有目录。

```text
lamp-ad/
├── README.md                     # 导航与布局标记
├── DOCS/project_spec.md          # 共同要求
├── ASSETS/                       # PRODUCT 母版、REF 参考、RES 资源
├── HUMAN/                        # 人工制作区
├── AGENT/                        # 助手受托工作区
│   ├── 00_SPEC/pipeline_state.md # 当前阶段、交付指针与下一步
│   ├── 02_PROJ/                  # 工作工程与生成产物
│   └── 03_QC/                    # 检查记录与证据
└── DELIVERABLES/                 # 已发布的版本和交接包
```

按[制作规约](production-projects/modules/20-production-projects.md)与[项目模板](production-projects/assets/production/templates/project_readme.md.template)建立新项目。旧项目沿用原有布局。人工区和共享区只核对获准的相关资料。[状态校验器](production-projects/scripts/production/validate_state.py)可检查阶段冲突与交付路径，成片质量仍要审片。结项时，[工程保留复核](production-projects/references/production/engineering-retention.md)只给建议，不执行删除。

### 命令行指南

从包含所选目录的根目录运行。下列各例分别要求相应领域已安装。先核对每条命令的读写范围。

| 工具 | 读写范围 |
|---|---|
| `load_capability.py` | 读取本地技能包，返回方法和工具位置。 |
| `project_context.py audit` | 读取指定软件项目，须先确认整个检查范围获准。 |
| `project_context.py resume` | 核对项目根和指定的任务来源，返回匹配结果。 |
| 双视图切分和输入准备脚本 | 读取指定样图或回执，在新目录写文件，不上传。 |

#### 查能力和预览组合

选项写作 `能力ID:选项=值,选项=值`。下面各行可独立使用。依次查询目录、分镜交接、短剧第五阶段的尾帧视频稿、资产路线判断、模型任务对账方法和软件项目接手流程。

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py --catalog
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "film.directing:mode=shots" film.coordination
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "flow.drama:stage=5,branch=video" "media.video.prompt:platform=h3,mode=last-frame"
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "flow.asset:stage=1"
python -B -X utf8 conventions/scripts/runtime/load_capability.py model.reconcile
python -B -X utf8 conventions/scripts/runtime/load_capability.py "flow.dev:step=continuity"
```

- `requests` 列出显式请求，`dependencies` 列出补入的依赖。`--plan` 仅预览，`bundle_bytes` 表示同一请求带正文的预计整包字节数，不能直接换算成节省的 Token。`production_action: "none"` 表示未执行制作。
- 一批最多 16 项，只选一个[流程节点](pipelines/SKILL.md#节点选择)。阶段编号只定位资料，新建或恢复制作项目时先核对接入条件，如 `flow.product:stage=admit`。
- 完整包上限为 60,000 字节。若 `over_budget` 含 `bytes` 或 `references`，按当前动作缩小范围，保留必需资料。提示词编译或诊断任务的专业参考累计最多两份，规约和指定的 H3 契约单列。拆批或手读仍计入限制。同一任务中，只有原文仍完整可见且已核对当前 SHA-256 时，才可用 `--seen SHA256` 复用。换会话或压缩后只剩摘要时重新取用。详见[预算与复用](media-generation/SKILL.md#按需加载)。

#### 只读接手与换环境

第一条读取接手说明，第二条预览换环境时的软件流程，第三条在接手时一并查阅协作条件。三条命令都只读技能包。

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py "rules.common:handoff=true"
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "rules.common:handoff=relocate" "flow.dev:step=continuity"
python -B -X utf8 conventions/scripts/runtime/load_capability.py "rules.common:handoff=true,coordination=true"
```

接手请求与任务查询、下载、生成或工程修改分开。即使是模型对账方法 `model.reconcile`，与 `rules.common:handoff=true` 放在同一批也会收到 `incompatible with read-only handoff`。先完成接手，另行选用对账方法，实际访问账号前核实授权。

#### 只读盘点一个软件项目

假设可信仓库 `my-app` 与技能包同级。若只获准看少数文件，请按[接手示例](#在新会话里接手软件项目)定点手读，不运行整库盘点。获准盘点整个项目时，替换示例路径后再运行。

```shell
python -B -X utf8 software-engineering/scripts/development/project_context.py audit --root "../my-app"
```

没有配置 `continuity.json` 时，预期返回 `NEEDS_SETUP` 和退出码 `1`。可以继续读原有文档，无须初始化。若要反复定位主题，可参考[可选索引](software-engineering/assets/development/continuity.example.json)。已有索引时，用 `start` 定位相关主题，用 `review` 核对实际差异。详见[项目连续性规约](software-engineering/references/development/project-continuity.md)。

#### 只定位任务，不盘点整个项目

如果上面的 `my-app` 已有一份获准读取的 `work.md`，其中一行是 `- [ ] T1 · 开发导入器`，可以从技能包根目录运行下面的命令。

```shell
python -B -X utf8 software-engineering/scripts/development/project_context.py resume --root "../my-app" --source work.md --task "继续昨天的导入器开发"
```

唯一匹配时返回 `LOCATED` 和来源位置，工具只定位，不写入项目。多个任务都匹配，或任务单的代码块没有正常闭合时，会返回 `REVIEW_REQUIRED`。先核对完整原件，再决定是否需要补问。原任务单格式不同时直接读原文。更复杂的依赖核对与单文件候选交付见[协作说明](software-engineering/references/development/task-coordination.md)。

#### 切分双视图并准备模型输入

这个离线示例需要 Pillow。准备一张左右等宽的测试图 `../demo/lamp.png`，左格是正面，右格是**物体自身的右侧**。若展示左侧，第一步改用 `--side left`。确认 `split` 与 `views` 两个输出目录都还不存在。

```shell
python -B -X utf8 media-generation/scripts/split_asset_sheet.py --source "../demo/lamp.png" --layout dual --object-id lamp --side right --output-dir "../demo/split"
```

打开 `lamp_front.png` 和 `lamp_side.png`，检查方向、比例，以及灯罩或底座有没有被裁掉。确认后用生成的回执继续。

```shell
python -B -X utf8 model-generation/scripts/generation/prepare_tripo_views.py --manifest "../demo/split/split_manifest.json" --output-dir "../demo/views"
```

按示例的右侧视图会得到 `front.png`、`right.png` 和 `cli_inputs.json`。回执中的 `production_ready: false` 提醒你还需[检查视图质量](model-generation/references/generation/tripo-views.md)。到此只准备了本地文件，尚未提交建模任务。

**同一请求换到 Windows 后超限怎么办？** Git 检出时若把换行从 LF 转成 CRLF，接近上限的组合可能多出几百字节。先用 `--plan` 查看本机结果。例如 `flow.drama:stage=4` 和 `crying` 可以分开查阅，仍要保留必要资料和专业参考限制。需要复现仓库原始字节时，可在新目录克隆时仅对这份副本设置 `git clone -c core.autocrlf=false`，无需修改全局设置。

### 常见问题

#### 换了会话或上下文被压缩，还能找回我说过的话吗？

助手可以从获准读取的[项目记录](software-engineering/references/development/project-continuity.md#首次接手)核对决定和例外。如果要求只存在于旧聊天里，无法保证恢复。摘要与原任务不一致时，助手应先核对原文。没有权限或仍有冲突时，只需澄清影响当前工作的那一点。[查看两次主动压缩的结果与局限](docs/cross-host-collaboration.md#会话压缩后还知道哪些事)。

#### 换了助手，或者宿主升级后看板不可用，怎么办？

从项目的[接手说明](conventions/references/project-handoff.md)和原任务开始，先核对最后采用的版本、人工修改和仍在执行的操作。已经验证且不受影响的部分可以沿用。外部任务结果不明时，先查原请求，避免重复提交。

#### 旧的加载命令还能用吗？

[旧媒体加载脚本](media-generation/scripts/load_capability.py)仍转发到公共核心。新命令推荐 `conventions/scripts/runtime/load_capability.py`。开发、工程检查和资产脚本已迁移，请按[旧路径对照](docs/installation.md#旧路径对照)修改调用方。

#### 要装哪些依赖？

查询方法和软件接手工具使用 Python 3.10+ 标准库。制作工作区检查使用 Python 3.12+。切分图片需 Pillow。访问 Tripo 需[官方 CLI](model-generation/references/generation/tripo-cli.md)与相应凭据。只按实际动作准备依赖。

#### 可以直接上传素材或生成成片吗？

技能包不含大模型、服务账号或付费额度。助手需要可用的执行通道，上传、付费和重试都应先核实授权。分镜、提示词、片段和已经组接并验证的成片应分别交付。文件访问范围由宿主控制。

#### 怎样复现一次结果或报告问题？

请记录公开提交号、选择的目录、宿主及版本、操作系统、脱敏请求、预期与实际结果。移除凭据、私人路径和客户素材。

### 版本与来源

本页随公开分支 `main` 更新。请按同一提交的文档和目录操作。历史版本和早期预发布附件不代表本次交付。已验证的范围见[本版离线验收](docs/installation.md#本版离线验收)。

[第三方声明](media-generation/references/third-party-notices.md)随媒体目录保留，只覆盖所列材料。旧版 Blender 制作内容与 [Blender Production Skills](https://github.com/XliuXjianX/blender-production-skills/tree/0da972636c85598bebfb3080cf7768d01b41cf99) 有共同来源。尚未核实相关改写和再分发授权，本版暂不提供 `blender/`。历史记录和既有附件未重写，不能据此推定获得了再分发权。不要从旧版补装它。

保留的 Blender 名称用于识别老项目、标明可选条件和拒绝缺件请求。原生制作、相机跟踪、依赖该入口的合成与指定来源审查在本版不可用。可先独立完成通用规划，暂停依赖这些能力的步骤。
