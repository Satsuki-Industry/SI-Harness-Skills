# 扩展承载面观测与相机假设敏感性

接在[定面](surface-workflow.md)和[代理物诊断](proxy-review.md)之后，仍属于跟踪合成模块。目标是补观测覆盖，并查清多种相机假设是否都能解释平面、却给立体产品不同投影。单条低误差相机不自动成为唯一解。

执行入口：[surface_observations.py](../../scripts/composite/surface_observations.py)、[camera_sensitivity.py](../../scripts/composite/camera_sensitivity.py)；Blender受控重解：[focal_solve_bridge.py](../../scripts/composite/focal_solve_bridge.py)。依赖现有NumPy/OpenCV，不安装新服务。

## 1. 新观测不改原平面

先冻结原fit及其拟合帧，选未用于平面拟合的新复核帧。示例帧号仅对应开发样本，不能作为通用采样间隔：

```powershell
python -B scripts/composite/surface_observations.py prepare `
  --pack <pack.json> --frames 1,17,25,41,49,65,89 --outdir <空目录>
```

按pack原片偏移抽帧，沿用已确认的去畸变左上像素空间；输入包、图像与坐标身份均有哈希校验。fps从源视频读取并标记来源，不依赖可能为0的clip.fps。

Agent读所有新代表帧后给区域：

```json
{
  "schema":"surface-regions-v1",
  "pack_id":"当前包ID",
  "space":"undistorted_pixel_top_left",
  "reference_frame":1,
  "reference_roi":[300,380,1600,825],
  "validation":[
    {"frame":17,"roi":[300,380,1600,850]},
    {"frame":41,"roi":[250,370,1670,900]}
  ]
}
```

ROI坐标须按本轮图像填写，排除凸起边框、锁扣和背景。扩区域和算法是开发选择，不是新素材盲测；不得在看过失败后删去该帧并复述通过率。

```powershell
python -B scripts/composite/surface_observations.py measure --bundle <bundle.json> --regions <regions.json>
python -B scripts/composite/surface_observations.py check `
  --bundle <bundle.json> --observations <observations.json> --fit <原fit.json> --job <proxy-job.json>
```

当前检测起点为4×3空间分格、每格SIFT400、四分之一像素位置去重、双向唯一匹配/比率0.7、独立RANSAC3px。对应关系筛选不使用待验平面；所有稳健内点都进入残差报告，不能再按平面误差挑“好点”。至少12个对应、ROI覆盖10%、中位≤3px/p95≤8px，四个底角都在参考对应点凸包内才通过该位置的支持门。

每轮测量写入独立目录，保存区域与测量源码快照/哈希。check复核原平面及底角，生成support_####.png；不改原fit、原代理物报告或已有项目状态。两组观测之间不能混帧/坐标身份，拟合帧不得进入新的验证列表。这里保留的是表面观测，相机仍来自上游全片求解。

## 2. 固定轨迹比较焦距假设

```powershell
python -B scripts/composite/camera_sensitivity.py solve `
  --pack <pack.json> --outdir <空目录> --blender <exe> --focals 24,35,40,50,60
```

- 输入工程和视频复制到隔离目录，脚本冻结后依次启动独立后台进程。源工程只读，不连接GUI，不用factory-startup。
- 每档重新加载相同轨迹，固定权重和原关键帧对；只改变焦距，关闭焦距/主点/畸变优化，不重跟踪、不删点、不按各档重新筛轨迹。每遍清旧解，执行fresh_solve有效性检查。
- 逐档记录新run_id、输入/标记/工程哈希、命令、日志、逐帧误差和相机导出。标记前后或档间哈希、关键帧对不同即不能视为本受控对照。无新有效回执、非零退出或缺工程都不沿用旧结果。
- 本轮仅支持零畸变共同像素空间。固定轨迹实验回答“这些轨迹允许哪些相机假设”，不代表各焦距重新优化跟踪后能达到的最佳结果。不得把最低跟踪误差档自动定为物理真值。

## 3. 统一平面和虚拟产品条件后比较投影

```powershell
python -B scripts/composite/camera_sensitivity.py compare `
  --run <run.json> --fit <原fit.json> --observations <新observations.json> --job <proxy-job.json>
```

对每个候选使用相同的原拟合帧边线和面内对应关系重新拟合平面，再用新观测筛查；原拟合输入保持不变。跟踪门、坐标回投、平面拟合或新观测失败的候选单列排除原因，不参与投影范围计算。

各候选以同一远边方向、平面法向、参照宽度建立可比世界坐标，按相同参考像素锚点和声明尺寸放置虚拟产品。输出俯角、底角与顶角在各帧的最大两假设像素差，以及1/中/末帧的顶面叠加图。分开报告所有位置和“所有候选均有底面观测支撑的位置”，不让未验证区域掩盖适用范围。

只有一个可用候选时返回insufficient_hypotheses，不能将0px差当作没有不确定性。多候选范围只是**给定有限焦距集合、共享轨迹与平面/尺度假设下的条件差异**，不是统计置信区间、真实误差上界或所有相机模型的不确定范围。这里不自动给产品合成PASS。

若多种候选均通过平面检查，顶部却差很多，优先取得焦距/相机标定或真实非共面观测；有意按设计匹配透视时需保留设计假设。增加同一平面内的点可以改善覆盖，却未必消除焦距/俯仰耦合；也不能通过反复缩小候选区间制造虚假稳定。
