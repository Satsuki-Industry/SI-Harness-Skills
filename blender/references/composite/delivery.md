## 可复用脚本

| 脚本 | 职责 | 关键点 |
|---|---|---|
| `plane_diagnostics.py` / `planar_map.py` / `planar_map_bridge.py` | [平面分因与条件地图重定位](planar-resection.md) | 换锚补可见区域、固定相机平面重拟合、训练/原始留出分离的IPPE/LM；独立诊断工程，未定向/标定/物理验收 |
| `tracking_selection.py` | [按独立空间合同推荐候选](tracking-selection.md) | 重算相机覆盖、投影和区域误差，必需项全过后按最坏p95排序；无人合格明确拒绝，不改blend或生产门 |
| `tracking_reference.py` / `tracking_reference_bridge.py` | [历史工程与分区对照](tracking-reference.md) | 参考工程只读导出；同原片、同匹配像素、分当前/公共训练平面；保留近端失败和证据不足，不替换历史门 |
| `surface_observations.py` / `camera_sensitivity.py` / `focal_solve_bridge.py` | [空间支持与受控焦距对照](surface-support-and-sensitivity.md) | 新表面观测不改旧fit；相同标记与关键帧对重解，单列底部/顶部条件投影差异，不当作真实高度置信区间 |
| `proxy_review.py` / `proxy_geometry.py` / `proxy_blender_bridge.py` | [有高度代理物复核](proxy-review.md) | 尺寸/落地/全部解算帧投影，保留纹理支持内的底角H检查，诊断阴影RGBA；虚拟顶部不能替代外部三维真值 |
| `surface_workflow.py` | Agent视觉定面编排 | [prepare/fit/apply工作流](surface-workflow.md)；输入和源码哈希绑定、保留帧验收、定向标定后重开复验；非零畸变暂不打包 |
| `surface_geometry.py` | 多帧平面几何与观测验收 | 矩形边线或面内纹理平面；独立对应关系检查和保留帧分离；重算通过条件，不仅信任passed字段 |
| `surface_blender_bridge.py` | 导出相机/观测与核查定面工程 | 跟踪投影约定、相机随动、+Z、z=0、声明宽度和渲染相机投影；不证明产品光影质量 |
| `clip_context.py` | 无头下构造 `CLIP_EDITOR` 上下文 | 跟踪算子的前置条件；92 个 `clip.*` 算子在 4.5.2 / 5.0.0 / 5.2.2 上无差异 |
| **`track_camera2.py`** | 跟踪步骤 相机跟踪主用 | 末帧单锚点 + 反向跟踪；两遍解算 + 双重筛选（相对误差阈值 + 上限）。**已内置**：场景帧范围对齐 clip + 断言、按名字删轨迹并核对实效、**逐帧**误差输出与逐帧门判定；跟踪器参数（`--motion-model` / `--pattern-match` / `--pattern-size` / `--search-size` / `--corr-min`）可覆盖 |
| **`track3.py`** | 难素材跟踪主用（v3） | 密集多锚点播种 + 每锚点配额；`--probe` 扫全片“每帧能检出多少点”定位点荒漠；暴露 `--pattern-match` / `--pattern-size` / `--search-size` / `--corr-min` / `--motion-model`；**删轨迹按名字并核对实效**；输出逐帧相机覆盖 |
| **`setup_solver_camera.py`** | 🔴 **跟踪交付收尾（第 1 步）：补 `CAMERA_SOLVER` 相机 ＋ 矩阵语义自检** | `track_camera2.py` **只留解算、不建相机** —— 不补的话打开工程时间轴上相机不动、`constraints` 数为 0。本脚本建相机（`lens`/`sensor_width` 取自 clip）、指向本 clip、设 `scene.camera` 与 fps/帧范围；**并逐帧核对 `cam.matrix_world == T @ reconstruction.cameras[f].matrix`**（`T` = recon→世界的摆放，未定向时是单位阵）。工程已有 `__TRACK_ROOT__` 时新相机会自动挂上去以继承定向。保存后重开核对。**并检查承载面是否水平**，不平就提示跑下一步 |
| **`orient_world_axis.py`** | 🔴 **跟踪交付收尾（第 2 步）：把世界定向成 Z-up，并把承载面放到 z = 0** | 裸解算的世界 = 首帧相机坐标系（前后落在 Z 上、没有水平面），实测承载面法向与世界 +Z 差 **54.6°**。本脚本用**承载面**定义上方向，旋到世界 +Z，并把旋转**左乘**到父空物体 `__TRACK_ROOT__`（与 `align_world.py` 共用）。**并且平移定心**：只旋转不定心的话地面会落在 z ≈ −(相机起始高度)，与"世界 z=0 是地面"的通用约定相反 —— 默认把**承载面质心**放到 (0,0,0)（`--origin-xy surface`；另有 `camera` / `keep`）。⚠️ 附带好处：把原点放在承载面上以后，标定步骤按比例缩放 `__TRACK_ROOT__` 时**地面会留在 z = 0**。全程在**世界空间**算增量 ⇒ **幂等**；自检：`cam = M ∘ 原世界矩阵`、承载面夹角 < 0.05°、**地面 z ≈ 0**、相机在平面上方、解算未被改动。点云不共面时**拒绝自动定向**（要求 `--floor-from selected`），避免把墙当地面 |
| **`check_tracked_blend.py`** | 🔴 **交付件验收（只读，不改文件）** | 一次盖住 **解算 / 结构覆盖 / 交付形态 / 世界朝向 / 剪辑源** 等项，需显式传入 `--project-root` 判断剪辑源，退出码非零即未过。给"别人交来的 / 上一轮的"工程做验收，或当门证据的采集器。与另两个脚本的分工：那两个**会写**文件并自检，本脚本**只查不改**。⚠️ 判世界朝向用**承载面法向**，不用相机 up |
| **`scale_world.py`** | 🔴 **跟踪交付收尾（第 3 步）：把世界标定成公制** || 反求的世界**默认无量纲**（SfM 只能恢复形状）。不标定就等于假设"1 单位 = 1 米"—— 实测一个素材因此把 0.70 m 的箱子当成 **3.0 m**，产品（0.16 m）在画面里只占 **5.8%**。做法：**一个已知真实长度 ↔ 一个量出来的单位长度**（`--frame/--points` 把两个像素点反投到承载面、或 `--units`、或 `--pc1`），算 `s = M / U`，然后**绕世界原点均匀缩放** `__TRACK_ROOT__`。⚠️ 前提是"承载面水平、地面在 z=0"（先跑 `orient_world_axis.py`）—— 地面过原点 ⇒ 绕原点缩放**不会把地面推走**。标定出处写进根物体的 `__world_scale__`，供 `check_tracked_blend.py` 报告。<br>⚠️⚠️ **`--ref-length` 同时是"产品占画面多大"的旋钮**：未标定的世界里**参照尺寸就是尺子**，产品占比 **∝ 1/参照尺寸**（实测 0.70 → 0.50 m ⇒ 末帧 **32.4% → 44.8%**）。**代价是这等于声明承托物的真实尺寸** —— 声明偏小，产品相对承托物就**读起来偏大**。要选说得过去的数，并把声明写进 `ref_label`（见 `pitfalls` 2.28） |
| **`product_frame_share.py`** | 🔴 **产品在画面里到底占多大 —— 线性占比 ＋ 面积占比** | 对一个地面落位逐帧算产品外接盒投影凸包的 宽/高/面积 占比，并 `--scan` 搜索"全程在画面内且占比最大"的落位（可 `--emit-empty` 写成建议落位空物体）。⚠️ **"占比"有歧义，必须两个都给**：设计文档写"占宽 45%"是**线性**；观众感知更接近**面积**，两者**差一个平方**（实测宽 29.9% × 高 37.2% ⇒ 面积只有 **10.3%**）。⚠️ 占比 = 产品尺寸 ÷ **该处的画面宽**，而画面宽由**相机到该点的距离**决定 —— 所以"把承托物改小"之所以有效，是因为它让**相机更近**，不是承托物本身 |
| **`plane_fit.py`** | 「从 bundle 点拟合承载面」的**唯一实现** | 供 `diag_track_coverage.py` / `export_plane_cam.py` / `orient_world_axis.py` / `setup_solver_camera.py` / `check_tracked_blend.py` 共用。⚠️ **两件事只在这里讲**：① PCA 法向的**符号是任意的**，必须由调用方按语义归一（自检里漏了会得到 180° 的**假失败**）；② 看 `planarity_ratio` 才知"是不是一张平面"（~1% 才是；既有地面又有墙时必须只喂地面的点） |
| `per_frame_error.py` | 🔴 **判门必用：识破“假覆盖”** | 逐帧相机重投影误差 + p95 + **连续超限段** + 缺帧 + 每帧有效 marker 数 + 逐帧原始表。⚠️ 口径是“**每帧平均误差**的跨帧统计”，不是“每帧内 marker 误差中位”。**无相机时非零退出** |
| **`diag_track_coverage.py`** | 🔴 **交付前必用：结构覆盖诊断（识破“平面退化的假 PASS”）** | 重建点云 PCA 三主轴跨度 + **平面拟合残差占比** + 深度比 + 每条轨迹的画面均值/跨度（看是否只聚成少数簇）+ 相机路径摘要。用于写**适用范围**。⚠️ 它回答“解算覆盖了哪些结构”，**不回答“解准不准”**，要和 `per_frame_error.py` 一起读 |
| **`crosscheck_plane_homography.py`** | 🟢 **独立单应分带交叉验证** | 用 SIFT+RANSAC **独立**估计帧 1→帧 f 的单应，与“解算相机 ＋ 帧 1 平面”导出的平面诱导单应比对，**按画面分带**报残差，并输出双网格叠加图。⚠️ 是“独立估计器 ＋ 独立对应关系”的几何一致性校验，**不是留出观测验证**。依赖 `opencv-python`；需先跑 `export_plane_cam.py` |
| **`lk_trackability.py`** | 可跟性诊断（不依赖 Blender） | 短程 FB、环路、单应内点与长程曲线都只提示风险；阈值尚未按最终标签标定，不据此判废 |
| **`track_autopilot.py`** | 候选搜索入口 | 独立 session/attempt、输入哈希与进程状态核验；整段与局部窗口分列，默认只有满足请求区间的候选能提前停止；结果不是交付验收 |
| **`sweep_focal.py`** | 只做焦距阶梯 | 逐档跑并在报告里排序；`--extra` 透传其它参数。实测焦距是**决定性**的（同片 35mm PASS / 40mm max 605px FAIL） |
| **`preprocess_clips.py`** | 生成预处理素材 | CLAHE / 2× 放大 / 叠加。⚠️ **预处理要按片选型**：锐化救过一条暗片（2.66 → 1.36），CLAHE 却把同片毁到 47.16（见 2.72） |
| `blender_path.py` | Blender 可执行文件自动发现 | 环境变量 `BLENDER` → `PATH` → 常见安装目录；**不写死任何本机路径**，供上面几个脚本 import |
| `pick_floor_by_view.py` | 自动挑承载面（RANSAC） | 从 bundle 点云里按"看起来像地面"挑平面，输出可选中的轨迹与平面参数，供 `orient_world_axis.py --floor-from selected` 用 |
| **`parallax_probe.py`** | 🟢 视差 / 退化诊断 | 用单应内点率随基线拉长的衰减判断"镜头有没有视差、SfM 是否退化"。⚠️ 基线拉长后内点率必然下降（那是视差，是好事）；**降到接近 0 才说明匹配混乱** |
| **`motion_type_probe.py`** | 🟢 运动类型判定 | 帧 1→k 的仿射缩放 / 单应投影分量 / 内点率 ⇒ 区分"沿视轴平移"与"含旋转运镜"，并给平面性。用于**推翻"平面+平移必退化"**那条错结论（前推镜头实测 PASS 0.41–0.74） |
| **`agent_guided_edges.py` + `edge_extent.py` + `edges_normal_to_recon.py`** | 🟢 自动定承载面（Agent 视觉 + 带约束检线） | 给几条**粗略带**（不用点像素），程序做 Canny+Hough+合并+亚像素精修，再由两条边族求法向，输出 `--normal-file` 给 `orient_world_axis.py`。`edge_extent.py` 判断"这条直线在画面哪一段才是那条边" |
| **`select_floor_tracks.py` + `attribute_surface.py`** | 🟢 选出承载面上的轨迹 | 按画面证据把轨迹归属到承载面，供 `orient_world_axis.py --floor-from selected`；比"整片点云拟合"可靠（后者常把墙/背景也算进去） |
| **`verify_ground_plane.py`** | 🟢 定向结果目视复核 | 把定向后世界的 z=0 投回某一帧，判断"定向是否真的对上了可见地面" |
| **`verify_homography.py`** | 🟢 平面解的决定性验证 | 用被跟踪点检验"真值平面诱导的单应"是否正确（板上钉钉的几何验证） |
| `dump_cameras.py` | 导出相机矩阵与内参 | 供多帧一致性打分或外部复核 |
| `study_trackability.py` | 研究：2D 特征预测可解性 | 环路闭合 / 10 帧单应内点 / 纹理能量等指标一次算出，用于**给一条素材判"值不值得试"** |
| `relink_and_save.py` | 交付前重链剪辑源 | 把工程里的剪辑源重链到项目内路径并另存规范名，**重开后验证解算未被破坏** |
| `probe_state.py` | 只读状态探针 | 打印相机高度 / 地面 z / 尺度 / 单位 / 根物体属性。⚠️ "自检失败就不保存"的脚本要用它**回读确认到底存没存**（本会话踩过：`scale_world` 静默不保存） |
| `export_plane_cam.py` | `crosscheck_plane_homography.py` 的 Blender 侧前置 | 导出归一化 `K`、主平面 `(n,d)`、指定帧的相机矩阵，**并导出实测 marker ＋ bundle 点**（让你能自己重跑坐标约定标定，而不是相信文档里的数字）。⚠️ **坐标约定用错会得到 10³ px 量级的假误差** —— 见 `references/composite/pitfalls.md` 2.17 |
| `solve_window.py` | 🔴 **分段窗口解算** | 只解 `--start/--end` 窗口；**先 `clear_solution` 并确认相机数为 0**；窗口外 marker 用 `mute` 隔离（`--no-strict` 可关）；`use_keyframe_selection=False` 钉住 a/b（`--auto-keyframes` 可切自动）；关键帧对**列出候选**而非只给一个赢家；求解失败**响亮 FAIL 且不保存** |
| `analyze_markers.py` | 逐帧 marker 覆盖诊断 | 定位“点荒漠”与每 25 帧分布。⚠️ 它只证明“有没有观测”，**不证明对应正确** |
| `export_path.py` | 导出相机路径 CSV + 摘要 | 含逐帧重投影误差与步长统计；⚠️ SfM 尺度任意，**CSV 里的位移不是米** |
| **`clean_resolve.py`** | 🟢 **两阶段解算的第 2 步** | 按**上一次可用解**的逐轨迹误差剔除离群轨迹 → 清旧解 → 重解。本项目实测：中位 1.65→**0.80 px**、超 2px 帧 137→**3**、**双峰消失**。⚠️ 阈值必须实测（本项目 2.5–3.0 最优，>2.2 仍双峰，>4 全坏） |
| `analyze_track_error.py` | 轨迹误差 vs **深度分桶** | 判断某段误差高是"近处点烂 / 远处点烂 / 少数离群轨迹"。本项目实测**越远越差**（最远 20% 中位 2.60、p90 11.51），并抓到 dist=992 的飞点 |
| `compare_branches.py` | 两个解是"同一分支不同精度"还是**镜像/扭转对** | 允许反射 vs 纯刚体的 Kabsch 残差比。本项目实测比值 **0.996 → 不是镜像**；但发现**坏解的轨迹跨度是好解的 2.2 倍**。⚠️ **这是"可疑之后的确认工具"，不是筛查工具** —— 筛查改用**符号**：俯仰增量的符号 ＋ 重建平面法向相对视轴的符号（实测抓到过 +22.39° 的镜像解） |
| `verify_solve.py` | 投影叠加复核（**不经过渲染器**） | 重建 3D 点 × 解算相机 → `world_to_camera_view` → 叠加到 ffmpeg 原始帧。⚠️ **是“拟合复核”不是“独立验证”**（点与相机同源）；⚠️ **未应用镜头畸变**，k≠0 时须先适配 |
| `viz_tracking_overlay.py` | 标注图（坐标网格 + 目标框 + 标记质量着色） | 人眼复核用 |
| `auto_seed_gaps.py` | 补点 | **隔离评估 + 回滚保护**（新点污染会让误差从 0.47 飙到 20 px） |
| **`align_world.py`** | 标定步骤 尺度标定 + 相机烘焙 + 参考物体 | 尺度比例可反解；全相似变换**不可靠**（近直线轨迹退化） |
| `render_align_check.py` | 标定步骤 验证第 1 步：参考物体渲成透明背景序列帧 | 不接合成器、不接视频源（后台读 mp4 像素不可靠） |
| `composite_check.py` | 标定步骤 验证第 2 步：PIL 逐像素 Alpha Over 出验证图 | 用 alpha 作混合量、**RGB 原样**（预乘假设会得到发白鬼影） |
| `measure_lighting.py` | 落地与光照步骤 之 1：从视频帧测光照契约 | `--plate` 必须是 ffmpeg 抽的原始帧 |
| `fix_colorspace.py` | 色彩空间按**项目 OCIO 契约**设置 | ⚠️ 输入编码与 view transform **作用不同**，不要求字符串相同；表内 `ACES 1.3` 是**本项目契约取值** |
| **`place_product.py`** | 落地与光照步骤 产品识别 / 落地 / 光照匹配 | up 轴按 **shadow catcher 承接面投票**；已有承接面则不自建；位移超 20% 告警 |
| `sync_scene_timing.py` | 时序步骤 时序对齐 | fps 与帧范围对齐到 clip |
| `setup_compositor.py` | 输出步骤 合成器输出 | `transparent` / `composite` / `both` 三模式，幂等，保存后重开验证 |
| `setup_passes.py` | 输出步骤 辅助通道 | Z/运动矢量/法线/位置/索引/AO/Cryptomatte → 多通道 EXR |
| **`check_position_gate.py`** | 🔴 **位置门** | 与基准工程逐物体比对；必须**双向验证**；必须先量目标再 open 基准 |
| `check_consistency.py` | 渲染参数一致性机器校验 | 文件级差异必须为 **0** |
| `export_alpha.py` | 透明背景序列帧导出（首选） | 产物在 File Output 节点的 `directory`，**不走 `render.filepath`**；必须 CYCLES |
| `export_solid_bg.py` | 纯色背景抠像导出（兜底） | 不依赖 alpha 行为；产品是深色/金属时尤其稳 |

