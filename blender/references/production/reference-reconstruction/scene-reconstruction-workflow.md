# 概念图到 Blender 混合场景还原

用于完整场景还原；单个图像、资产或已有模型加工不强制跑本流程。入口仍为 `blender` 的参考重建模块；作品阶段归 `pipelines/modules/30-3d-assets.md`（视频内任务沿用原管线）。当前单 Agent；制作支线表示依赖分流，不表示启动多 Agent 或并发提交生成。

## 1. 确定唯一目标概念图

| 输入方式 | 动作 | 开始正式还原前的条件 |
|---|---|---|
| 用户明确指定某张概念图 | 直接登记该图，不另出设计方案 | 记录原文件、SHA256、指定依据、禁止漂移项 |
| 文字、参考图或两者结合，但没有指定还原目标 | 解析内容/用途/风格和参考职责；影视设计需要时按 `film-design/modules/20-art-direction.md` 与 `30-spatial-layout.md`；概念出图交 `media-generation/modules/images/10-image-production.md` | 在允许变化的维度生成多张独立方案供用户选择；数量和费用沿用授权，未指定先明确范围；用户选定后锁定唯一目标 |

风格参考不自动等于还原目标。不能把第一张、最高自评分或截图中的示例自动当用户选择。保留未选方案，不将多方案混成一个未批准场景。记录固定镜头/可复用场景/可漫游环境、画幅、需要还原的空间范围与尺度来源；单图通常不能确定真实深度、焦距或隐藏结构，假设须显式标记。

## 2. 分析全景，登记对象与制作路线

先按 `spatial-reconstruction.md` 做空间假设，再做物体清单：相机区域、投影、前中后景、遮挡、接触/支撑、高程、连接、主比例和尺度锚点。光、雾、天空和负空间不为了凑清单而全部建成网格。

每个**资产原型**保留稳定 `object_id`、参考区域、可见事实、P0/P1/P2、结构/材质/身份、完整性、补全依据、`classification=blender|tripo|skip`、制作理由、目标尺寸/朝向/接触锚点与证据强度。多个摆放位置用不同 `instance_id` 指回同一原型；不重复生成同一个资产。混合物件按实际装配界面拆子对象，用原有 Part Graph 关联，不新增兼容枚举。

| 选择依据 | 主要路线 |
|---|---|
| 墙/地/台阶/月台等空间骨架；尺寸/结构/装配/重复关系要求精确 | Blender 原生，按现有 Boolean、曲线、Array、几何节点或直接建模方法 |
| 独特雕塑/装饰/风格化道具，生成的细节收益高且几何误差可控 | Tripo 资产支线，另保留整景空间约束与后处理预算 |
| 规则骨架 + 独特外壳/装饰 | 按子对象分流；共享尺度与接口，不能把同一实体重复摆放 |
| 已有合格模型 | 复用并检查；不是为了走流程重新提取/生成 |

复杂或有机不自动等于必须生成；规则或机械也不自动禁止生成。以用途、可编辑性、身份保真、工期与预算解释选择。全场景分析的覆盖范围不等于实际需要出元素图的范围。

## 3. 先搭可逆 box/blockout，建立共同空间基准

在目标锁定、最小空间分析完成后，通过既有 `blockout_entry` 检查，再搭 box；不要等所有资产生成完才决定机位和布局。允许用简单体量快速反证初始分析，再局部更新路线。保留 R0–R4 和 Router 的单一状态权威，不创建场景还原专用阶段机。

- 用任务集合和占位体表现空间骨架、主要道具与接触点；记录 object_id、instance_id、尺寸、变换、朝向和来源，必要时记录已知假设范围。
- 相机在求解期 provisional；检查参考机位白模叠图、负空间、遮挡、P0 剪影、结构连接及顶/正/侧交叉视图后再锁定。不能把概念图像素直接当米。
- box 是空间/比例基准，不是成品；R1 的白模评分、失败响应和用户暂停点仍按参考重建模块。主要布局未过，不开始正式细节资产堆砌。
- 可用 `scripts/production/reference-reconstruction/scene_assembly.py blockout` 建立登记的任务占位体；脚本不会自动求相机、推断物体或宣告 R1 通过。

