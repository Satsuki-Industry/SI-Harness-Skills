# 全素材观测与模型分流

用于一批素材同时含弱视差、角色动画、粒子、局部形变或断变时。属于相机跟踪的诊断步骤，不新增管线阶段，不改变生产 owner/schema。

## 先冻结语料，再分流

1. 按源文件字节数、SHA256去重；原镜号与未编号素材身份保留。静帧不是动态跟踪样本。
2. 核对实际解码帧、PTS与元数据帧率。几何分析使用从1开始的原片帧号；需要CFR代理时逐帧验证画面相同，另存源PTS映射。不能靠删帧/插帧“修好”跟踪。
3. 读取已执行的逐镜回执，区分求解器失败、超时、基础设施错误与独立验证不通过，不从分母删除失败镜头。
4. 用既有二维观测做区域诊断，再用不同观测方法复验。开发中看过的素材/留出点不称盲测。

## 新观测：不依赖拟合模型

[tracking_image_observations.py](../../scripts/composite/tracking_image_observations.py)以中间帧为默认参考，直接匹配到每帧；不是逐帧链式累计位移。

```powershell
python -B scripts/composite/tracking_image_observations.py --video <视频> --outdir <新的空目录>
# 或显式指定 --reference-frame <1起始帧号> --max-points 1000 --fb-max 1
```

[源码/API 事实] 只按光流状态、正反向一致性和图像边界决定观测是否可用，未使用相机、H或残差删除测试对应。输出每帧尝试/接受数量及缺失观测；FB一致也不证明真实点身份，更不证明静态布景。可显式`--mode sequential`以同一参考种子向两边做相邻帧光流，失跟不复活；输出`observation_mode`才是方法依据，轨迹名保留历史前缀以保证同一种子分组一致。相邻帧模式可能累计漂移，不因可见帧更多就自动优于直接模式。默认1px是测量可用性设置，不是交付门。

观测工具JSON：`size:[W,H]`、`frame_range:[first,last]`、唯一字符串`tracks[].name`与`observations:[[source_frame,x_top,y_top],...]`；坐标为原分辨率、左上原点、未自动去畸变。外部观测也可按此结构导入，重复身份、重复/越界帧和非有限坐标应拒绝。源文件哈希和观测提取协议另存，不能只交没有来源的点表。

## 固定区域、固定身份的模型比较

[tracking_model_diagnostics.py](../../scripts/composite/tracking_model_diagnostics.py)读取观测与显式计划：

```json
{
  "reference_frame": 61,
  "regions": [{"id": "background_candidate", "roi": [0, 0, 1280, 720]}]
}
```

```powershell
python -B scripts/composite/tracking_model_diagnostics.py --observations <观测JSON> --plan <计划JSON> --outdir <新的空目录>
```

- [源码/API 事实] 在拟合前按轨迹身份SHA256稳定分为约3/4训练、1/4测试；身份跨帧和区域不改变。对每个声明区域分别比较identity、similarity、affine、homography，全部报告，不自动挑一个模型宣称生产通过。
- 只有训练点参与稳健拟合。全部原始测试对应评分，包括大残差；测试点不经H内点筛选。参考帧只是坐标规范，不计独立成功。
- 默认诊断设置：训练点≥12、测试点≥8、参考ROI中的测试凸包面积比≥0.08、中位≤2px、p95≤5px。输出每模型的实际评分数量、通过率、全部失败帧和`all_check_frames_passed`。这些是诊断默认值，不覆盖项目正式门；95%覆盖不可改写成逐帧全部通过。
- 网格扫描只是定位线索，不是静态语义掩膜。必须读原图检查角色、粒子、反光、重复纹理、出入画及真正的产品有效区域。不同ROI/观测集的通过率不能直接称同一任务提升。
- 区域是参考帧ROI；后续跟踪点出参考ROI并不自动删除。物理区域是否仍可见需另审。
- 一个H解释不好全画面，不足以判相机失败；全画面可能有三维视差或多个运动层。一个H解释好小区域，也不能外推整个画面、真实相机或产品高度。