---

## 自动跟踪回归

[结果契约与复跑方法](tracking-regression.md)解释候选有效性、请求区间、固定语料和独立输出。

## 硬规则（踩过坑的）

1. **`<blend>` 必须放在 `--` 之前**。放在后面 Blender 会当成脚本参数、
   **不打开场景**，静默渲染 factory 默认立方体（EEVEE / AgX / **1.9 秒出图**），
   **完全不报错**。脚本必须断言 `bpy.data.filepath` 非空、引擎是 CYCLES。
2. **渲染前显式配 GPU**：`--factory-startup` 会重置偏好 → Cycles 退回 CPU、0 设备，
   慢约 6 倍（实测 **6 min/帧 → 90–131 s/帧**）。
3. **色彩空间遵守项目 OCIO 契约**：正确标记输入编码 + 使用项目规定的 view transform。
   ⚠️ 两者**作用不同**（一个解释输入编码，一个把线性结果映射到显示），
   **不要要求它们字符串相同**，也不要把某个项目的 `ACES 1.3` 偏好变成所有素材的规则
   （那是本项目契约的取值，不是通用要求）。
4. **透明背景先查四件事，不要先怪引擎**：引擎能力、`film_transparent`、RGBA 格式、**合成器连线**。
   ⚠️ **"只有 CYCLES 能出透明 alpha"已被实测证伪**：本机 5.2.2
   **EEVEE + `film_transparent=True` + RGBA PNG，零 alpha 像素占 78.9%**（alpha min 0 / max 1）。
   本项目旧案例用 CYCLES 是**因为 shadow catcher / 材质 / 通道需求**，**不是因为 EEVEE 不支持透明**。
   （那只证明 EEVEE 的透明输出能力，**不保证**其阴影捕捉与辅助通道和 Cycles 等价。）
   🔴 真正的坑在另一处：场景若开着合成器，渲染结果会被**洗成不透明**
   （实测 alpha 恒为 1.0），且 **`scene.use_nodes = False` 在 5.2 写进去不生效**。
   → 拿裸 Render Result 时改用"黑底 + 绿掩膜"或直接在 Python 里投影，别和 alpha 纠缠。
