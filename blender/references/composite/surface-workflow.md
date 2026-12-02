# Agent视觉定面、跨帧复核与工程输出

本方法位于Blender跟踪合成模块内；Agent负责认出承载面和给粗带/面内区域，程序负责测量。用户手动点选为备选，不是默认输入要求。
主要入口：[surface_workflow.py](../../scripts/composite/surface_workflow.py)；数学方法：[surface_geometry.py](../../scripts/composite/surface_geometry.py)；Blender只读导出与工程复验：[surface_blender_bridge.py](../../scripts/composite/surface_blender_bridge.py)。仅需Python、NumPy、OpenCV；不安装SciPy。

## 1. 准备代表帧

```powershell
python -B scripts/composite/surface_workflow.py prepare `
  --search-report <已完成的autopilot.json> --outdir <当前工作区空目录> `
  --blender <exe> --frames 1,13,25,37,49,73,97
```

- 接受本轮身份匹配、完整请求PASS/REVIEW候选；复制输入工程和原片后只读导出相机、畸变、主点、实际相机帧与跟踪观测。原工程不写入。
- 默认取时间最优完整候选；追加`--candidate-run-id <运行ID>`可导出另一有效完整候选以作空间比较。导出前从原回执重算时间门、退出码、身份与请求区间，不信缓存等级；pack保留候选和搜索运行ID。失败或局部候选不接受。
- 从Blender camera→recon矩阵转换到CV相机：左乘diag(1,-1,-1)。主点由Blender左下像素转为左上像素，不强制画面中心。
- 当前支持方形跟踪像素、POLYNOMIAL畸变模型；其他模型明确拒绝。用重建点回投实测marker复核坐标约定，默认中位≤3px、p95≤10px才继续。这是同源拟合复核，不是外部相机真值。
- 代表帧统一为去畸变后的像素空间`undistorted_pixel_top_left`。`pack.json`记录pack_id、输入和图像SHA256、原片偏移及每张代表帧的原片帧号。给粗带前必须读这些图；不在原始畸变图上报坐标。
- `--frames`是跟踪clip的帧号。pack中同时记录`source_frame`原片帧号，截短素材不可混用两套编号。

## 2. Agent读图给带与区域

写一个JSON，保留明确模型与观测角色。下面是字段结构示意，坐标须根据本轮图像填写：

```json
{
  "schema": "surface-bands-v1",
  "pack_id": "与本轮pack一致",
  "space": "undistorted_pixel_top_left",
  "surface_model": "planar_patch",
  "semantic_target": "箱盖中间承载面，排除凸起边条、锁扣和背景",
  "frames": [
    {"frame": 1, "role": "fit", "patch_roi": [500,420,1400,800],
     "bands": [
       {"name":"far","x0":400,"y0":250,"x1":1500,"y1":350,"direction_deg":0},
       {"name":"left","x0":20,"y0":300,"x1":400,"y1":800,"direction_deg":120},
       {"name":"right","x0":1500,"y0":300,"x1":1920,"y1":800,"direction_deg":60}
     ]},
    {"frame":73,"role":"patch","reference_frame":49,"patch_roi":[250,360,1670,1020]}
  ]
}
```

完整输入需≥3个fit帧和≥2个holdout边线帧，帧号不得重复。`planar_patch`还需要≥2个拟合帧对与≥2个保留纹理帧；同一帧不兼任拟合和验证。默认取较长的拟合基线，如1/25/49，不能只因相邻帧图像相似就采用极短基线。

- 每个边线帧都给far/left/right三条粗带；方向是模180度的图像角度。`segment_hint:[[x,y],[x,y]]`与`half_width`可把轴对齐框进一步限制成斜条，粗线只是搜索范围，不直接当作测量结果。
- 弱对比画面可在帧行给`edge_thresholds:[15,45]`作为Canny候选检出参数。它不修改几何验收门。
- `patch_roi`是面内区域，排除边框、厚度、锁扣、阴影遮挡和背景。纹理太少/重复、跨帧匹配不足时标待修订，不编造平面。
- `reference_frame`必须指向不同的fit帧；长镜头可以用后面的fit帧验证末段，所有参考关系写入结果，不把自匹配当验证。

