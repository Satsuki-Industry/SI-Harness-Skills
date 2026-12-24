# 求值网格：多视角材质异常定位

适用于显式网格对象的修改器后材质覆盖复核。先按[局部任务](../router/existing-task-contract.md)核准输入、工作副本与检查权限，核实当前磁盘版本和内存改动。只读检查不启动新实例、不切模式、不改帧、不改可见性、不应用修改器。未获准求值的模拟、驱动、外部缓存等不借此触发。

## 采集与对照

1. 先用[基础网格分件](parts.md)和[材质清单](material-inventory.md)辨明对象、实际槽和部件。**不得直接沿用基础面号**。分别确认所需观察对象和遮挡物、求值模式、视图层及时间。只传在同一依赖图中可求值的原始对象模式网格。
2. 在已获准的 Blender 主线程中按下例取得快照。`to_mesh()` 临时网格在 `finally` 中释放；返回值不持有其 RNA 引用。快照沿用 `parts.py` 的数组结构。锁定 `snapshot.geometry_sha256`，它包括求值几何、面序、世界坐标、场景、视图层、模式、帧和子帧，**不是** `parts.candidates` 的基础摘要，也不是源文件摘要。文件身份另按[面集检查](surface.md)核对。

```python
import runpy
api = runpy.run_path(r"D:\approved\inspect_views.py")
capture, review = api['capture'], api['review']
snapshot = capture([panel], depsgraph)
print(snapshot.context, snapshot.geometry_sha256, len(snapshot[panel.name_full]['slots']))
```

3. 从设计、结构截面、工艺分区或预先核准的求值 ID 图**独立**确定期望材质，不能从待检槽表反推。输入为 `{对象 name_full: {材质 name_full: [求值多边形号]}}`，每个面最多一次，索引从 0 开始，覆盖范围包括所有传入对象。不要为印花层另立与塑料底色重叠的区域。材质标识必须唯一可辨；改名后重新核对对应关系。
4. 在相同上下文重新采集。下例只演示 4 个求值面，`approved_hash` 为上次独立审核时的摘要。几何、帧或求值模式不符即停止，不能用新摘要替旧值继续检查。仅材质分配变化不使几何摘要失效。

```python
approved = {panel.name_full: {'ABS': [0, 2, 3], 'Lens': [1]}}
observed = capture([panel], depsgraph)
report, boards = review(observed, approved, approved_hash, views=('+Z', '-Z', '+X'),
                        size=512, target='Lens')
```

[检查器](../../../scripts/production/workshop/inspect_views.py)返回可序列化的报告和 `{轴向: SVG 文本}`，不写盘。默认从世界坐标 ±X、±Y、±Z 朝向对象做六面正交首层采样，可选其非空无重复子集。分辨率为 32–1536；继承基础工具的几何与单视图投影预算。超限时减小尺寸或分区，分区仍须纳入实际遮挡物；不得将分区通过当整机通过。输出另需授权，按版本保存至未占用的证据路径。

## 图例与盲区

|颜色|含义与处置|
|---|---|
|红 MISSING / 橙 SPILL|指定材质在计划区域内缺失 / 出现在其他已规划区域。检查边唇、端盖和生成面偏移。|
|紫 WRONG|其他材质错配；省略 `target` 时已绑定的错配均以紫色显示。同一错配对期望材质是漏面，对实际材质是串面，计数不可相加。|
|黄 UNBOUND / 蓝 UNPLANNED|没有有效材质槽 / 缺独立计划。优先显示空槽，未规划次之；报告保留同时成立的错误。|
|绿 MATCH / 灰 CONTEXT|匹配目标 / 其他匹配的上下文。只聚焦一种材质也不会忽略其他错误。|

`objects` 按对象统计全部面和前 32 个异常面号样本，`views` 记录单视图像素数。`blind` 为所有所选视图均未命中首层的面，`blind_errors` 为其中已有分配异常的面。内部、背向重合、过小或侧立面可能完全看不见。`ok` 仅表示显式面分配一致；`coverage_complete=false` 必须列盲区，不得以没有色块作通过证据。按需在获准副本追加局部、斜视、剖切或单件复核，换视图不能抹去隐藏错误。

结果仅适用传入图中网格的本次求值。视口不等于最终渲染；不展开未实体化实例，不模拟材质透明、遮罩、着色器、镜头透视、运动模糊或真实遮挡传播。印花与发光仍须核对[实际表面对位](surface.md)与成片机位，回到[工程交接](handoff.md)记录适用范围。