## 路线与升级条件

| 观测支持 | 下一步 | 不能声称 |
|---|---|---|
| 静态参照全可见帧满足identity，语义复核同一布景 | 单帧透视匹配，固定相机；微动按实际观测补偿 | 视频恢复了深度/真实焦距 |
| 明确平面区域通过H与独立点复核 | 已知平面坐标的IPPE/PnP，或声明为二维层/角点钉合 | 平面贴合证明立体产品正确 |
| 纯旋转模型及固定中心有独立支持 | 条件tripod/方向求解，深度外部给定 | 旋转解恢复了相机平移与场景深度 |
| 非共面静态点有足够视差 | 常规SfM，另做独立3D观测检验 | 低拟合残差证明物理唯一性 |
| 点断裂、遮挡、前段突变或不同时空 | 明确分段、重锚、地图重定位；保留全部源帧映射 | 局部窗口代表整片恢复 |
| 新旧观测矛盾或只有开发留出通过 | 独立唯一点核验、静态掩膜、相机/非共面先验 | 删除坏测试点后结果更可靠 |

固定地图和条件相机见[平面诊断与固定地图重定位](planar-resection.md)；焦距/高度不确定性见[观测支持与相机敏感性](surface-support-and-sensitivity.md)。艺术微动/后期二维层若采用，须单独声明非物理恢复，不能悄悄替换三维产品验收。

## 受控播种与新观测求解

[源码/API 事实] `track_camera2.py --seed-budget balanced`按锚点均分全局`--max-tracks`，余数给前面的锚点；低预算可出现0配额，不保证每锚至少一点，且不跨锚借额。`0`仍代表不限额。缺点是低纹理锚点的配额可能闲置，不能推断必优于旧策略。默认`legacy`保留旧行为，仅作兼容对照，不代表严格预算。

`--solver-keyframes auto`显式启用求解器自动初始化；默认`legacy`保留既有初始化。`--solve-model tripod`只供有旋转模型证据的条件试验，默认仍为perspective；两种关键帧与运动模型的边界见[决策表](motion-tracking-decision-table.md)。

[tracking_observations_bridge.py](../../scripts/composite/tracking_observations_bridge.py)是独立的单遍诊断求解器，不接管默认自动搜索。它只导入固定训练身份，按声明ROI、最小轨迹覆盖和参考图像网格限额选点，缺失marker显式静音；测试身份完全不送入Blender。必须使用逐帧一致、帧数/尺寸相同的CFR代理；视频源哈希、代理逐帧证明和PTS映射由调用方保存。

```powershell
blender --background --threads 2 --python-exit-code 1 --python scripts/composite/tracking_observations_bridge.py -- --video <CFR代理> --observations <观测JSON> --outdir <新的空目录> --model perspective --focal-mm 35 --max-tracks 144 --min-coverage .8
```

每次仅fresh单遍求解，无自动重试/测试驱动清洗；外部进程必须限时，超时中间状态不可接受。输出为诊断相机、原始重建坐标及训练误差，不自动进行真实尺度、语义地面、3D留出点或产品顶部验收；导出工程仍需独立重开和投影检查。tripod模型不适合拿点云深度交付。

[tracking_geometry_validation.py](../../scripts/composite/tracking_geometry_validation.py)提供固定相机的排除身份检验：核对求解时观测SHA、训练/测试身份隔离和坐标范围；以显式`--fit-frames A,B`仅为测试点三角化，其他帧检查，不重估相机。视差<0.1°、负深度、缺相机或缺测试几何保留为失败；不按投影残差删点。两帧用于测试点建图，不计独立相机检查。该检查不代替外部点身份、静态语义、空间分层与产品高度证据。

```powershell
python -B scripts/composite/tracking_geometry_validation.py --solve <solve.json> --observations <观测JSON> --fit-frames 1,97 --out <新的检查.json>
```

源码验证与素材试验的边界分别登记，见开发决策D-039。
