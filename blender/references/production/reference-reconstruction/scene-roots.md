# 变换归组：区分整体移动与独立编辑

[只读检查](../../../scripts/production/reference-reconstruction/scene_motion_roots.py)适用于已确认两次采集采用同一世界坐标、单位、帧、视图层和对象标识的情况。不启动 Blender，不写状态，不移动对象。归组仅是诊断摘要；不证明操作者、编辑次数或真实的因果关系。两版输入身份、未保存改动及采集覆盖先按[整景检查](scene-review.md)核实。

## 输入

向 `scene_motion_roots.review(data)` 传入两版非空清单。每行的 `id` 为唯一稳定标识，`parent` 为同版直接父级 ID（根对象明确写 `null`）；`transform` 为求值后的世界矩阵，行优先平铺 16 个有限数字，平移位于索引 3、7、11。可从两份含父级的场景清单直接读取。若标识来自 `name_full`，须先核对改名、同名替换及跨库重名；工具不猜测前后身份。

```json
{
  "before":[
    {"id":"fruit","parent":null,"transform":[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]},
    {"id":"stem","parent":"fruit","transform":[1,0,0,0,0,1,0,0,0,0,1,2,0,0,0,1],"geometry":"mesh-A"}
  ],
  "after":[
    {"id":"fruit","parent":null,"transform":[1,0,0,0,0,1,0,1,0,0,1,0,0,0,0,1]},
    {"id":"stem","parent":"fruit","transform":[1,0,0,0,0,1,0,1,0,0,1,2,0,0,0,1],"geometry":"mesh-B"}
  ]
}
```

此例为 `REVIEW_REQUIRED`：`changed_count=2`、`group_count=1`，根为 `fruit`，且 `details.stem.other_fields` 仍有 `geometry`，须单独复核。不要仅向[依赖传播](scene-impact.md)传入根；应按全部变动对象和其他字段逐项判断实际影响。

## 判断和边界

- 同 ID 的世界矩阵有任一数值差异即保留该对象。计算 `D = 新世界矩阵 × 旧世界矩阵的逆`，不能只比较位置差。父子链接未变、父级也有世界变化，且子件与直接父级和同组根的 `D` 分量差及旧姿态经两者预测后的分量误差均不超过 `1e-6` 时才归组。容差仅用于归组（平移以场景单位计），不是工程验收阈值；很小的独立改动也可能归在同组。无关对象即使同向同量移动也不合并。
- `groups` 保留根、成员、数量、世界增量及起因候选 `motion_start`（上方无连续移动父链）、`distinct_delta`（不同增量）、`reparented`（重挂后移动）。`details` 按 ID 保留实际增量、根增量差 `root_error`、根预测误差 `pose_error`、父级前后值及其他字段差异。`changed_objects` 仅指共同 ID 的世界变换变化；`added/removed/reparented` 分列增删及重挂。`compensated` 表示父级移动而子件世界姿态未变，需复核约束或局部调整；`other_changes` 只比较输入中实际提供的其他字段，材料名相同不等于节点内容不变。
- 存在事件即待复核。缺父、父链循环、重复 ID、未决行、非仿射、奇异或数值不稳定的矩阵等使本次归组 `FAIL`，不得以空组宣称无改动。`PASS` 只表示可比清单所列字段无差异。骨骼、驱动、约束、嵌套实例内部、帧间运动与几何外形须按实际需求另验；不据此删除单体检查或恢复旧结论。
