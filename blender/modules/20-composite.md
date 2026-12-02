# 跟踪与产品合成模块

本模块属于 `blender`，负责相机求解、世界定向与标定、产品落地、光照匹配、时序和合成输出。
跟踪、标定、落地、时序和输出是工具内部步骤，不增加所属管线阶段；产品视频采用路线B时属于其⑦的执行。案例中保留的⑦–⑩是历史步骤标签，不写入当前项目状态。
先读取 [基础模块](00-basics.md) 中与当前操作相关的调用约定，再读取 [输入契约与适用范围](../references/composite/overview.md)。资源裸路径相对 `blender` 根目录。

## 按当前任务加载

需要查看全流程结构时读 [方法索引](../references/composite/workflow.md)；单步请求直接按下表选择。

| 当前任务 | 方法文件 | 主要执行入口（相对 Skill 根） |
|---|---|---|
| 批量素材去重、区分固定/二维层/平面/三维路线，新观测与固定身份留出比较 | [全素材观测与模型分流](../references/composite/tracking-model-routing.md) | `tracking_image_observations.py`、`tracking_model_diagnostics.py`、`tracking_observations_bridge.py`（均在`scripts/composite/`）；网格区域不等于静态掩膜 |
| 近远漂移分因、跨帧可见性、固定平面地图重定位与诊断工程 | [平面诊断与固定地图重定位](../references/composite/planar-resection.md) | `scripts/composite/plane_diagnostics.py`、`planar_map.py`、`planar_map_bridge.py`；条件候选不等于物理高度通过 |
| 在多个相机候选中按必需空间区域选择、拒绝无合格候选的情况 | [空间合同与候选选择](../references/composite/tracking-selection.md) | `scripts/composite/tracking_selection.py`；先用公共训练平面生成comparison，再重算排序 |
| 对照曾验收的工程、区分近/中远区域与历史门、试验历史跟踪配方 | [历史工程对照与分区验收](../references/composite/tracking-reference.md) | `scripts/composite/tracking_reference.py`：capture → measure → compare；`track_autopilot.py --profile last-refine` |
| 判断素材可跟踪性、选解算路线、求解或诊断 | [跟踪方法](../references/composite/tracking.md) | `scripts/composite/lk_trackability.py`、`scripts/composite/track_autopilot.py`、`scripts/composite/track_camera2.py` |
| 修改自动跟踪后用自行准备的固定语料复跑、核对完整与局部窗口 | [跟踪回归与结果契约](../references/composite/tracking-regression.md) | `scripts/composite/run_tracking_benchmark.py`、`scripts/composite/tracking_contract.py`；空清单模板在 `assets/composite/tracking-benchmark.json` |
| Agent识别承载面、给粗带/面内区域、跨帧验证并输出定向工程 | [视觉定面工作流](../references/composite/surface-workflow.md) | `scripts/composite/surface_workflow.py`：prepare → Agent读图 → fit → Agent复核 → apply |
| 检查有高度代理物的落地、投影、纹理支持范围及诊断阴影 | [代理物复核](../references/composite/proxy-review.md) | `scripts/composite/proxy_review.py`；输出诊断预览，不自动认证真实高度/灯光/遮挡 |
| 补充空间观测、比较同轨迹焦距与产品顶部投影差异 | [观测支持与相机敏感性](../references/composite/surface-support-and-sensitivity.md) | `scripts/composite/surface_observations.py`、`scripts/composite/camera_sensitivity.py` |
| 裸跟踪结果整理成可用工程 | [跟踪方法中的交付契约](../references/composite/tracking.md) + [交付检查](../references/composite/delivery.md) | `setup_solver_camera.py` → `orient_world_axis.py` → `scale_world.py` → `check_tracked_blend.py`（均在 `scripts/composite/`） |
| 世界尺度对齐、产品落地、位置/光照/时序、通道与序列帧 | [合成方法](../references/composite/compositing.md) | `scripts/composite/align_world.py`、`place_product.py`、`setup_compositor.py` 等 |
| 保存或交付工程、出具测量证据 | [交付检查与脚本索引](../references/composite/delivery.md) + [门与指标](../references/composite/gates-and-metrics.md) | 对应步骤的检查脚本；设置审计在 `scripts/basics/` |

单步任务只读取该步方法和所需约束。跟踪成功不等于合成已完成；自动搜索报告中的 REVIEW 不代表项目已经验收。

## 诊断时再读

- 运镜、播种、匹配、求解器和切窗：[决策表](../references/composite/motion-tracking-decision-table.md)。
- 同输入解算不一致：[重复性与预算](../references/composite/solver-reproducibility.md)。
- 退化段、PnP、平面约束或停止条件：[退化恢复](../references/composite/degenerate-segment-recovery.md)。
- 已有实测参数与更正记录：[pitfalls.md](../references/composite/pitfalls.md)，按当前症状查找，不通读。

## 交接要求

按当前任务提供真实产物、执行参数、适用范围、未通过项与证据。跟踪工程的相机随动、Z-up、地面位置、尺度来源均需核查；输入未提供真实尺度时显式标记未标定，不能编造尺寸。
整片路线和放行由 `pipelines` 的具体管线决定，文件与状态遵循 `conventions/modules/20-production-projects.md`。本模块不修改上游已接受的设计，也不负责剪辑软件中的最终成片制作。
