# 已有工程局部修改与只读诊断

## 1. 适用边界

先区分新建／重建、已有工程局部修改、只读诊断。公共基线、授权和证据语义按 `conventions/modules/00-common.md`；本页只定义Blender领域的裁剪方法。

- 新建／重建仍走完整制作关卡，不能用“局部”绕过实际新增几何或已失败的相关门。
- 局部修改走：检视并绑定本轮基线→明确范围和保留项→最小预览→受影响检查及重开→交付登记。不机械重做Blockout、结构形和四轮视觉审批。
- 只读诊断只检查并报告；不保存工程、不改节点、不创建任务状态或推进所属管线。已结束项目的旧待办不能因复盘而恢复成生产命令。

只改辉光、X光表现、Alpha、标注、字号、曝光或显示变换，不等于启动相机跟踪或重建模型。专业模块仍保留其领域方法；曝光与视图变换不是同一种授权。

## 2. 最小契约

每轮先复核指定源的绝对路径、内容摘要和未保存改动；文件名不变不代表内容不变。用户另存、面序变化或工作空间改变时，旧选区、面号及对照图不能直接复用。编辑前和交付前分别复核原输入；期间变化则保留候选，暂停合入并对账。磁盘摘要不代表内存状态。不因出现自动备份就自动更换基线。涉及产品印刷、发光与分材质时见[专项](../workshop/surface.md)。

沿用现有任务记录，简单任务可几行说明。机器检查时用入口提供的未确认模板；它是本轮输入／范围记录，**不是新的项目状态机**。

| 字段 | 要求 |
|---|---|
| `schema_version` / `edit_kind` | 版本1.0，操作类型与显式选择一致 |
| `baseline` | 本轮磁盘输入的字面 `path` 与 `sha256`；`authority: disk`；`gui_state: saved/unsaved/unknown` |
| `requires_rebuild` | 明确false才符合本局部检查；为true或未知时先重新界定范围，不自动转完整制作 |
| `geometry_impact` | 明确布尔；非几何分支发现几何影响时先扩权，不静默修改 |
| `targets` | 允许修改的对象、场景、节点路径等，不能只写“整个工程”来掩盖共享组影响 |
| `allowed_changes` | 精确类别白名单；未声明类别默认保持 |
| `protected` / `forbidden_strategies` | 用户锁定项与禁止捷径；共享数据块的影响范围须先核对 |
| `preview` | 可见最小样例的 `method`、`same_conditions`；动画须为single-event-clip |
| `acceptance` | 分别列technical、visual；显式user_confirmation_required，不用技术PASS代签效果 |

相对路径按契约文件所在目录解析，JSON无BOM、无重复键。GUI未保存时先解决源不一致；未知时只能证明明确选择的磁盘文件，不能宣称与当前窗口一致。用户同名手工保存后哈希变化，旧契约失效，不回滚用户新文件。

### 类别与路由

| `edit_kind` | 可声明的改动类别 | 方法 |
|---|---|---|
| view-transform | view_transform | 基础色彩参考；不顺带改输入空间／曝光／World／Film |
| compositing | compositor | 基础Alpha参考；先分透明、叠底、不透明目标 |
| material | materials | 材质模块；先查有效嵌套路径和共享组影响 |
| texture-transfer | materials、uv、images | 材质模块；先识别信号及迁移方法，本入口不自动执行迁移 |
| animation | animation | 绑定／动画方法；按实际系统再读GN／模拟相关模块 |
| text | text | 基础操作；按最终分辨率检查可读性 |
| geometry | geometry | 对受影响几何检查，不因局部路线免除拓扑／碰撞要求 |

本批没有曝光专用机器分支；此类任务可按简短契约执行，或后续显式扩展类别，不能冒用view-transform白名单。

## 3. 动画的额外保留项

明确motion中的moving、fixed、exceptions、preserve，以及preservation：exact（逐帧一致）／statistical（统计与趋势）／redesign（重新设计）。谁动谁不动和禁止清走廊等策略在完整构建前确认；已有明确要求不重复询问。

先看同初始点位、随机种子、基础运动、机位与时间的单事件短片；正式相机判断观感，诊断机位解释机制，正常速度和慢放用途分开。没有实例可靠匹配或原缓存，不能宣称逐帧恢复。碰撞代理和采样通过不等于自然运动或连续全时域安全。

## 4. 只读计划工具

入口的route_blender_task.py保留原完整制作行为；显式选择 `--task-mode local-edit` 或 `diagnose`，并指定 `--edit-kind`，只向标准输出计划：

```text
python <router-script> --request "只切视图变换" --task-mode local-edit --edit-kind view-transform
python <router-script> --request "检查旧动画，不修改" --task-mode diagnose --edit-kind animation
python <router-script> --request "仅改辉光" --task-mode local-edit --edit-kind compositing --edit-contract <contract-path>
```

非生产计划拒绝output-dir、生产能力／参考初始化等参数，不生成production_analysis、stage_state或Blockout。无契约返回NEEDS_INPUT；契约通过仅标CHECKED，execution_allowed始终false。它不读取场景内部、不执行修改、不授予权限、不表示技术或视觉已通过。执行者再按已确认契约进行专业操作，并沿原任务记录登记。

生产写入入口发现明确的“只改／只读”等受限措辞时，会在创建目录前拒绝并要求选择模式；这只是保守护栏，不是完整自然语言分类器。原方法回归继续验证新建任务，不把显式模式测试当自然语言准确率。

## 5. 保护与分离验收

本轮源快照及允许类别是比较基准；必要输入哈希与字段必须从最终文件重开后复核，不继承旧报告的PASS。

工具的compare_snapshots比较调用方实际采集的类别：缺必要类别或出现白名单外变化即FAIL；输出覆盖列表。它不能发现未采集的场景数据，也不能仅凭类别一致证明完整保真。需要节点、UV或运动保留时采集相应语义数据；不得用对象数或部分几何哈希代替。

技术、视觉和用户确认状态分别记录；像素统计只查异常，明显缺失目标时先自查，不先冠以“正式方案”。用户否决视觉不抹去成立的源保护事实；交付了本轮文件也不自动等于用户审美认可。