5. **不要往已连线的插槽写 `default_value`**（World 的 `Background.Color` 被环境贴图连线，
   写了是空改且污染工程文件）。
6. **`open_mainfile` 会摧毁旧 Scene** —— 重开后必须重新取全部引用。
7. **输出路径碰撞才会互相覆盖**（实测磁盘上只剩一个，而渲染照样报成功）。
   关键看**最终解析出的输出路径**（`directory` + `file_name` + 帧号 + 扩展名），
   **节点显示名并不等于文件路径**；不同目录下同名未必冲突。
8. **Blender 5.2 的 File Output 节点要按 `media_type` 分流**：
   多层 EXR 用 `node.format.media_type='MULTI_LAYER_IMAGE'`；
   **PNG 等单图先设 `node.format.media_type='IMAGE'`，再设 `file_format='PNG'`**。
   ⚠️ "新建 File Output 只能 EXR multilayer、PNG 只能沿用旧节点"**已被实测证伪**
   （默认是 `MULTI_LAYER_IMAGE`，直接设 PNG 确实报错，但先切 `media_type` 就能设）。
   **API 赋值成功后仍要小图写盘验证。**
9. **接触阴影只在主图 alpha 里**（`RGB=0`、`alpha=阴影强度`）；
   **Cycles 没有 Shadow 通道**（`use_pass_shadow` 不产生插座）。
   ⚠️ 这是**特定配置的观察**；有彩色间接光贡献或专用 shadow catcher pass 时要**重新测编码**。