## 4. 按依赖执行两条资产制作支线

### A. Blender 原生

R1 通过后，按已确认空间约束和 Part Graph 完成对应原生物体。空间骨架可从占位体细化，保留单独原型与可复用实例；用现有领域模块处理拓扑、结构、程序化、材质等。制作与生成支线可交错推进，不要求全部原生物体完成才生成道具。

### B. 生成资产（用户的 3、4、5 步）

1. **识别/提取/补全**：识别以全景为准，出图只覆盖 `tripo` 子集和当前所需参考。按 `media-generation/modules/images/11-element-extraction.md` 用真实图像条件编辑提取，当前偏好 Nano Banana Pro 路线；先核对确切模型/参考输入能力和授权，不凭名称猜接口、不静默换服务。SAM3 不作为默认前置依赖。该偏好来自用户试用反馈，不写成跨场景性能定论。
2. 可按对象映射制成白底四宫格，再用 `media-generation/scripts/split_asset_sheet.py` 裁成独立图；尾页不满四件保留空格，不复制物件补满。可辨认的附着零件不强制全部拆成独立资产，按当前装配/生成单元决定。未知重要隐藏结构返回缺口；合理补全记录依据与授权，生成补全不算观察真值。
3. **同图双视图**：按 `media-generation/modules/images/12-dual-view.md` 在一张图上左 front、右为物体明确的 left 或 right；同一身份、正交、相同比例尺、完整边界和干净背景。物体侧面语义与画面位置分开。审图后按固定格裁切，不独立拉伸/居中缩放两张来伪造比例一致；裁后再次检查边界。
4. **Tripo**：只把已合格的两张独立视图及切图回执中的真实侧别交给 `model-generation/modules/generation/tripo.md`，使用官方CLI；先按回执准备精确front/left/right输入文件名，不直接提交通用side.png，也不是把整张双视图板当单个物体上传。保存 object_id/task_id、输入哈希、视图语义、参数、实际成本、模型及材质来源；等待未知时查询原任务，不重提。
5. 模型返回后先做文件、身份、轮廓、缺件、几何/贴图技术检查，再复制到 Blender 加工。API success 不代表资产合格；不合格只返修受影响对象，不推倒已接受场景。

已有合格元素图或双视图可直接复用；单项只要提取/双视图/Tripo时不要求整景 box。概念图未锁定时可做明确授权的可丢弃技术探针，但不能冒充正式资产验收。

## 5. 把资产放回占位位置，再验整景

每件资产检查通过即可归位，不必等整批结束。使用稳定 ID 对照已接受的占位体，校准源坐标轴、正面、接触锚点、统一尺度与实例旋转，替换体量而不移动已接受相机。

- 原始 Tripo 文件保留；导入/转换后的任务对象和原生物体在 Blender 中按明确根对象登记。先确认导入内容、层级、依赖和源单位；不对整个场景按名称模糊匹配或全选操作。
- `scene_assembly.py place` 可把**已经导入的独立任务根对象**归位。它不负责下载、自动导入未知文件、识别模型上方向或猜相机；源轴修正、源接触锚点及等比缩放必须显式提供。
- 一个 asset 可有多个 instance，但每个实例须是自己的对象层级；共享网格数据可以，不能把同一个对象移动到两个位置。
- 使用锚点和等比缩放，禁止为了塞进 box 任意非等比拉伸。尺寸/剪影不匹配时检查源资产、尺度假设或该局部占位，不偷偷改相机。
- 确认已回填后将原占位体隐藏而非删除；保留变换、来源和恢复证据。原生直接细化的物体也要记录其对应代理/Part ID，不能重复保留可见替身。
- 总体验收包含参考相机叠图、交叉视图空间、接触/支撑/穿插、实例数量、比例/朝向、材质风格与光照。归位工具成功仅为技术执行，仍按既有 R2/R3/R4 和所属管线业务门放行。

## 6. box / 归位工具操作契约

