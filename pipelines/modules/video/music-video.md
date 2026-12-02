# MV 与音乐视频管线（试行）

## 路径适用边界（新v2优先）

先按规约层识别布局。新v2唯一共同要求在容器DOCS/project_spec.md（Agent状态引用../DOCS/project_spec.md），已采用brief／设计／剧本／分镜及业务评审归DOCS，Agent草稿可留01_DOC。共享资产归ASSETS，发布版归DELIVERABLES，工程／未发布输出和状态仍在Agent工作区。
下文阶段表及恢复示例中的00_SPEC/project_spec.md、01_DOC和04_ASSETS只适用于旧布局的具体落点，不要求新v2复制共同事实。新任务渲染／读取实际共同要求，恢复时v2读../DOCS/project_spec.md、旧布局读00_SPEC/project_spec.md；状态／决定仍读Agent的00_SPEC。新文件名使用ASCII安全slug。旧schema、历史路径和角色ID不自动改写。


适用于音乐时间轴主导的影像作品。背景配乐的存在本身不触发本管线。
本模块管理音乐版本、段落、镜头时间和交付；画面设计、提示词与生成由专业 Skill 执行。

## 建立或恢复

- 遵循 `conventions/modules/20-production-projects.md`；状态标记为 `<!-- pipeline: music-video -->`。
- 从规约层点名复制项目定义与决策模板；状态使用 [MV 状态模板](../../assets/video/music-video/pipeline_state.md.template)。
- 恢复时运行 `conventions/scripts/production/validate_state.py <项目根> --schema music-video`，核对实际使用的音乐文件及其版本。
- 先确定全曲/节选、时长画幅、是否有人声表演与口型，以及交付是镜头素材还是包含最终剪辑的成片。

## 阶段契约

文档命名为 `<作品>_<文档类型>_V<N>.md`。音乐原文件在 `04_ASSETS/REF/`；角色、场景和视觉母版在 `04_ASSETS/RES/`。

| 阶段 | 输入 | 输出 | 进入下一阶段前核对 |
|---|---|---|---|
| ① 音乐与制作需求 | 音乐文件、歌词/想法、制作目标 | `00_SPEC/project_spec.md` + `01_DOC/<作品>_音乐需求_V1.md` | 音乐版本、使用区间、时长画幅、表演与交付范围明确；不能凭空填写未分析的 BPM |
| ② 段落与视听设计 | 已选音乐与需求 | `01_DOC/<作品>_视听方案_V1.md` | 段落起止时间、情绪走向、视觉母题、表演/叙事比例及转场意图有依据 |
| ③ 视觉资产锁定 | ② 的方案 | `04_ASSETS/RES/<作品>_资产母版_V1.md` 与引用资产 | 角色、服装、场景、色彩、道具跨段一致；不强制产品身份 |
| ④ 节拍与镜头设计 | 音乐时间轴、方案、母版 | `01_DOC/<作品>_分镜脚本_V1.md` | 每镜音乐时间区间、时长、动作/表演起终态、节奏点与组接方式明确 |
| ⑤ 提示词编译 | 已接受分镜、参考与音乐约束 | `01_DOC/<作品>_分镜提示词_V1.md` + `00_SPEC/gates.json` | 区分原曲、参考音频、生成声音的用途；人声表演时检查口型，不能承诺模型精确逐拍执行 |
| ⑥ 关键帧生成 | ⑤ 的提示词与参考 | `02_PROJ/aigc/images/` + 关键帧门记录 | 视觉母题、身份与动作边界符合分镜；连续镜段和剪切转场分开处理 |
| ⑦ 视频与音乐组接 | 已接受图、视频提示词、锁定音乐 | `02_PROJ/aigc/video/` + POST/SEQUENCE 记录；完成的输出放 `05_OPS/` | 与真实音乐时间轴比对，检视节奏、动作峰值、转场、口型与整段情绪 |

音乐版本或剪辑区间改变后，先重查段落和镜头时间映射；不将旧节拍表直接沿用到新音频。
明确哪些同步由生成承担、哪些在剪辑中完成。原曲是否保留由项目决定，不默认用生成音轨替代原曲。

## 能力路由与质检

- ②④：`film-design/modules/10-directing.md`；美术与风格用 `film-design/modules/20-art-direction.md` / `film-design/modules/50-cinematic-style.md`，表演用 `film-design/modules/40-performance.md`。
- ⑤：`media-generation/modules/prompting/00-entry.md` 的推演、目标平台、音频和续接模块；参考音频能力先核实再使用。
- ⑥⑦：相应生成执行与平台；三维资产、程序化视觉或合成需要时进入 `blender`。
- 镜头时间、生成队列与版本：`pipelines/modules/video/70-shot-coordination.md`。
- 采用 [影视生成检查](../shared/90-shared-checks.md)。精确逐拍组接和音频混音依赖实际剪辑工具；未完成时只交接真实已产出的素材与时间表，状态注明剩余工作。

## 规范偏离

`override: project-conventions §1.2 —— 本管线文档用作品名前缀代替品牌与产品前缀，文档类型采用音乐需求/视听方案/资产母版/分镜脚本/分镜提示词；目录、_V<N>、状态和证据契约不变。`

本流程尚待真实 MV 项目验证；静态校验和路由走查不能替代音乐同步与视觉验收。