全部坑（含根因、对策、实测数据）见 `references/composite/pitfalls.md`。

---

## 结论强度与未验证项

**证据标签取值为**：`实测·本项目` / `实测·外部复核` / `源码或API` /
`通行·本项目未验证` / `推断`。
**"某次对照中更好"不等于"所有素材必需如此"**；
`references/composite/meta-lessons.md` 的元教训是**经验归纳**（由具体事故推出），
**不是对所有任务的对照实验**。标注为 `推断` 或 `通行·本项目未验证` 的不得当作既定事实。

**未验证 / 待办（诚实标注）**

- ⬜ **完整序列导出**未跑（97 帧 × ~90–131 s ≈ 2.5–3.5 h）。
- ⬜ **独立阴影序列**（产品 `visible_camera=False` 另渲一趟）未实现。
- ⬜ **HDRI / 实体灯分支**代码在但未实测。
- ⬜ **求解器非确定性的底层根因未定位**：未做单线程自编译对照，
  也没有公开的 seed 解决方案。只能写"本项目观察到重复输出差异，原因待隔离"。
- ⬜ **退化段的恢复路线（PnP 重定位 / 固定地面延续 / 留出模型比较 / 畸变标定）
  全部未实施** —— 见 `references/composite/degenerate-segment-recovery.md`，
  它们都是**待执行方案**，不得写"已救回"。
