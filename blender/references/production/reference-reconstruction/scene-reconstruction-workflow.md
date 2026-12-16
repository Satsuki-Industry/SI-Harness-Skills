# 概念图到 Blender 混合场景还原

仅用于整景还原。单项出图、视图准备、模型生成或加工不要求整景白模。独立 3D 项目按 `pipelines/modules/30-3d-assets.md` 编排，视频内任务返回原管线。制作支线只表示依赖关系，不启动多 Agent，不授权并发提交。

## 1. 确认唯一目标

- 用户明确指定概念图时，直接登记原件、SHA-256、选择依据和禁止漂移项，不另出方案。
- 仅有文字或风格参考时，先确认内容、用途和参考职责。需要影视设计时调用 `film-design/modules/20-art-direction.md` 和 `30-spatial-layout.md`。按 `media-generation/modules/images/10-image-production.md` 在允许变化的范围内制作多个独立方案。数量、费用和授权未明时先确认。保留未选方案，待用户选定唯一目标，不按顺序、评分或示例代选，不混用未批准方案。
- 记录固定镜头、可复用资产或可漫游环境的交付范围、画幅与尺度来源。单图不能唯一确定深度、焦距或隐藏结构，推断须注明。目标未定时仅可执行明确获准的可弃技术探针，不作正式验收。

## 2. 空间分析与资产分流

先按[空间还原](spatial-reconstruction.md)建立机位、投影、深度、遮挡、支撑、高程、连接、比例和尺度假设，再登记原型。光、雾、天空和负空间不强制建为网格。

每个 `object_id` 对应一个原型，记录参考区域、可见事实、P0/P1/P2、结构、材质、身份、完整性、补全依据、尺寸、朝向、接触锚点与证据强度。每个摆放位置用不同 `instance_id` 引用原型，不重复生成。按用途、可编辑性、保真、工期和预算说明路线：

| 条件 | 路线 |
|---|---|
| 空间骨架或精确尺寸、装配、重复关系 | Blender 原生：直接建模、Boolean、曲线、Array 或几何节点 |
| 独特装饰或道具，生成收益明确且误差可控 | Tripo；保留整景约束与后处理预算 |
| 规则骨架与独特外壳组合 | 按真实装配界面分流，以 Part Graph 关联，共用尺度和接口，不新增枚举或重复摆放 |
| 已有合格模型、元素图或双视图 | 核对后复用，不按复杂度或题材强制生成 |

## 3. 可逆白模与制作

目标已锁定且最小分析通过 `blockout_entry` 后，用任务集合和 box 验证机位、空间骨架、道具与接触。不等待全部生成结果。登记原型、实例、尺寸、变换、朝向、来源及假设；发现矛盾时局部修正。机位暂定，按[参考重建](../../../modules/production/02-reference-reconstruction.md)核对叠图、负空间、遮挡、P0 剪影、连接及顶、正、侧视图后锁定。白模不代表成品，R1 通过前不得进入正式细节制作。

R1 通过后各支线按依赖交错进行。**原生路线**以确认的空间和 Part Graph 为准，可从代理细化，保留原型与实例。拓扑、结构、程序化和材质分别交由相应专业模块。

**生成路线**仅处理 `tripo` 子集所需图像：

1. 按 `media-generation/modules/images/11-element-extraction.md` 用实际图像条件编辑提取。Nano Banana Pro 是用户试用偏好，不是性能结论；先核具体模型、参考输入能力及授权，不静默换服务。SAM3 不是默认依赖。
2. 可用白底四宫格和 `media-generation/scripts/split_asset_sheet.py` 按对象裁图。尾页留空，不复制填格；附着件按装配单元决定是否拆分。重要隐藏结构未知时报告缺口，合理补全记录授权和依据，不作为观察事实。
3. 按 `media-generation/modules/images/12-dual-view.md` 制作同图双视图：左格 front，右格为物体真实 left 或 right。身份一致、正交、同尺度、完整边界和干净背景。先审图再按固定格裁切，裁后复核边界，禁止分别拉伸或居中缩放。
4. 仅向[模型入口](../../../../model-generation/SKILL.md)传递已通过检查的独立视图与真实侧别回执。用 `model.views` 准备 front/left/right 文件，不提交 `side.png` 或整板。新建、上传和费用均获授权后才用 `model.generate:input=multiview`。保留 object_id、task_id、输入哈希、侧别、参数、实际成本与模型、材质来源。等待中断用 `model.recover` 核对原任务，不重提。
5. API 成功不等于通过。核实文件、身份、轮廓、缺件、几何及贴图；保留原件，用副本加工。不合格仅返修受影响对象。