## 3. 按表面结构选模型并验证

```powershell
python -B scripts/composite/surface_workflow.py fit --pack <pack.json> --bands <bands.json>
```

检线复用[agent_guided_edges.py](../../scripts/composite/agent_guided_edges.py)：Canny/Hough候选、方向与粗带约束、梯度峰插值和稳健直线拟合。单图CLI的`--frame`必须对应图像；旧默认1仅供历史兼容。

| 模型 | 适用情况 | 求解与验证 |
|---|---|---|
| rectangular_plane | 三条边确实属于同一矩形平面，边界有可靠支撑 | 多帧角点三角化+矩形平面优化；fit与holdout边线残差均需中位≤3px/p95≤8px |
| planar_patch | 凸起边框、倒角、圆角不能代表承载面，但面内有稳定纹理 | 边线仅给初值与声明宽度参照；用fit帧的面内SIFT对应拟合n·X=d，随后用未进入平面目标函数的帧验证。边线矩形误差仍报告，但不作为此分支的共面假设 |

纹理对应先由SIFT比率和独立RANSAC筛选，不按候选平面的残差挑内点。默认至少12个对应、参考ROI凸包覆盖≥10%、中位≤3px/p95≤8px。平面拟合还检查条件数<1e4、正深度；静止/纯旋转或不足0.1度角点视差拒绝通过本方法推断尺度。
这些是本方法开发起点，不是所有项目通用验收线。若需调整，作为独立配置实验记录，不能在看过失败结果后临时放宽并声称同一测试通过。

报告包含fit/holdout帧、匹配坐标、残差、图像叠加、边线诊断与validated_frames。此处“holdout”只指**平面拟合未使用的表面观测**；相机轨迹来自上游全片求解，因此不是相机外部真值验证，也不是新素材盲测。列出的采样帧通过不等于每一帧均验证，更不证明有高度产品的顶部视差、阴影或遮挡正确。

## 4. Agent看复核图，再输出工程

只有平面观测通过时才执行：

```powershell
python -B scripts/composite/surface_workflow.py apply `
  --pack <pack.json> --fit <本次fit.json> --blender <exe> `
  --reference-length <米> --scale-source <实测/用户指定/场景设计假设及来源>
```

输出到独立deliveries目录；重链素材、补随动相机、使用显式法向和面上过点定向、按声明宽度标定，再重开复验相机矩阵、+Z、z=0、相机高度、标定宽度与渲染相机投影。不用点云全局拟合覆盖已确定的承载面。
`patch_####.png`中绿圈为实测对应点、红十字为拟合平面投影、青色为参考ROI的平面网格。Agent需查看保留帧图像，确认区域语义与偏差；程序不把网格看起来规整当作验收。`apply`会重算记录中的数值条件，并核对拟合所用实现的SHA256；实现变化须重新拟合。输入包拒绝越出自身目录的文件路径。
不传长度时输出无量纲工程并记录未标定，不伪造米制尺寸。提供场景设计尺寸时，结果只服从该声明，不把它标为实测物理真值。

当前非零畸变可准备视觉包并做几何拟合；工程输出会明确拒绝，等待后续去畸变渲染/最终重畸变合成契约接通。不能让只支持针孔的渲染输出默默叠回原始畸变视频。
工程打包通过只表示几何与工程结构符合本步骤要求；整片放行仍由production-pipelines按项目契约决定。失败的新尝试会将latest结果置为未通过，旧成功结果保留在独立历史目录，不冒充本轮成功。

定面后需要检查立体产品时，进入[有高度代理物复核](proxy-review.md)。该步骤增加尺寸/落地/投影、底部观测支持范围与诊断阴影证据；没有真实顶部参考时不把内部渲染一致性当成高度验收。
