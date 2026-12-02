# 平面诊断与固定地图重定位

适用于常规SfM有可用局部相机，但承载面近远漂移或跨长区间纹理失配。先区分观测出画、匹配问题、固定平面不相容和相机姿态问题。只在有可识别跨帧观测的平面区域尝试固定地图；周期纹理、模糊与遮挡不因换模型自动消失。

## 固定相机与平面诊断

先按[历史工程对照](tracking-reference.md)生成公共训练平面比较，再准备计划：

```json
{
  "comparison_sha256":"比较文件的SHA256",
  "video_sha256":"视频SHA256",
  "pairs":[
    {"id":"near_17","scope":"near","reference_frame":1,"frame":17,"reference_roi":[400,620,1500,850],"target_roi":[0,0,1920,1080]},
    {"id":"near_41","scope":"near","reference_frame":1,"frame":41,"reference_roi":[400,620,1500,850],"target_roi":[0,0,1920,1080]},
    {"id":"near_65","scope":"near","reference_frame":1,"frame":65,"reference_roi":[400,620,1500,850],"target_roi":[0,0,1920,1080]},
    {"id":"near_89","scope":"near","reference_frame":1,"frame":89,"reference_roi":[400,620,1500,850],"target_roi":[0,0,1920,1080]}
  ],
  "refits":[{"id":"near_refit","fit_pair_ids":["near_17","near_41"],"check_pair_ids":["near_65","near_89"]}]
}
```

坐标只是白段示例，需Agent读图重新选择。每种refit至少两个训练帧对、两个检查帧对，检查目标帧不得参与拟合。可分别对近端、中远、联合区域拟合，检查区域之间的代价，不挑训练误差低的平面冒充全域通过。

```bash
python scripts/composite/plane_diagnostics.py --comparison <comparison.json> --plan <plan.json> --outdir <空目录>
```

输出保留原平面和重拟合平面的逐对误差；另对原始双向描述子匹配先拆训练/留出、再拟合H，留出点不参与RANSAC筛选。自由H能解释而固定相机平面解释不了时，只能说组合不相容，不能直接证明素材变形或相机真值。

首帧区域到末帧匹配不足时，可增加较晚参考帧检查当时仍可见的区域。重新锚定改变观测支持范围，不能声称原本已出画的同一块纹理被找回；旧失败与缺证据继续保留。

## 条件固定地图相机

将已声明的平面、参考帧相机和内参作为假设，把参考像素射线与平面求交得到固定地图，再逐帧估计相机姿态。该方法避免继续自由三角化弱平面，但继承地图、内参和尺度的歧义。

```json
{
  "comparison_sha256":"比较文件的SHA256",
  "candidate":"某个公共训练平面候选ID",
  "reference_frame":49,
  "match_ratio":0.7,
  "refine_pose":true,
  "scopes":[
    {"id":"near","reference_roi":[150,650,1000,1000]},
    {"id":"mid","reference_roi":[500,300,1450,650]}
  ]
}
```

```bash
python scripts/composite/planar_map.py --comparison <comparison.json> --plan <map-plan.json> --outdir <空目录>
```

- 参考特征按区域和四分之一像素ID稳定分成训练/测试，跨帧不换分组。每帧双向唯一比率匹配后，仅训练点参与H筛选；每区域至少6个训练内点。
- 用训练对应执行IPPE，检查同侧、正深度；可用LM精修，仍只用训练点。分支按训练误差选择并保留，不按留出误差或轨迹平滑度挑分支。
- 所有原始留出对应均评分，不因不符合H或相机投影而删点。每区域仍需≥12点、分布≥0.1、中位≤3px、p95≤8px；缺点、大偏差明确失败。
- 参考帧只固定坐标规范，不独立验证自身。姿态数量、非参考帧通过数量和原始对应分列；有97姿态不等于97帧通过，不插值填空冒充实测。
- 当前只支持共享零畸变像素、完整原片和固定内参。平面点不能自证真实高度或物理相机，保持`production_ready=false`。

2026-10-20白段开发实测：近端/联合重定面仍失败；固定地图相机得到97姿态，96个非参考帧中92个双区域通过，4帧点不足或有大偏差对应。比率0.6/0.7/0.8与LM已对照，原失败保留，不称盲测成功率或替代原验收。

## Blender诊断工程

```bash
blender --background <仓库跟踪副本.blend> --python-exit-code 1 --python scripts/composite/planar_map_bridge.py -- --map <map.json> --out <新诊断.blend> --report <audit.json>
```

只打开和保存独立副本，目标已存在或等于源文件时拒绝覆盖。不连接GUI、不改生产工作文件。新增逐帧相机并核对全部姿态和实际Blender投影，保留输入哈希、失败观测计数与条件假设。

工程保留重建坐标，未定向、未标定，不冒充CAMERA_SOLVER生产交付。世界尺度、实际产品足迹、体积、连续性与光影另验；诊断导出通过不自动补齐输入观测的失败。

## 探索边界

出画可换锚补当前可见区域，匹配不稳需检查外观与唯一性，相机/平面不相容可试地图重定位。若降低阈值只引入歧义、清洗后点不足、自由模型只在训练点成立，就保留失败；不通过反复挑留出点或放宽门限制造通过。

进一步区分相机/内参、地形、生成形变和真实高度，需要独立唯一对应、相机记录或非共面参考。记录已测方法与未区分假设；“本次输入和尝试未找到通过方法”不等于数学证明无解。