## 4. 归位与整景复验

单件合格即可按稳定 ID 归位。先核导入内容、源单位、层级与依赖。每个实例须有独立根层级，可共享网格。按源轴、正面、接触点、等比尺度及实例旋转校准，禁止全选、模糊匹配或非等比拉伸。尺寸或剪影异常时复核源资产、尺度与局部占位，不移动已接受相机。

确认回填后隐藏而不删除代理，保留来源、变换和恢复证据。原生细化应记录代理或 Part ID，不保留重复可见替身。复查参考机位叠图、交叉视图、支撑、穿插、实例数、比例、朝向、材质风格与光照。仍须通过 R2/R3/R4 及所属业务门；Router 独占阶段许可、评分响应及用户暂停点。

## 5. 占位与归位工具

复制[未确认模板](../../../assets/production/reference-reconstruction/scene_assembly.plan.template.json)至任务分析目录，不得直接执行占位值。相对输入路径按计划所在目录解析，也可用绝对路径。`scene-assembly-plan-v1` 仅登记布局和来源，不另建状态、不改变主 schema、owner、阶段或旧项目记录。路径、命名与版本按 `conventions/modules/20-production-projects.md`，不在套件根建项目。

| 字段 | 要求 |
|---|---|
| `concept` | 原图与 SHA-256 须匹配既有分析的 primary 图。`specified` 或 `chosen` 均须引用真实用户决定 `confirmation_evidence`；工具不能代签。 |
| `coordinate_frame` | Z 向上、米；`scale_basis` 明确依据或假设。按 `scene.unit_settings.scale_length` 换算，保留原单位设置，不从像素推算实际米数。 |
| `assets` | 唯一 `object_id`、分类 `blender`、`tripo` 或 `skip` 及理由。`truncated_unknown` 不归位，`truncated_inferrable` 须有 `inference_basis`。 |
| `instances` | `instance_id`、`proxy_name` 唯一。`position` 是局部底部中心的世界位置，`dimensions` 为正的局部 XYZ 尺寸，`rotation_degrees` 是 XYZ 欧拉角（度）。 |
| `placement` | 已导入的独立 `roots`。`source_anchor` 为变换前世界接触点（Blender Unit），`source_rotation_degrees` 校正至 box 局部朝向；`uniform_scale` 仅一个正数。注明轴和尺度，`provenance` 记录源文件、SHA 与可用 task_id。 |

变换为 `box_world × source_axis_correction × uniform_scale × translate(-source_anchor)`，作用于变换前的源世界坐标。不自动填满 box，不下载、导入、推断上方向或求解相机。复杂绑定、约束及直接原生细化转专业方法。

[归位工具](../../../scripts/production/reference-reconstruction/scene_assembly.py) 的 `--check-only` 核对计划、参考门和新输出路径，仍须提供 `--output`，不查工程对象或写工程。`blockout` 要求 `blockout_entry`；`place` 要求累计 `blockout` 检查。仅操作登记对象；所有选中实例须先通过预检。缺失、重名、代理已变、共享层级、外部父级、动画、修改器、约束、链接或误选相机和灯光均应停止，先在任务副本处理。

核实 `$blender`、授权和实际路径。下例相对 Blender Skill 根；不用 `--factory-startup`。目标 `.blend` 与同名 `.assembly.json` 回执均须不存在，不覆盖输入、不清空工程、不改相机或 World。

```powershell
& $blender --background 'working.blend' --disable-autoexec --threads 2 --python-exit-code 1 --python 'scripts/production/reference-reconstruction/scene_assembly.py' -- blockout --plan 'scene_plan.json' --reference-dir 'reference_artifacts' --output 'blockout_V1.blend'
# R1 已通过、资产已导入并核实，独立副本含已登记的任务根对象：
& $blender --background 'staged_assets.blend' --disable-autoexec --threads 2 --python-exit-code 1 --python 'scripts/production/reference-reconstruction/scene_assembly.py' -- place --plan 'scene_plan.json' --reference-dir 'reference_artifacts' --instance 'prop_01_a' --output 'placed_V1.blend'
```

异常时保留日志，恢复前核实已存在的输出，禁止盲重跑。回执的 `world_bounds` 是技术证据，仍待视觉和身份复核。切图、CLI 预检及归位检查仅证明各自环节，整景端到端效果尚未实测。
