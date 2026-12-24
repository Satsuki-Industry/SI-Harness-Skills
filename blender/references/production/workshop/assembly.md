# 从部件假设到材质计划

这是[装配与结构](../../../modules/production/04-assembly-structure.md)的辅助方法，不替代 Part Graph。先核对基线、明确输入对象与单位。只读诊断不启动软件、不改工程。下例仅在已获准的独立副本中使用，`scene` 是[基础网格快照](parts.md)，`cad` 是同快照的[邻接报告](cad.md)。

## 候选不能直接用作批准记录

```python
import runpy
api = runpy.run_path(r"D:\approved\assembly.py")
infer, bind = api['infer'], api['bind']
hints = [dict(target=['Rim', 0], motion='rotate', evidence='Motion study 3'),
         dict(target=['Rim', 0], function='dial rim', part_id='Dial', evidence='Drawing 9')]
result = infer(scene, cad, hints, tolerance=0.00005, limit=128)
```

[分析器](../../../scripts/production/workshop/assembly.py)的目标为 `[对象全名, 岛最小基础面号]`。仅示例使用上述世界单位公差，实际按导入精度选。每条观察给出处，分别记录同动/独立运动（`fixed/rotate/press/slide/flex`）、功能和实际零件 ID。照片只证明可见事实，运动须有独立姿态、装配图或确认依据。不能从同色推断同件。

- `low` 只有几何线索；`provisional` 有局部功能或运动线索；`supported` 同时有功能和运动且至少两个不同来源标识；`conflict` 同一目标有矛盾，保留未决。不是概率，来源独立性需人工确认。不同部件 ID、功能或运动会否决跨岛合并建议，不能仅因两件都固定就当成同件。
- 按三角数量排序，最多 256 个岛。`truncated`、`cad_issues`、`issues` 分开看。被截断须分范围重采并单独核对跨范围接口。`groups` 是剩余几何建议，接缝、紧固、响应与独立替换仍须依据实物复核。无需把多岛改为一个对象。
- 圆柱仅检查近似均匀且周向充分的整圈点集。径向绕序朝内提示可能为孔壁，负缩放、翻面或封口会误导；同轴不代表配合，须另核端面、直径、公差和轴向行程。`repeat` 是尺寸与顶点数相近的一对多候选，不证明镜像、拓扑一致或实例关系。`boundary` 的距离是候选边端点偏差，不是全件净空。

## 绑定已核准区域

从既有部件记录独立整理输入；不能把当前材质槽或 `infer` 的结果当作目标。下例仅有一件、一个区域，`frozen_digest` 来自当时已核准的几何记录。

```python
approved = dict(geometry_sha256=frozen_digest,
    parts={'Dial': dict(function='tuning', evidence='Drawing 9 / approved', regions={
        'rim': dict(mesh='Rim', islands=[0], material='Brass')})},
    materials={'Brass': dict(family='Metal', base='Brass/Tint', print=None)})
proposed = bind(scene, approved, verify=False)
checked = bind(observed, approved)
```

`regions` 每行选 `islands` 或 `faces` 之一；同一件跨多个网格时分行，共用材料引用同一键。材料行与[交接计划](handoff.md)一致，`regions` 列表自动生成。`verify=False` 仅查计划；正式复核用同姿态重新采集的 `observed`，按实际基础面槽位和材质全名比对。几何变更须重新核准；缺面、重叠、控制冲突、未决或分配错误不输出可用计划。`differences` 按对象给出错面数与最多 32 个样本。通过不说明材质内部、驱动、视觉或修改器求值结果已验；按需另查[图依赖](graph.md)和[求值多视图](inspect_views.md)。整个接口不写工程、不自动批准。
