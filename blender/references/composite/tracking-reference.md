# 历史工程对照与分区验收

用于已有工程曾通过验收、当前自动候选却表现更差，或“跟踪误差很低但产品漂移”的情况。先恢复历史证据和适用范围，再优化算法。该方法提供平面区域的观测支持，不修改原工程或所属管线的门。

## 1. 建立可比较的基线

- 核对原片版本与SHA256、原片帧映射、实际工程和原门文件。文件名相似不能证明是同一素材；总结报告还需回查逐帧记录、相机与独立空间检查。
- 区分当前完整合成场景与纯跟踪中间件。独立后台进程只读打开参考工程，保留相机、灯光、产品、透明设置和声明尺度，不保存、不套用启动设置、不连接或切换用户正在操作的GUI。
- 参考工程是已接受的项目选择；其世界z=0、焦距和声明尺寸不因此成为物理真值。不同素材的0.45m、0.50m参照不得串用。
- 时间区间、空间区域和产品体积是不同的验收范围。历史中远区域通过与新候选全区域失败可以同时成立；新候选失败不能抹掉历史门。

```bash
python scripts/composite/tracking_reference.py capture --pack <pack.json> --blend <参考.blend> --outdir <空目录> --blender <可执行文件>
```

capture要求已有跟踪根和随解算运动的场景相机，导出相机、根变换、场景角色与尺度信息，核实原工程前后哈希一致。当前只支持原片偏移0、从1开始的完整剪辑映射、零畸变的共享像素空间；其他映射或畸变不得套用本比较。参考平面来自世界z=0的逆变换，根必须为正均匀尺度和正旋转。

## 2. 冻结区域与独立观测

用 [空间观测方法](surface-support-and-sensitivity.md) 先准备bundle。Agent读图选出真正的承载面内部，排除凸起轨道、搭扣、背景与遮挡，按需要分近/中/远。画面下部的纹理能量不等于承载面语义；单矩形ROI也需逐帧确认对应关系。

scope计划格式：

```json
{
  "pack_id": "从pack复制",
  "space": "undistorted_pixel_top_left",
  "reference_frame": 1,
  "frames": [17, 41, 65, 89, 97],
  "required_scopes": ["lid_mid_far"],
  "scopes": [
    {"id":"lid_mid_far", "reference_roi":[500,360,1350,580], "target_roi":[0,0,1920,1080]},
    {"id":"lid_near", "reference_roi":[400,620,1500,850], "target_roi":[0,0,1920,1080]}
  ]
}
```

以上坐标仅为白段案例示例，不能复制到其他素材。候选与区域ID只允许英文字母、数字、下划线和连字符。先声明必需区域，再测量；任何根据结果缩小的范围必须标为事后诊断，并保留原失败结果。生产范围最终需覆盖产品底面、阴影、反射、遮挡的实际可见区域。

```bash
python scripts/composite/tracking_reference.py measure --bundle <bundle.json> --plan <scope-plan.json>
```

分格SIFT、双向唯一比率匹配及独立RANSAC在候选平面之外产生一次对应关系；每个候选使用同一批像素。保存计划、测量和匹配源码快照及哈希。当前每区域/帧要求至少12对、ROI分布占比≥0.1，中位≤3px、p95≤8px；至少两个检查帧，不允许自匹配。匹配不足应记“证据不足”，不能填0误差或当作几何已通过。

## 3. 分开比较相机与定面

候选清单格式：

```json
{
  "common_plane_training": "原fit.json路径",
  "candidates": [
    {"id":"accepted", "reference":"capture输出的reference.json"},
    {"id":"new", "pack":"新pack.json路径", "fit":"新pack绑定的fit.json路径"},
    {"id":"raw_new", "pack":"另一新pack.json路径"}
  ]
}
```

```bash
python scripts/composite/tracking_reference.py compare --observations <observations.json> --candidates <candidates.json>
```

- `as_configured`保留各自当前平面，检查现有配置。参考使用工程世界z=0，其他候选使用绑定自身pack的fit；允许比较未通过的fit作为诊断，不允许据此apply。
- `common_inner_plane`用相同边线与面内对应关系，为每个相机重新拟合平面，减少定面方法差异的影响。需原fit的measurements.json及同目录fit_patch_observations.json；拟合帧不能与检查帧重合。只有pack的新候选必须提供公共训练，否则拒绝。
- 共享原片哈希、像素空间、图像大小、完整帧映射和投影约定；候选自身跟踪门仍需通过PASS/REVIEW。保存输入哈希、拟合平面、逐区逐帧误差、源码快照和叠图：绿色圈为观测，红叉为预测。
- 必需区域逐帧通过才给`scoped_observations_passed`；其他区域失败继续显示，`all_measured_scopes_passed`单列。历史门始终保留；`production_ready=false`，真实高度仍需外部参考，灯光与遮挡另验。

需要从多个候选中选用时，进入[空间合同与候选选择](tracking-selection.md)，按固定必需区域重算并比较最坏帧；不直接用时间误差或轨迹数排序。

## 4. 从历史配方到可选策略

```bash
python scripts/composite/track_autopilot.py --video <原片> --blender <可执行文件> --profile last-refine
```

`last-refine`只尝试一次完整原图：末帧single播种、backward、检出阈值0.25、最小距离20、最多400点、轨迹覆盖0.98、LocRotScale/KEYFRAME、21/71窗口、相关性0.75，并从明确的24mm初值优化焦距。它沿用独立运行ID、输入哈希、超时、清旧解与时间门；不使用自动下部纹理裁区、预处理或切窗。

这是历史成功配方启发的新对照；旧报告未声明焦距初值，当前求解也不保证逐位复现旧解。末帧纹理必须能贯穿所需区间；首帧进入/离开内容多、末帧无纹理或真实三维视差明显时仍应比较其他策略。不能从单素材推广为禁用multi或Affine。

默认搜索梯度保持原样，`--focals`只控制default梯度。已有15条语料、各一次尝试的同预算对照：两种策略各6条完整PASS/REVIEW，last-refine改善白段却丢失R4；这不证明可替换完整默认梯度或提升通用成功率。比较入口与统计边界见[跟踪回归](tracking-regression.md)。以语义承载面覆盖和独立分区结果辅助候选选择，避免时间门提前停止后把候选当成交付。

法向正负和重建坐标是规范选择；比较平面点应使用一致变换，不因法向反号或原点差异直接判相机错误。高于平面的真实物体依然需要焦距/机位或非共面观测约束，平面贴合不能消除上一轮发现的顶部投影歧义。