- ⬜ **运镜决策表**是原理 + 经验构成的**试验起点**，
  没有覆盖各类运镜的 Blender 基准集；表内推荐参数**必须短段验证**。
- ⬜ 阈值来自**有限素材**（97 帧 AI 场景 + 627 帧手机手持），
  换素材、换光照、换分辨率后**需要重新实测并重设门**。
- ⬜ `verify_solve.py` 目前**只做拟合复核**，尚无留出点/分层独立验证模式。

---

## 能力契约（Harness 架构）

> 本模块 是 Harness **Capability 层**的成员。编排（什么时候做、做完交给谁、过不过门）由 Pipeline 层负责；
> 目录骨架、命名、落盘与状态由 `conventions/modules/20-production-projects.md` 负责。本模块 只负责「这件事怎么做才对」。

| 项 | 内容 |
|---|---|
| **加载时机** | 外部工具能力 · 执行期按调用加载（Blender 相关操作） |
| **被哪条管线调用** | pipelines/modules/video/product-video.md 的「路线 B」形态：影响 ③ 产品资产锁定 与 ⑦ 视频生成 |
| **可独立触发** | 是 —— 用户直接要求「把产品合成进这段视频」「解算相机跟踪」「产品落地对不上」 |
| **不负责** | 关卡编排与门通过线（Pipeline 层）；3D 建模与精修（modules/10-production.md）；剪辑配乐 |

