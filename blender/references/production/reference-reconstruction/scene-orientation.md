# R1 独立方向复核

用于[参考重建](../../../modules/production/02-reference-reconstruction.md)的可见直线，不代替[空间假设](spatial-reconstruction.md)、[有向结构检查](directional-structure-recovery.md)和多视图审查。先在原图标记稳定端点，把用于求解的 `fit` 和未参与拟合的 `holdout` 分开。不得从模型反填参考坐标。修改相机或几何后重新采集；留验点一旦用于调参，应另选留验依据。沿用任务的原图、相机修订、候选工程和证据身份，不凭对象名称判断版本。

## 采集与复算

下面是可直接交给 `capture` 的合成示例：活动相机在 (0,0,10)，无旋转、无偏移，正交宽 8；两个对象的求值边端点世界坐标分别为 (−2,0.2,0) 到 (2,−0.2,0)、(1,−1,0) 到 (1,1,0)。实际使用应替换为本次的独立标注、对象和依据充分的误差限。

```json
{
  "reference_id":"ref-A", "size":[800,600],
  "angle_tolerance_deg":2, "position_tolerance_px":5,
  "anchors":[
    {"id":"a", "object":"Step", "vertices":[0,1], "family":"front", "role":"holdout",
     "confidence":0.85, "directed":false, "reference_px":[[200,280],[600,320]]},
    {"id":"b", "object":"Door", "vertices":[1,2], "family":"up", "role":"holdout",
     "confidence":0.9, "directed":true, "reference_px":[[500,400],[500,200]]}
  ]
}
```

1. 参考和渲染须同画幅、同像素尺寸，`size` 为应用渲染比例后的宽高。`reference_px` 用左上角原点、右正下正的连续像素边界坐标。须明确端点对应，不能拿截短的可见局部与整条边比较。投影不支持全景、非方形像素、边界渲染、多视图、镜头畸变或后期裁切；后两项须人工先核实。无法可靠对应时不声明方向通过。
2. 获准在 Blender 中核查时，把[脚本](../../../scripts/production/reference-reconstruction/scene_orientation.py)所在目录加入该次 Python 导入路径，`import scene_orientation as so`。以解析后的示例字典为 `spec`，调用 `data = so.capture(spec)`。按当前场景、帧及视图层读取活动相机和可见 Mesh；`vertices` 是**求值后**同一条边上的两个顶点编号，而非原始网格编号。相机等全局前提失败须停查；单条坏绑定仅返回 `id/capture_error`，继续采集其他线，不回退到声明角度。核实视口与渲染修改器、实例、遮挡和相机设置一致。采集只读取视图层求值结果，不证明渲染可见性。
3. `data` 是原输入加 `capture`，含 `camera`、`frame`、`size`、四行四列的 `world_to_clip` 及 `segments`（逐条 `id/object/vertices/world`，`world` 为两个世界坐标）。调用方按既有证据规则保留该 JSON；可离线 `so.review(data)`。复算执行齐次除法、Y 翻转和裁切检查，不采用输入分数。脚本不保存文件、不启动 Blender、不核实外部文件身份，也不调整任何对象。

## 区分完整边和局部可见范围

默认每个锚点 `mode: full`，保留原有角差与端点门限。测量前独立标注可见范围，只有明确部分端点因遮挡、裁切或几何分段不能一一对应时，才可在**该锚点**增加如下字段。不得看到失配后改模式让同一证据过关。

```json
{"mode":"visible","visibility":{"ends":["end"],"evidence":"Crop-A / 右端被门框遮挡，左端可核对","min_coverage":0.8}}
```

- `ends` 列不能比较的**参考**端点（第一点 `start`、第二点 `end`，可为两端）；保留的端点仍按原位置容差检查。`evidence` 须引用已核实的范围标注并解释原因，`min_coverage` 在 0.7–1 内预定。缺项、未知依据、重复端点及非法范围拒绝。字段验证不能鉴证标注；无可靠范围依据时须人工复核，不得宣称遮挡已验证。
- 两种模式都将投影端点沿参考切向投影，取与参考段的交集 `overlap_px`，除以参考长得 `coverage`；在交集两端取最大绝对法向偏差 `normal_error_px`。兼容竖直线；无公共区间时覆盖为零、法向值为 `null`，不延长直线补证。该区间是几何重叠，不是可见性掩膜。两种模式均要求端点在裁切深度内。只有 `visible` 明确排除的端点越出画幅时，才可将该端裁到画幅边界来计算支撑区间，保留 `clipped_ends`、`support_segment_px` 及未裁切的原投影与端点偏差。整条出框、触边成点或未声明端出框仍不可用。
- `visible` 仍验角差，另验覆盖下限、法向偏差（沿用 `position_tolerance_px`）与保留端点；不足 2 px 的非零公共区间只提示复核。`endpoint_status` 为 `PARTIAL` 或 `NOT_EVALUATED` 不证明完整端点满足容差。`position_error_px` 仍报完整配对偏差，`endpoint_errors_px` 按有向顺序或无向切线同向列两端距离。`full` 不以法向偏差替代端点检查。

## 判读

- `directed=false` 的可见边按 180° 周期比较，允许交换端点；有向边按 360° 周期、固定起终点比较。完整位置取对应端点的最大欧氏误差，另报投影长度差。`angle_status` 与 `endpoint_status` 分列，适用项任一超限即失败，不用平均分抵消。无向边不能证明上下行、开门方向或背面关系。
- `measurements` 只含成功取得量测的线（其中仍可有失配）；`unmeasured` 列出框、缺测、坏绑定、退化等及原因，不能以零误差代替。此类错误阻断通过，但不覆盖其他线的独立结果。重复 ID、同一参考端点对或同一对象边重复声明时不择一计入留验。
- 置信度低于 0.7 的线只提示复核，不凭其判错。至少两个可信独立留验线族，拟合线不计入；乏证或低可信为 `REVIEW_REQUIRED`，确定失配或输入错误为 `FAIL`。同一参考端点对、同一对象边重复计数会被拒绝。线族是否真实独立、短边能否稳定辨识、标注是否来自声明原图仍须人工核实。`PASS` 仅说明这些投影量测满足本次容差。
- `inspect_object`：固定机位，优先检查局部旋转、轴与端点对应。`inspect_camera_or_layout`：多个对象和线族同时失配，先核实画幅、相机与共同父级，不能直接判定相机错误。其余先核对证据与输入。结合俯、正、侧、轴测视图验证厚度与朝向，不把单图拟合当成唯一三维解。
