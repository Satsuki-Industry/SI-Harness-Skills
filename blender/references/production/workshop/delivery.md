# 单网格交付证据检查

这是[几何验证](../../../modules/production/13-geometry-validation.md)后的用途复核，不替代结构、接触、视觉检查或交付授权。只查指定网格、指定版本和目标；多个部件分开记录，再按整机检查预算总量、相互穿插、装配间隙和依赖。不同目标分别判，不用打印标准拒绝布景卡片，也不因渲染可见就认定能打印。

## 输入与运行

从 Blender 技能根运行 `python -B scripts/production/workshop/delivery.py mesh.json`，或用 `-` 读 UTF-8 标准输入。示例为游戏角色披肩；预算是目标约定，不是默认上限：

```json
{
  "mesh": "Cape", "target": "game", "surface": "sheet", "evidence": "Cape-v03/reimport-A",
  "triangles": 2112, "tri_budget": 2500, "boundary": 96, "edge_faults": 0, "degenerate": 0,
  "bad_slots": 0, "unused_slots": 0, "textured": true, "active_uv": "UV0",
  "uv_bad_faces": 0, "texture_faults": 0, "skinned": true, "unweighted": 0,
  "max_influences": 3, "influence_limit": 4
}
```

`evidence` 指向可回查的测量记录，注明版本、求值状态、目标导入设置、检测方法和观察图。数字为实测值，未知不得填零；不明用途、缺必需字段或超限返回 1，读取失败返回 2。0 只表示声明未触发阻断，`warnings` 仍须复核并记录；脚本不打开证据路径，不验证引用的真伪或是否确实重开过工程。

## 可选的只读提取

已获准在指定 Blender 副本读取时，可导入[检查器](../../../scripts/production/workshop/delivery.py)，把调用方已核定的对象 `obj` 直接传入；不得为取数切模式、启动实例或改变选择。以下变量 `delivery` 为已导入模块，`armature` 为确认参与变形的骨架对象：

```python
names = [bone.name for bone in armature.data.bones if bone.use_deform]
partial = delivery.inspect_mesh(obj, deform_names=names)
```

静态网格省略 `deform_names`。接口只读传入的对象模式网格，未主动执行修改器，原网格证据不能冒充导出结果；若最终求值或导入改变拓扑，须在对应版本重新测量。提取项不含目标、证据索引、贴图可用性、UV 面质量、厚度与目标限额，须按下表补齐后调用 `delivery.review(record)` 或运行命令。

| 条件 | 判定与复查 |
|---|---|
| 共用 | `triangles` 是按面角数估算的三角数，须大于零；退化面 `degenerate`、游离边／多面共边／相邻同向边 `edge_faults` 均须为零。另查孤立顶点、截面、重复壳和整体朝向，不能由边统计推断体积合法。 |
| `surface=solid` 实体 | 边界边 `boundary` 须为零。`sheet` 允许设计内开放边并提示复核；对照预期轮廓、背面剔除和镜头运动，意外裂口返回建模。 |
| `render` 与 `game` | 面引用的空缺槽 `bad_slots` 阻断；`unused_slots` 只提示，不自动删槽。`textured` 表示依赖 UV 贴图，`skinned` 表示需要逐顶点蒙皮，两项须显式声明。纯程序映射可不查 UV，非 UV 影像依赖仍须在材质检查中核实。 |
| `textured=true` | 核对 `active_uv` 是实际目标层；缺失、塌缩及违反目标布局的面计入 `uv_bad_faces`，允许的复用不算错。按绑定逐一重开外链、内嵌、序列与 UDIM 瓦片，核对通道和[数据贴图解释](../../../scripts/production/material-surfacing/audit_materials.py)，将缺失、不可读及错绑计入 `texture_faults`。两项均须为零。 |
| `skinned=true` | 仅统计变形骨同名组的正权重，`unweighted` 须为零，记录实际峰值 `max_influences`。排除遮罩组，另查归一化、权重裁剪后极限姿势及关节塌陷。刚性挂件分开验。 |
| `game` | 另填分配给该件的 `tri_budget`，蒙皮另填 `influence_limit`；超限先定位成本来源，减面或重分权后重查轮廓、动作和[法线烘焙](bake.md)。 |
| `print`（无色实体） | 只取共用、实体及以下证据，不要求 UV、材质或权重。`intersections` 为意外自交数，须为零；按成品单位测最薄实体壁 `wall_mm`，不得低于工艺下限 `min_wall_mm`，另查切片、排液、装配公差。彩打另做色彩和贴图检查。 |
