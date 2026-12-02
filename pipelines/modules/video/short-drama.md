# 短剧与剧情片段管线（试行）

## 路径适用边界（新v2优先）

先按规约层识别布局。新v2唯一共同要求在容器DOCS/project_spec.md（Agent状态引用../DOCS/project_spec.md），已采用brief／设计／剧本／分镜及业务评审归DOCS，Agent草稿可留01_DOC。共享资产归ASSETS，发布版归DELIVERABLES，工程／未发布输出和状态仍在Agent工作区。
下文阶段表及恢复示例中的00_SPEC/project_spec.md、01_DOC和04_ASSETS只适用于旧布局的具体落点，不要求新v2复制共同事实。新任务渲染／读取实际共同要求，恢复时v2读../DOCS/project_spec.md、旧布局读00_SPEC/project_spec.md；状态／决定仍读Agent的00_SPEC。新文件名使用ASCII安全slug。旧schema、历史路径和角色ID不自动改写。


适用于以角色、冲突、表演、对白与连续叙事为核心的作品。作品出现商品时也不自动变成产品广告。
本模块定义编排与阶段契约；导演、美术、表演、提示词与生成方法仍归各专业 Skill。

## 建立或恢复

- 工程约定遵循 `conventions/modules/20-production-projects.md`；状态标记为 `<!-- pipeline: short-drama -->`。
- 从规约层点名复制 `project_spec.md.template`、`decisions.md.template`；状态文件使用本 Skill 的 [短剧状态模板](../../assets/video/short-drama/pipeline_state.md.template)。README、Architecture 和质检记录按规约层维护。
- 恢复时运行 `conventions/scripts/production/validate_state.py <项目根> --schema short-drama`，读取定义、状态、决策和当前引用版本。
- 先确定交付是单镜、场次、单集还是多集，以及是否包含最终剪辑；只推进已授权范围。

## 阶段契约

文档以 `<作品>_<文档类型>_V<N>.md` 命名。角色/场景母版放 `04_ASSETS/RES/`，参考输入放 `04_ASSETS/REF/`。

| 阶段 | 输入 | 输出 | 进入下一阶段前核对 |
|---|---|---|---|
| ① 剧本与制作需求 | 剧本、梗概或口述需求 | `00_SPEC/project_spec.md` + `01_DOC/<作品>_剧本需求_V1.md` | 叙事范围、角色关系、时长画幅、交付范围与未定项明确 |
| ② 导演与声音方案 | ① 的需求与剧本 | `01_DOC/<作品>_导演方案_V1.md` | 场次意图、表演强度、视听风格、对白/旁白/声音策略已接受 |
| ③ 角色场景资产 | ② 的方案 | `04_ASSETS/RES/<作品>_资产母版_V1.md` 及其引用的角色、服装、场景、道具资产 | 身份、服化道、空间与跨场次变化有依据；不要求产品母版 |
| ④ 分镜与表演设计 | 剧本、方案、母版 | `01_DOC/<作品>_分镜脚本_V1.md` | 镜号、空间轴线、动作与情绪起终态、对白归属、覆盖和剪辑关系明确 |
| ⑤ 提示词编译 | 已接受的分镜与资产 | `01_DOC/<作品>_分镜提示词_V1.md` + `00_SPEC/gates.json` | 经 `media-generation/modules/prompting/00-entry.md` 推演，平台/输入模式、声音口型、参考绑定与分段可行 |
| ⑥ 关键帧生成 | ⑤ 的提示词与参考 | `02_PROJ/aigc/images/` + 每图关键帧门记录 | 身份、视线、手部/动作、空间和情绪可读性通过；首尾态支持计划动作 |
| ⑦ 视频声音与组接 | 已接受关键帧、视频提示词和声音方案 | `02_PROJ/aigc/video/` + POST/SEQUENCE 记录；完成的渲染或剪辑输出进 `05_OPS/` | 对白说话人/口型、表演、动作、轴线、声音接续和整段节奏通过 |

每关确认记录在状态/决策中。用户已接受的现有剧本和方案可作为对应阶段输入，不要求重新创作。
真实生成尾态用于续接，不能用计划尾态替代；对白与动作冲突时先定位受影响镜头再局部返工。

## 能力路由与质检

- ②④：`film-design/modules/10-directing.md`；美术走 `film-design/modules/20-art-direction.md`，空间走 `film-design/modules/30-spatial-layout.md`，情绪重点镜头走 `film-design/modules/40-performance.md`。
- ⑤：`media-generation/modules/prompting/00-entry.md`，按平台、声音与续接选择模块。
- ⑥⑦：执行 Skill 与平台；需 3D 或合成时进入 `blender`，不默认所有镜头走 3D。
- 编号、连续性与生成依赖：`pipelines/modules/video/70-shot-coordination.md`。
- 共同门禁与证据见 [影视生成检查](../shared/90-shared-checks.md)。最终剪辑若超出当前工具能力，交付已确认素材与剪辑交接包，状态标明尚未成片。

## 规范偏离

`override: project-conventions §1.2 —— 本管线文档用作品名前缀代替品牌与产品前缀，文档类型采用上表的剧本需求/导演方案/资产母版/分镜脚本/分镜提示词；目录、_V<N>、状态和证据契约不变。`

本流程尚待真实短剧项目验证。不得把完成目录初始化或静态校验写成整条生产能力已验证。
