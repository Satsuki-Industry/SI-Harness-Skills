# SI-Harness Skills

**SI-Harness 是一套供 AI 助手按需使用的项目技能，覆盖影视设计、图像与视频生成、Blender、生成式 3D 和软件开发。**

你可以只让助手排查一个材质问题，也可以让它从一份需求出发，组织分镜、素材、制作和验收。换一个会话时，助手可以根据项目记录找回已确认的版本、上次停下的位置和仍需验证的内容。

[下载公开版 ZIP](https://github.com/Satsuki-Industry/SI-Harness-Skills/archive/refs/heads/main.zip) · [快速上手](#快速上手) · [功能地图](#功能地图) · [项目实例](#项目实例) · [架构与工作原理](#架构与工作原理) · [项目如何保存进度](#项目如何保存进度) · [命令行指南](#命令行指南) · [常见问题](#常见问题)

## 它能帮你解决什么问题

假设你正在做一支台灯广告。客户看完第二版，只提了一个修改意见：**“第二镜开灯太快，慢一点。灯的造型、商标和其他镜头都别动。”**

这时最有用的回答不是重新生成一支广告，而是先弄清楚：

- **改哪一版？** 找到实际采用的第二镜，以及它使用的产品母版和工程。文件夹里版本号最大的文件可能只是一次试验。
- **会影响什么？** 如果开灯变慢但镜头时长不变，就要重新分配亮度过渡和停留时间；如果镜头加长，还要复核后续剪辑点与声音。
- **怎样知道改对了？** 对照修改前后的画面，检查产品轮廓、商标、开灯节奏和与下一镜的衔接，把没检查的部分单独列出。

SI-Harness 把这类判断整理成 **6 个 Skill（技能入口）和 78 项可检索能力**。每个入口除了操作方法，还提供适用条件、交接要求，以及相应的模板或检查工具。它尤其适合反复改稿、跨工具制作和长期维护的项目。

> **使用方式有两种。** 想用自然语言交办任务，需要自备能加载本地技能的 AI 助手。只想了解方法，可以直接阅读文档，或用 Python 在本地检索资料。仓库不包含大模型、Blender、生成服务账号或付费额度。

## 快速上手

### 方式一：在 AI 助手中使用

1. [下载并解压 main 分支](https://github.com/Satsuki-Industry/SI-Harness-Skills/archive/refs/heads/main.zip)，或克隆本仓库。找到与本页同级的六个技能目录。
2. 确认运行助手的应用（宿主）支持从本地目录发现 `SKILL.md`。首次体验建议将下面六个目录**并列**放入独立测试配置的技能目录，保留各自的子目录。不要把整个仓库当成一个 Skill，也不要覆盖已有工作库。
3. 按宿主要求刷新技能列表或重启测试实例，确认能看到全部六项。各宿主的技能目录和授权方式不同，以实际使用的版本为准。

```text
宿主的技能目录/
├── conventions/       # 工程规约、共用加载器与项目记录
├── pipelines/         # 开发、制作与复盘流程
├── film-design/       # 影视创意与镜头设计
├── media-generation/  # 图像、视频提示词与图像加工
├── blender/           # 原生三维制作、跟踪与合成
└── model-generation/  # 生成式三维与原任务恢复
```

每个目录内都有自己的 `SKILL.md`。完整安装时，助手也只需读取当前任务涉及的内容。若只想用部分专业，可以保留 `conventions` 和所需的入口，见[部分安装](#部分安装)。

**从旧版升级时，请一起更新所用的入口。** 本版由各专业清单声明哪些任务能一起加载。只换加载器或一个专业目录，可能让其他任务也无法加载。先保留旧目录和本机配置，在独立目录用同一提交的文件组装新版本，按下文运行检查并试用常用请求。遇到 `batch_peers` 报错，先核对各目录的版本；不要删字段或跳过检查。验证失败可继续使用原来的整套目录。

第一次使用，可以直接把下面这段话发给助手：

> 两个金属零件的粗糙度总是一起变化。我还没提供 Blender 工程。请按最少改动的原则，列出排查顺序、每一步要看什么，以及怎样区分材质共享和驱动联动。只给方案，不启动软件、不改文件。

好的回答应说明如何检查材质是否共用、节点组和驱动是否关联，以及还缺哪些证据。没有看到工程时，助手不应声称已经找到了原因。你不需要记住技能名或任何命令。

### 方式二：不接入助手，先在本地试用

准备 **Python 3.10 或更高版本**。在解压后包含六个目录的仓库根目录打开终端，运行：

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py --check-suite
```

当前版本的正常输出如下，字段顺序可能不同：

```json
{
  "capabilities": 78,
  "aliases": 37,
  "complete_suite": true,
  "missing_owners": [],
  "production_action": "none"
}
```

接着，预览刚才的材质诊断需要哪些资料：

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "blender.local:mode=diagnose,kind=material"
```

如果 `over_budget` 为 `[]`，去掉 `--plan` 即可取得正文：

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py "blender.local:mode=diagnose,kind=material"
```

这次会返回公共保护、公共约定、既有工程局部任务约定、Blender 基础和材质方法五份资料。`resources` 是资料清单，`resources[].text` 是正文，`tools` 是可用脚本的路径。**这三条命令不会打开工程，也不会代替助手给出诊断。**

如果机器上使用 `python3` 或 `py -3` 启动 Python，请相应替换命令开头。没有 Python 时，也可以从[公共保护](conventions/modules/01-guard.md)和下方各入口手动阅读。

### 部分安装

`conventions` 包含共用加载器和公共保护。只查询某类任务的方法时，将同一版本的相关目录并列放置即可，不必为了加载器单独安装媒体专业。

| 需要的资料 | 最少保留的目录 | 示例请求 |
|---|---|---|
| 已有项目的只读接手 | `conventions` | `rules.common:handoff=true` |
| 换目录或机器后的复工核对 | `conventions` | `rules.common:handoff=relocate` |
| 软件项目接手规约 | `conventions` | `rules.continuity` |
| 软件项目接手流程 | `conventions` + `pipelines` | `flow.dev:step=continuity` |
| Blender 材质诊断 | `conventions` + `blender` | `blender.local:mode=diagnose,kind=material` |
| 影视分镜表 | `conventions` + `film-design` | `film.directing:mode=shots` |
| 生成式模型原任务查询方法 | `conventions` + `model-generation` | `model.status` |

在这些目录的共同父目录运行：

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py --check
```

`complete_suite: false` 表示不是完整套件，`missing_owners` 列出缺少的入口。用 `--plan` 检查具体任务；选中的方法或资源缺失时，请补齐依赖。部分检查不能代替 `--check-suite`，实际制作还需核对专业方法列出的工具和资料。

## 功能地图

从想要的交付物出发选入口。下表中的链接都指向本仓库内可直接阅读的资料。

| 你要做的事 | 可以交给助手的工作 | 从这里开始 |
|---|---|---|
| 把故事变成可拍的镜头 | 拆解叙事节拍，安排机位、走位、视线、表演和声音，输出分镜表或导演方案 | [影视设计](film-design/SKILL.md) · [镜头表模板](film-design/assets/directing/shot-plan-template.md) |
| 制作产品广告、短剧或 MV | 选择制作路线，安排镜头依赖、检查点和返工顺序，判断能交成片还是素材包 | [产品视频](pipelines/modules/video/product-video.md) · [短剧](pipelines/modules/video/short-drama.md) · [MV](pipelines/modules/video/music-video.md) |
| 把确认的设计转成生成稿 | 编写关键帧、视频、首尾帧和修复提示词；按实际需要适配 GPT Image、Seedance 或 MiniMax H3 | [媒体制作](media-generation/SKILL.md) · [提示词编译](media-generation/modules/prompting/00-entry.md) |
| 从图片准备建模素材 | 检查输入、提取独立元素、制作或切分正侧视图，记录对象、侧别和来源 | [元素提取](media-generation/modules/images/11-element-extraction.md) · [双视图](media-generation/modules/images/12-dual-view.md) |
| 在 Blender 中制作或排错 | 处理建模、装配、材质、灯光、绑定、动画、几何节点、模拟和风格化渲染；也可只查一个局部问题 | [Blender](blender/SKILL.md) · [制作专项索引](blender/references/production/workshop/index.md) |
| 把参考图还原成可换机位的场景 | 区分实际几何、遮挡和虚焦，核对相机、白模方向、支撑关系和受影响对象 | [混合场景重建](blender/references/production/reference-reconstruction/scene-reconstruction-workflow.md) · [整景检查](blender/references/production/reference-reconstruction/scene-review.md) |
| 把三维产品放进实拍画面 | 检查相机跟踪、承载面、尺度、产品位置和合成效果，定位漂移或穿插 | [跟踪与合成](blender/modules/20-composite.md) · [检查指标](blender/references/composite/gates-and-metrics.md) |
| 生成或取回三维模型 | 选择文本、单图或多视图路线；区分新建、原任务查询、恢复等待、下载和格式转换 | [模型生成](model-generation/SKILL.md) · [技术验收](model-generation/modules/30-asset-review.md) |
| 接手长期软件项目 | 查找仍有效的设计决定，核对计划与实际改动，安排反例测试、规格审查和质量审查 | [工程规约](conventions/SKILL.md) · [开发流程](pipelines/modules/development/00-development-workflow.md) |
| 复盘已经结束的项目 | 核对交付指针、证据缺口和待保留工程；不自动恢复制作或清理文件 | [结项复盘](pipelines/modules/shared/80-completed-review.md) · [工程保留](conventions/references/production/engineering-retention.md) |

短剧、MV 和独立 3D 资产流程仍在试行。可以用自己的样本分阶段验证，不应把离线检查结果当作真实项目的端到端质量保证。

## 项目实例

描述任务时，最有用的四项信息是：**想拿到什么、已有哪一版、哪些内容不能变、本轮允许做到哪一步**。以下请求可以独立使用，不需要先建立完整项目。

### 一支 15 秒台灯广告

> 我要做一支 15 秒、16:9 的台灯广告，表现从傍晚到开灯阅读的变化。已有产品正面图和可编辑模型，商标和灯臂比例不能变。先给三个镜头的时间表，逐镜说明哪些可以直接生成，哪些适合用 Blender 合成。只做方案，不上传素材。

一份便于讨论的初稿可以是这样。这里的选择是示例，实际路线还要看产品资料和可用工具。

| 时间 | 画面 | 建议路线与复核重点 |
|---|---|---|
| 0–4 秒 | 傍晚的书桌，窗外最后一束光落在书页上 | 不露产品，可直接生成环境镜头。记下窗光方向和书本位置，留给下一镜。 |
| 4–10 秒 | 台灯入画，用 1 秒亮起，照亮书页 | 空场景与三维灯具分开制作。检查灯座接触、阴影方向、亮度过渡和上一镜的空间关系。 |
| 10–15 秒 | 镜头靠近灯臂，停在商标上 | 使用已确认模型和商标贴图，核对轮廓、文字与最后停留时间。 |

如果客户随后只要求“第二镜开灯慢一点”，可以继续说：

> 保持第二镜 6 秒不变，把原来的 1 秒亮度过渡改成 2 秒，从全亮停留时间中扣掉 1 秒。先列出要复核的画面和声音，不改第一、三镜，也不要重新生成整片。

这就是[产品视频流程](pipelines/modules/video/product-video.md)与[镜头统筹](pipelines/modules/video/70-shot-coordination.md)配合的方式。完整项目会经过**需求 → 设计 → 产品母版 → 分镜 → 提示词 → 关键帧 → 视频与交付**。只委托分镜时，到分镜就可以停。

如果客户又换了商标，先查哪些材质和镜头用到了它。假如相机跟踪也可能用到商标图案，先核对观测模板，再决定解算证据能否沿用。[跨镜头依赖](blender/references/production/reference-reconstruction/scene-impact.md#跨镜头依赖)可以将这种关系标成待核。已确认无关的镜头可保留，复核建议本身不授予修改权。

若广告要展示灯罩拆下再装回，交回[模型候选](model-generation/modules/30-asset-review.md#拆装动画模型)时要核对本版试动、相对行程、灯座固定和贴图来源。闭合静帧看起来一样，仍可能是整灯一起移动。原生建模和生成后加工都按同一用途验收，候选通过后仍由项目决定是否换版。

### 从一张参考图还原场景

> 我想把这张街角咖啡店照片还原成可换机位的 Blender 场景。先区分能从照片确认的结构和需要推断的部分，给出白模验收方案。招牌、门窗朝向和台阶高度关系是重点。暂时不要建模。

建议先看三类结果：**可观察事实**（轮廓、遮挡、透视线索）、**待确认假设**（背面、尺度、离镜区域）和**验证办法**（原机位投影、多视图、接触关系）。单张照片里看不到的结构不应被描述成已证实的几何。

进入制作后，可按[独立 3D 流程](pipelines/modules/30-3d-assets.md)选择原生建模、生成资产或混合重建。需要后续改款时，参照[可编辑工程交接](blender/references/production/workshop/handoff.md)，检验重开、换色、换印刷和复渲，而不只交一张效果图。

### 生成任务中断，避免重复提交

> 昨天提交的模型任务超时了，没拿到任务 ID。请先告诉我该核对哪些回执、怎样判断是不是同一次任务。本轮不查账号、不下载、不重提。

有 ID 时可按[原任务查询](model-generation/modules/generation/tripo.md)核对；缺少 ID 时先走[只读对账](model-generation/modules/generation/reconcile.md)，没有唯一匹配就停下。**超时不代表提交失败。** 恢复等待、下载原成果和另建转换任务是不同操作，不能相互替代。

### 在新会话里接手软件项目

> 只读接手 `<项目根>`。先只打开 `<导航文件>`，再按引用逐份读 `<获准文档清单>`。不要列目录、跟随链接、运行 Git 或项目脚本。准备改存储接口，请列出必须兼容的旧行为、已否决的方案、相关测试和依据。哪些还不能确认？只回答，不改文件。

把占位符换成实际允许的路径。列文件名也属于读取，有私区时应通过宿主隔离。只给上述权限时，助手应说明没有核对工作树，不能声称知道全部未提交改动。换了机器或目录时，再按[复工核对](conventions/references/project-relocation.md)区分能沿用的资料、要重新验证的依赖和受阻的动作。旧的写入或付费授权不会自动延续。

获准实施后，先固定需保持的行为和反例，再做局部修改。例如重构文件导入器时，核对同一份输入的输出、错误提示和受保护原件；检查脚本变化后要重跑相关用例。小修可以只写简要记录，跨模块变更应明确需求与测试的对应关系。参考[开发流程](pipelines/modules/development/00-development-workflow.md)和[变更单模板](pipelines/assets/development/change-brief.md.template)。

长期维护不靠助手记住旧聊天。项目可以沿用原有文档；需要重复检索时，再用[可选索引](conventions/assets/development/continuity.example.json)把主题、有效决定、代码路径和测试关联起来。工具不会自动初始化项目或把一项提案视作正式决定。

## 架构与工作原理

### 六个入口，三类职责

| 层次 | 负责回答 | 入口 |
|---|---|---|
| 工程规约 | 可以动哪些内容？用什么判断通过？哪些信息要留给下一次接手？ | [conventions](conventions/SKILL.md) |
| 任务流程 | 现在做哪一步？需要谁提供方法？检查失败应退回哪里？ | [pipelines](pipelines/SKILL.md) |
| 专业方法 | 具体怎样设计、制作、测量和交付？ | [film-design](film-design/SKILL.md) · [media-generation](media-generation/SKILL.md) · [blender](blender/SKILL.md) · [model-generation](model-generation/SKILL.md) |

```mermaid
flowchart TD
    A["用户目标、输入和授权"] --> B["主助手依据工程规约判断范围"]
    B -->|单项任务| C["选择专业方法"]
    B -->|跨阶段项目| D["选择流程与当前阶段"]
    B -->|只读复盘| E["核对已有记录和成果"]
    D -->|本阶段所需| C
    C --> F["给出方案，或按授权执行并验证"]
    F --> G["主助手核对结果与未测项"]
    G -->|已授权返工| B
    G --> H["返回结果、依据和待确认项"]
    E --> H
```

六个入口是知识分工，不代表必须启动六个 Agent。默认由一个主助手整合结果。视频项目中的建模任务仍归视频项目管理；模型服务的任务状态、Blender 的技术检查和用户对成片的确认，回答的是三个不同问题。

### 为什么可以只取当前任务需要的资料

- **发现入口**：每个 `SKILL.md` 说明适用范围、能力编号、可选参数和限制。助手根据自然语言判断要做的事，命令行加载器只接受明确的编号与参数。
- **选择方法**：各入口的 `assets/capabilities.json` 声明依赖和选项。例如[流程声明](pipelines/assets/capabilities.json)决定短剧第五阶段需要哪些资料，[媒体声明](media-generation/assets/capabilities.json)决定指定尾帧时补充哪些方法。
- **组合资料**：六个入口共用[规约层只读加载器](conventions/scripts/runtime/load_capability.py)。它先加入公共保护，再展开依赖、检查冲突、按路径去重并核算体量。未选择的可选扩展不构成安装前提。
- **实际执行**：`modules/` 放任务方法，`references/` 放专项说明，`assets/` 放模板与声明，`scripts/` 放工具。助手阅读返回的资料后，才根据输入、环境和授权决定是否调用具体工具。

例如“只写短剧第五阶段的视频稿，参考图是尾帧，有对白”会取到短剧检查要求、视频编译、声音和尾帧方法。助手应把参考图中的姿势安排在镜头结束时，保留对白，不重新设计角色，也不启动关键帧生成。

## 项目如何保存进度

下面是**新影视或三维制作项目**的示意，不是技能安装目录，也不是软件仓库必须采用的结构。

```text
lamp-ad/
├── README.md                    # 项目导航和布局标记
├── DOCS/                        # 已采用的需求、设计和评审
├── ASSETS/
│   ├── PRODUCT/                 # 产品母版
│   ├── REF/                     # 参考输入
│   └── RES/                     # 公用模型、贴图等资源
├── HUMAN/                       # 人工制作区
├── AGENT/                       # 助手受托工作区
│   ├── 00_SPEC/pipeline_state.md # 当前阶段、交付指针和下一步
│   ├── 02_PROJ/                 # 工作工程与生成产物
│   └── 03_QC/                   # 检查记录和证据
└── DELIVERABLES/                # 明确发布的版本与交接包
```

共同要求只维护在 `DOCS/project_spec.md`。工作输出和发布版分开；复工时先核对主状态、实际文件和人工已经完成的部分。[状态校验器](conventions/scripts/production/validate_state.py)可以发现阶段记录冲突或交付路径缺失，但不能代替人工审片。人工区和共享区只核对本次涉及的资料，不作为助手产物整库检查。

- 新项目按[制作工程规约](conventions/modules/20-production-projects.md)和[导航模板](conventions/assets/production/templates/project_readme.md.template)按需建立，旧项目不自动改名或迁移。
- 项目结束后可做[工程保留复核](conventions/references/production/engineering-retention.md)。待复核清单不是删除许可。
- 软件项目沿用自己的代码、文档、测试和版本管理方式，见[软件项目规约](conventions/modules/30-software-projects.md)。

## 命令行指南

以下示例均从**技能包根目录**运行。前两节只读取资料；只有最后的双视图示例会在指定的新目录中写文件。

### 查能力和预览组合

请求格式为 `能力ID:选项=值,选项=值`。不带选项时省略冒号。一次可以传入多个相容请求，同一批只选一个流程节点。只传能力编号和选项，不把素材路径、真实任务 ID 或密钥传给加载器。

下面各行相互独立，依次查询能力目录、分镜交接、短剧尾帧稿、Blender 混合重建、模型任务对账以及软件项目接手方法：

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py --catalog
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "film.directing:mode=shots" film.coordination
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "flow.drama:stage=5,branch=video" "media.video.prompt:platform=h3,mode=last-frame"
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "flow.asset:stage=3,branch=blender" scene-reconstruction
python -B -X utf8 conventions/scripts/runtime/load_capability.py model.reconcile
python -B -X utf8 conventions/scripts/runtime/load_capability.py "flow.dev:step=continuity"
```

| 输出或参数 | 怎么读 |
|---|---|
| `--catalog` | 查询当前版本的能力、参数和别名。表中的 `*` 表示必填，调用时不写星号。 |
| `--plan` | 预览会读取的资料，不返回正文。`bundle_bytes` 是去掉 `--plan` 后的预计整包字节数，不是 Token 数。 |
| `requests` / `dependencies` | 前者是你明确指定的请求，后者是加载器补入的依赖。 |
| `over_budget` | 空数组表示未超限；`bytes` 表示整包过大，`references` 表示专业参考超额。请按动作缩小范围，不要删掉必需检查。 |
| `production_action: "none"` | 加载器没有执行制作。即使选的是生成、下载或部署相关方法，也只取得资料。 |

`stage=5` 等编号只选择资料，不代表前四个阶段已经通过。新建或恢复制作项目时，先用 `stage=admit` 核对起点，例如 `flow.product:stage=admit`。具体分支见[任务流程](pipelines/SKILL.md#节点选择)。

一次最多请求 16 项，完整资料包上限为 60,000 字节。同一提示词编译或诊断任务累计最多两份专业参考；规约和指定的 H3 平台契约单列。重复读取、手动补读或拆批不重置上限。详见[资料预算与复用](media-generation/SKILL.md#按需加载)。

### 只读接手与换环境

下列命令均在技能包根目录运行。第一条只取[接手规约](conventions/references/project-handoff.md)，第二条预览换环境时与软件项目连续性流程配套的资料。两条命令都不会访问你的业务项目。

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py "rules.common:handoff=true"
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "rules.common:handoff=relocate" "flow.dev:step=continuity"
```

接手请求不能与生成、下载或修改工程等动作合批。若返回 `incompatible with read-only handoff`，请先完成只读核对，获准后再单独发起执行请求。不要把接手包当作执行授权或复用到执行请求。

### 只读盘点一个软件项目

仅在确认工具要检查的整个范围均获准读取时运行。若只获准查看几份文件，请按上面的例子逐份阅读。假设技能包和可信的 `my-app` 仓库位于同一父目录，先把示例路径换成实际项目根。

```shell
python -B -X utf8 conventions/scripts/development/project_context.py audit --root "../my-app"
```

没有 `continuity.json` 时，返回 `NEEDS_SETUP` 和退出码 `1`，并列出找到的常见文档。它表示没有配置自动索引，不表示项目损坏。可继续手动查阅已有文档；已配置索引的项目可以使用 `start` 读取相关主题、用 `review` 核对实际改动。详见[跨会话接手与变更复核](conventions/references/development/project-continuity.md)。

### 实际动手：切分双视图并准备模型输入

这个例子需要 **Pillow**，不需要 Tripo 账号。用自己的测试副本，假设 `../demo/lamp.png` 是左右等宽的两格图：左格为正面，右格为**物体自身的右侧**。请先确认方向、比例和裁切边界，确保 `split` 与 `views` 两个输出目录都不存在。

```shell
python -B -X utf8 media-generation/scripts/split_asset_sheet.py --source "../demo/lamp.png" --layout dual --object-id lamp --side right --output-dir "../demo/split"
```

第一步生成 `lamp_front.png`、`lamp_side.png` 和切分回执 `split_manifest.json`。打开两张图，确认没有切掉灯罩或底座，再继续：

```shell
python -B -X utf8 model-generation/scripts/generation/prepare_tripo_views.py --manifest "../demo/split/split_manifest.json" --output-dir "../demo/views"
```

第二步核对文件来源、摘要和 PNG 可读性，生成 `front.png`、`right.png` 与 `cli_inputs.json`。如果右格画的是物体左侧，第一步就应使用 `--side left`。这两步不上传、不建模，回执中的 `production_ready: false` 提醒你仍需[核对视图质量](model-generation/references/generation/tripo-views.md)。

## 常见问题

### 旧的加载命令还能用吗？

完整套件中的[旧媒体路径](media-generation/scripts/load_capability.py)会转发到同一套件的规约层实现。旧命令可以继续用，新脚本请直接使用 `conventions/scripts/runtime/load_capability.py`。更新时不要混装不同版本的目录。`--check-suite` 检查技能包结构，不检查宿主是否已经加载。

### 要装哪些依赖？

查目录、读资料和软件项目接手工具只需 Python 3.10+ 标准库。制作工作区检查请使用 Python 3.12+。图像处理常用 Pillow，部分几何或跟踪工具需要 NumPy、OpenCV。实际场景采集、建模和渲染需要可用的 Blender 环境。用 Tripo 提交或查询任务时，另需[官方 CLI](model-generation/references/generation/tripo-cli.md)及相应凭据。按所用脚本准备依赖即可。

### 可以直接上传素材或生成成片吗？

技能包没有内置账号或统一生成后端。助手需要可用的执行通道，并在上传、付费和重试前核实授权。只有分镜、提示词或片段时，应按实际成果交接；未组接和验证的片段不能称为成片。工作规约也不能替代宿主的权限控制。

### 怎样复现一次结果或报告问题？

记录提交号、宿主与版本、操作系统、脱敏后的请求、预期与实际结果。`main` 会更新，复现时请使用相同提交。分享前移除密钥、账号、私人路径和客户素材，不要粘贴完整运行日志。可用[冻结案例回放](blender/references/production/reference-reconstruction/scene-replay.md)复核场景诊断；回放命中预期不等于作品通过验收。

## 版本与来源

本页对应公开开发分支 `main`。[早期 P3 预发布](https://github.com/Satsuki-Industry/SI-Harness-Skills/releases/tag/v0.3.0-preview.20261216)是独立的历史版本，不随分支更新。升级前请保留现有配置和本机资料，先在独立副本中验证六个入口及你常用的任务。

公开版使用通用占位符和公开参考资料，不包含实际项目素材。跟踪回归清单默认为空，请准备自己有权使用的样本。[第三方声明](media-generation/references/third-party-notices.md)只适用于其中列出的上游材料，不是整个套件的许可证。