从 `assets/production/reference-reconstruction/scene_assembly.plan.template.json` 复制到实际任务分析目录；这是**未确认模板**，占位符不能直接运行。所有输入路径相对计划表所在目录解析，也可给明确绝对路径。已有用户指定/选图的对话或决策引用填入`confirmation_evidence`；脚本只校验记录，不会制造批准事实。

| 计划字段 | 语义 |
|---|---|
| concept | 指定/选定模式、原图路径和SHA256；须与既有参考分析的primary图一致 |
| coordinate_frame | Z向上、米，scale_basis填真实依据或明确的设计尺度假设；工具按当前scene.unit_settings.scale_length换算为Blender坐标，保留单位设置；不从图像自动测米 |
| assets | object_id原型、blender/tripo/skip及理由、完整性和可推断补全依据；详细观察与Part Graph沿用既有文件 |
| instances | 唯一instance_id和proxy_name；position为box**局部底部中心锚点**的世界位置；dimensions按局部XYZ，rotation_degrees为XYZ欧拉角（度） |
| placement | 已导入/原生准备好的独立roots；source_anchor是变换前**场景世界坐标（Blender Unit）**中的接触点；source_rotation_degrees把源朝向校正到box局部朝向；uniform_scale只允许一个正数；备注解释坐标轴/尺度，provenance记录源文件SHA与可用task_id |

相机在Blender正常工作流中求解并验收，本脚本只操作登记box/资产。调用前按基础模块取得实际可执行路径并赋给`$blender`；以下是PowerShell参数形状，输入/输出改为真实任务路径，不使用factory-startup：

```powershell
& $blender --background 'working.blend' --disable-autoexec --threads 2 --python-exit-code 1 --python 'scripts/production/reference-reconstruction/scene_assembly.py' -- blockout --plan 'scene_plan.json' --reference-dir 'reference_artifacts' --output 'blockout_V1.blend'
# 完成既有R1验收；导入/检查资产，另存含登记根对象的工作副本后：
& $blender --background 'staged_assets.blend' --disable-autoexec --threads 2 --python-exit-code 1 --python 'scripts/production/reference-reconstruction/scene_assembly.py' -- place --plan 'scene_plan.json' --reference-dir 'reference_artifacts' --instance 'prop_01_a' --output 'placed_V1.blend'
```

这些脚本路径相对Blender Skill根；实际调用可给绝对路径。`--check-only`只做计划与参考门的只读检查，不加载/检查Blender对象，也不输出工程。blockout执行既有`blockout_entry`检查；place执行既有`blockout`累计检查。Router另行负责阶段许可、视觉暂停点与放行，不以工具返回成功替代这些决策。

目标`.blend`及同名`.assembly.json`回执必须不存在；脚本不覆盖输入工程，不清空场景、不改camera/World、不删除proxy。各实例先全部预检再归位；不存在、重名、代理变更、跨实例共享层级、外部父级、动画/约束/链接对象或误选相机/灯光会拒绝，需先在任务副本中明确处理。现有非任务对象不自动扫描改造。保存/运行异常时保留日志，不把半成品当成功回执；恢复前先检查输出是否已存在，不能盲重跑。

归位变换为`box_world × source_axis_correction × uniform_scale × translate(-source_anchor)`，作用于变换前源世界坐标；它不自动以边界盒强行塞满占位。回执记实际world_bounds和待视觉复核，不宣告几何/身份验收。工具支持未动画化的明确任务层级；复杂绑定/约束或已有场景原生直接细化走既有专业方法，不勉强经过此工具。

## 7. 记录与边界

项目目录/命名/版本遵循 `conventions/modules/20-production-projects.md`；不在套件根初始化生产骨架。工具的 `scene-assembly-plan-v1` 是实例布局/来源登记，不是新的项目状态；概念确认事实引用用户决定，不能由脚本自动批准。主 schema、owner ID、阶段顺序和旧项目原文不改写。

[待验证建议] 这是一条可执行开发流程，不宣称已完成真实概念图→生成资产→整景渲染的端到端验证。像素切图、CLI输入/计划检查与合成 Blender 归位检查各自只证明对应技术环节。
