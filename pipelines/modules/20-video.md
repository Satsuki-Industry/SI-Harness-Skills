
# 生产管线入口

本 Skill 属于管线层：选择流程、检查阶段条件、调用专业能力并维护项目状态。
产品视频是其中一种管线；短剧和 MV 各有自己的流程，不继承产品母版或商业广告要求。
本文件及模块内的资源裸路径相对本 Skill 根目录；其他 Skill 的资源以 Skill 名限定。

## 1. 选择管线

| 用户目标 | 管线模块 | 状态标记 / 校验 schema |
|---|---|---|
| 产品介绍、品牌广告、TVC，产品身份与保真是主要约束 | [产品视频](video/product-video.md) | `product-video` |
| 短剧、剧情片段、角色对白与连续叙事 | [短剧](video/short-drama.md) | `short-drama` |
| MV、音乐视频，以音乐时间轴组织影像 | [MV](video/music-video.md) | `music-video` |
| 单个模型、资产组、3D场景；视频项目内资产子任务 | [3D资产](30-3d-assets.md) | 独立项目 `3d-asset`；子任务沿用所属管线标记 |

以当前作品的主要交付目标选择，不因出现产品就自动走产品广告，不因有背景音乐就自动走 MV。无法从需求判断且会改变流程时再澄清。
已有项目优先读取其 `00_SPEC/pipeline_state.md` 的管线标记；用户明确变更类型时，记录变更并核对受影响产物，不静默套用另一条流程。

## 2. 新建或恢复

用户说明项目已结束、仅复盘或用旧项目验证套件时，先进入[已结束项目复盘](shared/80-completed-review.md)，不执行下列续作步骤。Agent 状态只覆盖已同步的工作；人工制作或外部工具的成果可能未回填，记录缺口不能当作生产失败。

1. 涉及项目落盘时加载 `conventions/modules/20-production-projects.md`，沿用其目录、状态、命名和证据约定。
2. 新建项目只读所选管线。产品视频保留其现有模板；短剧/MV 使用各自模块指定的状态模板。
3. 恢复项目先运行 `conventions/scripts/production/validate_state.py <项目根> --schema <所选schema>`，核对实际产物、人工/外部工具完成范围与状态后继续。缺少登记不直接触发重做；只有未知范围会改变下一步时才向用户澄清。
4. 各阶段按模块契约推进；已有授权和已确认成果继续有效，内容或关键输入发生变化时才复核受影响部分。
5. 只加载当前阶段需要的能力，不因启动管线就读取整套专业手册。

### 会话卫生与执行交接

- 阶段切换或长会话中出现明显交互延迟时，先把已确认决定、完成文件、失败/未知项、在途任务标识、已用预算和下一步写入既有项目文档，再按需要分阶段续作；不强制每阶段新建聊天，不把会话记忆作为恢复依据。
- 恢复仍按上述状态与实际产物核对；在途任务先查询，不能因换会话重新提交。生图等待和反馈按 `media-generation/modules/images/10-image-production.md` §3.1–§3.4 执行。
- 日志中的累计 token 用量不等于当前上下文长度；可观测时区分单次输入、上下文窗口与累计消耗。没有证据时不设固定 token 致慢阈值，也不把网络、服务排队或模型延迟归为同一原因。

## 3. 调用专业能力

影视设计先进入 `film-design`，再按下表读取所需模块；不因进入专业入口就加载所有设计方法。

| 当前工作 | 入口 |
|---|---|
| 广告策略与产品卖点 | `film-design/modules/60-commercial.md`（产品广告需要时） |
| 剧情解释、导演方案、镜头、表演调度、剪辑意图 | `film-design/modules/10-directing.md` |
| 美术与资产母版、电影风格 | `film-design/modules/20-art-direction.md`、`film-design/modules/50-cinematic-style.md` |
| 空间、轴线、情绪与动物拟人表演 | `film-design/modules/30-spatial-layout.md`、`film-design/modules/40-performance.md` |
| 编译图像/视频提示词、对白口型、续接 | `media-generation/modules/prompting/00-entry.md` |
| 镜号、连续性、队列与返工范围 | `pipelines/modules/video/70-shot-coordination.md` |
| 图像资产、模型生成 | `pipelines/references/shared/asset-routing-contract.md`；明确的Blender制作直接进入 `blender` |
| 建模、渲染、相机跟踪、产品合成 | `blender`，在其内部选择制作或合成模块 |

## 4. 公共边界

- 作品类型模块拥有自己的阶段与放行条件；专业能力提供方法和证据，规约层管理记录格式。
- 单项请求直接进入专业 Skill；项目存在时同步维护相关状态，不强制重新经历全部阶段。
- 状态只记录已发生的事实；脚本完成、技术通过、视觉验收和用户确认分别说明。
- 单 Agent 模式保持有效。新增管线应增加模块及必要的 schema/模板，不新增同层顶级 Skill。
- 短剧与 MV 模块是试行流程，尚待真实项目验证；模块可用于编排，不代表已经验证自动成片能力。最终剪辑与音频制作按项目明确的工具和交付范围执行。