### 输入

本模块 有**两个入口**，避免"必须先过跟踪门才能调跟踪能力"的循环前置条件：

| 入口 | 输入 | 走哪几步 |
|---|---|---|
| **跟踪入口**（未求解素材） | 原始场景视频（画面内不含产品） | 步骤 1（相机跟踪）→ 视需要 2（尺度标定） |
| **合成入口**（已验收相机/坐标契约） | 已解算且通过跟踪门的工程 + 产品 3D 资产（集合 + 控制根空物体）+ 基准工程 | 步骤 4–11 |

两个入口都**不负责**门的通过线（由 Pipeline 层定义），只产出证据。

### 输出

渲染序列帧 / 合成后的视频段（产物形态与落盘位置由 Pipeline 层与 `conventions/modules/20-production-projects.md` 定义）

### 不动项

- 不改上游已锁定的产品 3D 资产结构（控制根与后代范围）
- 不改 AI 场景视频本身（只做相机解算与合成）
- 不自行放行：四道门的通过线由 Pipeline 层定义，本模块 只产出证据

### 自检项

1. `bpy.data.filepath` 非空（否则就是 `<blend>` 放错位置）；走合成/渲染分支时
   `scene.render.engine == 'CYCLES'` 且渲染前已显式配置 GPU 设备
   （`addon_utils.enable("cycles")` + `compute_device_type='OPTIX'` + 启用非 CPU 设备 + `cycles.device='GPU'`）
