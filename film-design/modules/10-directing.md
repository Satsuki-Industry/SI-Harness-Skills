# 导演与分镜

## 适用范围

本模块将剧本、梗概或需求转为可拍摄的导演决定。导演负责节拍、调度、镜头覆盖、表演与声音意图。已确认方案直接沿用。资料冲突时依次保护用户锁定的资产、已批准的剧本、最近确认的导演方案，标明影响范围，未经批准不得改写。

- 美术决定身份、造型、服装、场景和道具；空间模块核实机位、动线及轴线；表演模块细化可见动作；风格模块负责画幅、光色与成像。仅在需要对应判断时调用[专业入口](../SKILL.md)。
- 镜号管理、依赖、版本和交接调用[镜头统筹](../../pipelines/modules/video/70-shot-coordination.md)。工程记录遵循[制作规约](../../conventions/modules/20-production-projects.md)，业务通过条件以[适用规约](../../conventions/SKILL.md)和已确认规格为准。偏离要求须显式声明 `override`。
- E/F 模式提供设计约束。最终提示词由[媒体编译](../../media-generation/modules/prompting/00-entry.md)按真实平台编写；设计本身不执行生成、剪辑或付费重试。
- 多人交叉、遮挡揭示、匹配剪切或复杂运镜仅看静帧难以判断时，可指定[三维预演](../../blender/references/production/workshop/previs.md)。交给空间设计的不是成片要求，而是待验证的问题：哪个节拍前不能看见什么、谁越过谁、切后视线落在哪里。以镜号、节拍、轴线两端、主体与遮挡体、允许越轴的理由约束试拍。先静帧排节奏，只有争议动作补连续段；反向运动须区分角色折返、镜头越轴与有意跳切。审片意见回写原镜头方案，不能以自动检查裁定叙事。

## 模式与交付

仅选请求所需模式。同一场景需要多个专业决定时，可合并读取；仍按实际依赖确认。完整设计按下列步骤推进，G 贯穿有关镜头。短答可仅使用本模块；正式表单和专项任务按表读取对应资料。资料包不是验收结论，未覆盖的必要步骤仍须补读。多镜共享不变量时复核 G；修复导致重排镜头时，重新核对受影响的运动与剪辑方案。

| 模式 | 交付 | `mode` 与手动入口 |
|---|---|---|
| A | 导演分析、潜台词与视觉命题 | [analysis](../references/directing/design-development.md) |
| B | 节拍表 | [beats](../assets/directing/beat-sheet-template.md) |
| C | 导演手册与视觉约束 | [book](../assets/directing/director-book-template.md) |
| D | 分镜表与镜头覆盖 | [shots](../assets/directing/shot-plan-template.md) |
| E | 关键帧策略 | [keyframe](../assets/directing/keyframe-prompt-template.md) |
| F | 运动设计与首尾帧衔接 | [motion](../references/directing/motion-design.md)、[视频模板](../assets/directing/video-prompt-template.md) |
| G | 跨镜身份、地点与连续性 | [continuity](../references/directing/continuity-bible.md) |
| H | 声音与对白方案 | [sound](../assets/directing/sound-plan-template.md) |
| I | 剪辑与组接方案 | [edit](../assets/directing/edit-timeline-template.md) |
| J | 评分或失效诊断 | [qc](../assets/directing/qc-checklist.md)、[repair](../references/directing/finish-and-repair.md) |

## 设计步骤

1. **范围**：确认交付物、时长、画幅、体裁、参考资产、须保留与禁止项。按时长与平均镜长估算镜头数。低影响假设须注明；关键歧义先核实。使用用户语言，未指定工具时不得推定平台能力。
2. **剧本分析**：从表面事件、观众疑问、内外冲突和潜台词推导情绪转折，提出一项可观察的视觉变化。非叙事项目改用传播主张与可见证据。输入和分析详见[设计细则](../references/directing/design-development.md)。
3. **节拍**：以压力、关系或信息变化划分节拍，不以切镜代替节拍。记录功能、起终态和可见动作。非叙事项目按引入、演示、主张、收尾等实际结构划分。
4. **风格依据**：明确是否指定导演。已指定时按[风格方法索引](../references/directing/director_styles/README.md)只选一份，依次考虑导演方法、体裁、项目基调与缺省值；多项冲突时说明取舍。提取方法，不复刻真实作品的具体镜头、人物、台词或情节。
5. **导演手册**：明确镜头语法、光向、色彩、时代、表演、节奏、声音与跨镜不变量。关键约束应使不同执行者得到兼容结果。按需核[光色](../references/directing/lighting-and-color.md)和[体裁](../references/directing/genre-playbooks.md)。
6. **调度**：先确定主体起点、移动原因、与人或道具的接触、终点及视线，再选择摄影机位置。正式分镜和复杂场面须核[走位方法](../references/directing/blocking-and-staging.md)。
7. **分镜**：节拍与调度明确后再编表。逐镜记录镜号、时长、地点、叙事功能、景别、焦段、角度、运镜、动作起止、光向、连续性、转场与风险。按[镜头语法](../references/directing/cinematic-language.md)核对九类功能、轴线、视线、银幕方向及 30° 规则。原故事事实应能对应镜号和可见证据。
8. **关键帧**：稳定构图可用首帧；需明确终点时用首尾帧；跨镜身份和位置依赖采用逐镜关键帧。每幅须体现动作、关系或信息变化。未通过适用检查不得进入视频生成。
9. **工具适配**：根据实际输入核实[图像](../references/directing/image-model-adapters.md)或[视频](../references/directing/ai-video-tool-adapters.md)能力；不得臆造参考绑定、音频、镜头控制或时长参数。
10. **动作交接**：按真实控制方式选择 S1 仅运动、S2 完整描述、S3 首尾帧桥接或 S4 多镜时间码。结构与示例见[运动设计](../references/directing/motion-design.md)，措辞按需查[术语参考](../references/directing/prompt-lexicon.md)。
11. **声音**：区分室内底噪、环境、拟音、重点音效和配乐。对白明确说话人，单段以一人为主。按需查[声音与对白](../references/directing/sound-and-dialogue.md)。
12. **剪辑**：注明片段顺序、入出点、余量、转场及底层音轨。匹配剪辑须联合设计相邻首尾态。素材不等于成片。见[剪辑方法](../references/directing/editing-and-assembly.md)。
13. **诊断**：按[声音、剪辑与诊断细则](../references/directing/finish-and-repair.md)核对所有症状和共同根因。按[失效索引](../references/directing/failure-modes.md)只读相关编码；先修最小原因，必要时退回设计。未提供产物时不得虚构诊断对象。涉及生成须另核授权与停止条件。

## 交付复核

- 每镜须有明确功能。每段只保留一个主动作和一个主导运镜，允许固定机位；环境变化应服务动作。人物情绪须有可见行为及结束状态。
- 身份、服装、光向、时代与地理约束跨镜保持一致，同场提示词逐字复用已确认的不变量。相邻镜头至少相差两个景别，刻意匹配剪辑除外。负面约束仅列本镜可指认的实际风险。
- 单项请求仅交付对应结果，不主动扩展为影评或整片方案。一句话需求仅列一行假设和一屏以内的结果。单镜提示词最多附三行说明和一项平台规则；未提供故障原件时仅给诊断依据、修复顺序、改写形式及至多一个关键问题。产品特写按需查[微距方法](../references/directing/product-and-macro.md)，排期与交接查[制作参考](../references/directing/production-workflow.md)。