2. **帧率与帧范围对齐到 clip / 求解窗口**（按 `fps/fps_base` 的有效帧率，不是整数 round）；
   `scene.frame_start/end` 同步（**是交付纪律，不是观测隔离手段**）
3. 产品族**通过控制根的全部后代**确定（含 CURVE），三轴世界包围盒与基准工程一致（容差 **1e-4 m**）
4. 🔴 **跟踪门按"逐帧 + 可见范围"判，不用单一全局数字**：
   跑 `scripts/composite/per_frame_error.py`，看**逐帧中位 / p95 / 连续超限段 / 缺帧**；
   阈值与**有效可见帧范围**由项目契约定义。
   未达门的较好候选标 **REVIEW**，**不写 PASS**；
   缺相机帧是 **FAIL/待补**，**不填 0**。
   ⚠️ 不要用相机步长当门（尺度任意；纯旋转/静止零位移本就正确）。
   🔴 **过门之后、交付之前还要做"结构覆盖诊断"**（`scripts/composite/diag_track_coverage.py`）：
   逐帧误差低 **不等于** 画面被约束住 —— 实测出现过"0.2842 px ＋ 97/97 帧覆盖"
   而重建点云是**一张纯平面、背景零重建**。
   必须报出：重建点云的**三主轴跨度**与**平面拟合残差占比**、轨迹的**空间分布**、
   以及由此得出的**适用范围**。交付文案只能是"解算在它有点的地方对"。
5. 🔴 **跟踪交付的工程必须含一个受 `CAMERA_SOLVER` 约束的相机**（`scripts/composite/setup_solver_camera.py`）。
   `track_camera2.py` 只留解算、**不建相机** —— 不补的话打开工程时间轴上相机不动。
   自检读 `constraints` 里 `CAMERA_SOLVER` 的数量；核对 `cam.matrix_world == T @ recon.cameras[f].matrix`。
6. 🔴 **世界必须是 Z-up，而且承载面（产品要放上去的那张面）= 地面 = z 0**（`scripts/composite/orient_world_axis.py`）。
   裸解算的世界是**首帧相机坐标系** —— 前后落在 Z 上、没有水平面（实测承载面差 54.6°）。
   **只旋转不定心不够**：那样地面会落在 z ≈ −(相机起始高度)，而通用约定是"世界 z=0 是地面"。
   默认把承载面质心放到 (0,0,0)。判据用**承载面法向**，**不用**相机 up（俯拍时会误报）。
   定向载体是父空物体 `__TRACK_ROOT__`（与标定步骤共用：朝向与位置在这里、尺度在那里）。
   未定向/未定心就交付 = 交付了一个朝向或位置不对的场景。
7. 🔴 **世界尺度必须标定成公制**（`scripts/composite/scale_world.py`）。反求的世界**默认无量纲**：
   **不标定就等于假设"1 单位 = 1 米"** —— 实测一个素材因此把 0.70 m 的箱盖当成 **3.0 m**
   （产品 0.16 m 放上去只占画面宽 **5.8%**；标定后 **15.6% → 25.9%**）。
   做法：**一个已知真实长度 ↔ 一个量出来的单位长度**（像素点反投到承载面最可控），
   然后绕世界原点均匀缩放 `__TRACK_ROOT__`。
   ⚠️ 前提是"承载面水平、地面在 z=0"（先跑 `orient_world_axis.py`）：地面过原点 ⇒ 缩放不会把地面推走。
   ⚠️ **标定之后要复核"产品在画面里占多大"** —— 若仍远小于设计目标，问题不在尺度而在**构图**：
   承托物与产品的尺寸比是物理事实，改尺度改不了它（要改就得换素材或改机位）。
8. 每个 File Output 节点的**最终输出路径**（directory + file_name + 帧 + 扩展名）**互不冲突**，
   且产物**真的出现在磁盘上**（找不到是错误，不是警告）
9. 色彩空间遵守**项目 OCIO 契约**：正确标记输入编码 + 项目规定的 view transform。
   ⚠️ 两者作用不同（一个解释输入编码，一个把线性结果映射到显示），
   **不要要求它们字符串相同**，也不要把某个项目的 ACES 偏好变成所有素材的规则。
10. 🔴 **设置契约：产物里的设置不许是"意外"**。交付/保存前跑
    `modules/00-basics.md` 的 `audit_blender_settings.py --blend <产物> --keep "<刻意保留的键>" [--apply]`，
    把"**用户基线** vs 文件实际值"摊开；**退出码 2 = 有非刻意差异**，当交付门用。
    ⚠️ 一切设置**不要用 `--factory-startup` 剥掉用户偏好**换来 —— 默认调用就不加它。
    实测代价：交付件曾带着 `BLENDER_EEVEE` / `AgX` / `cycles.device=CPU` / `length_unit=METERS`，
    全是**出厂默认**而不是用户的 `CYCLES` / `ACES 1.3` / `GPU` / `CENTIMETERS`，用户得逐个改。
    ⚠️ **刻意保留**的键（如全片规格 `render.fps` / 分辨率 / 帧范围）必须显式列出并写理由。
11. 求解类脚本：**从不可变输入开始 → `clear_solution` 并确认相机数为 0 → solve →
    异常即 FAIL**；失败时**不得**读取旧 `reconstruction` 当本次结果

### 规范关系

- 落盘位置、命名、state 契约：遵循 `conventions/modules/20-production-projects.md`，本模块 **不重述**
- 若本模块 需要偏离 `conventions/modules/20-production-projects.md`，必须显式写 `override: project-conventions §X —— 原因`

### 按需读取

| 场景 | 读 |
|---|---|
| **运镜类型 → 播种/匹配/运动模型/求解器/切窗/验证** | `references/composite/motion-tracking-decision-table.md` |
| **同输入为何给不同解、重复预算与选择规则、关键帧对** | `references/composite/solver-reproducibility.md` |
| **解不出来怎么办**（诊断顺序、PnP/地面约束/畸变/平面跟踪/停止条件） | `references/composite/degenerate-segment-recovery.md` |
| **自动跟踪的配方与实测参数**（探针判据 / 纹理区 / 锚点甜点 / 放宽覆盖 / 预处理选型 / 截短 / 自动畸变） | `references/composite/pitfalls.md` 的 **2.63–2.73** |
| **626 帧手机手持案例**（窗口表、非确定性产物、更正过的说法） | `references/composite/cases/20260924-phone-627f.md` |
| 门与指标 | `references/composite/gates-and-metrics.md` |
| 全部坑（根因/对策/实测数据） | `references/composite/pitfalls.md` |
| 流水线阶段与脚本用法 | `references/composite/pipeline-and-scripts.md` |
| 元教训（方法论层面的教训） | `references/composite/meta-lessons.md` |
