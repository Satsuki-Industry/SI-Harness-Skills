### 2. 世界尺度标定（标定步骤）— `scripts/composite/align_world.py`

```powershell
& $BL --background <tracked.blend> `
  --python scripts\composite\align_world.py -- `
  --outdir <目录> --from-blend <已标定.blend> --ref-size 0.30 --tag v1
```

**关键点**（ 每条都注明适用范围：**本素材的对照实验 ≠ 所有素材的必需做法**）

- 解算输出在**求解规范坐标系**里（**尺度任意**；原点是初始化约定，
  **不等于素材首帧**——手选 `keyframe_a/b` 后原点随之改变）：
  实测自动解算的位移是用户手工标定场景的 **11.9 倍**。
- **尺度用轨迹比例反解**（实测 **0.08393881**）；
  **全相似变换在本例不可靠**（近直线相机中心导致旋转约束退化，出现负尺度；
  残差 **1.17 m** vs 参考 0.14 m，cond **7.8e5**）。
   这**不能泛化**成"Sim(3) 永远不可靠"——**地标分布良好时它才是正解**。
  两种都跑，**看残差与条件数再决定**。
- **相机烘焙**：把解算相机烘到 `__SOLVED_CAM__`（父级 `__TRACK_ROOT__`，scale = 比例）。
  本脚本**不走 Blender 的 `camera_solver` 约束**：`clip.solve_camera()` 不会把
  `tracking_object.scale` 应用到重建矩阵，`setup_tracking_scene()` 建的相机位置是默认的
  (7.36, −6.93, 4.96)、与解算无关。
- **对齐门证据**：尺度反解比例稳定 + 参考物体贴地。
  实测参考立方体世界包围盒 **[0.3, 0.3, 0.3] m**、底面 **0.0**。
- 验证（两步，`03_tests` 里那两个外部脚本的入库版本）：
  `scripts/composite/render_align_check.py` 把参考物体渲成透明背景序列帧 →
  `scripts/composite/composite_check.py` 用 PIL 逐像素 Alpha Over 出可判读的验证图
  （**不接合成器、不接视频源**：后台模式下 Blender 读 mp4 像素不可靠）。

### 3. 光照契约测量（落地与光照步骤 之 1）— `scripts/composite/measure_lighting.py`

```powershell
python scripts\composite\measure_lighting.py --plate <视频帧图> --outdir <目录> --tag v1
```

从视频帧测**可测部分**：亮度分布（p5/p50/p95）、白平衡估计（灰世界）、
最亮区域位置（主光方位线索）、对比度/光比、品牌色/主色调。
**不做**：不生成 HDRI、不自动摆灯。

 `--plate` **必须是 ffmpeg 从 mp4 抽的原始帧**。用之前存的图当基准前，
要先逐像素比对确认（实测 `mean|Δ| = 0.000000`）。

### 4. 产品落地 + 光照匹配（落地与光照步骤）— `scripts/composite/place_product.py`

```powershell
& $BL --background <原始工程.blend> `
  --python scripts\composite\place_product.py -- `
  --outdir <目录> --tag v3 --roots "Example_Product_Root.001" --ground-y 0.0
```

**落地方法对照**：以下六项结果仅适用于本例的控制根和父级结构。

| 做法 | 结果 |
|---|---|
| ① 改每个网格的 `location` |  被父级缩放(0.001) × `matrix_parent_inverse`(1000) 抵消 |
| ② 改每个网格的 `matrix_world` |  部分物体生效，底部只走到 −0.0141 |
| ③ 手工设 `parent` + `matrix_parent_inverse` |  某物体变换完全不传导 |
| ④ `bpy.ops.object.parent_set(keep_transform=True)` |  后台模式下**静默无效** |
| ⑤ 直接平移网格顶点 |  能精确落地，但**破坏内部层级**，混合变体后错位 |
| ⑥ **移动控制根物体的 `location`**  |  精确、干净、不破坏层级 |

**脚本内已修的四处**（结论强度：对照实验）

1. up 轴改为 **shadow catcher 承接面投票**（不再用"面积最大的平面"）。
   实测 `votes = {Y:1, Z:2}` → **Z** （旧判据选中竖直背板 `Plane.001`，3.99 m²）。
2. `world_bbox` 改用**真实顶点**（不再用 `o.bound_box`）。
3. 场景已有水平 catcher 时**不自建承接面**（`--force-ground` 可强制）——
   自建 8×8m 面与用户桌面共面 z-fighting，实测接触阴影**弱 10.6%**。
4. 位移 > 产品该轴尺寸 **20%** 时告警（`--max-shift-ratio` 超限即中止）——
   实测曾出现位移达产品尺寸的 **142%** 却零提示（就是方向判错了）。

**光照匹配关键点**

- 先区分灯物体、自发光网格及 World 的直接与间接贡献。样本无灯物体，同名 MESH 的 Emission 强度为 50，`visible_camera=False`；阴影光线路径上的 World 为黑色，主要照明来自自发光灯管。不能据此默认由 World 主导。
- 样本 `Background.Strength = 30` 为已确认原值，不得擅改。写入前检查 `is_linked`；`World.Background.Color` 已连接时不得修改无效的 `default_value`。

### 5. 位置门（ 不可省）— `scripts/composite/check_position_gate.py`

```powershell
& $BL --background <目标.blend> `
  --python scripts\composite\check_position_gate.py -- `
  --baseline <基准.blend> --report <报告.json> --tol 1e-4
```

目标工程 vs **基准工程**，逐物体比世界包围盒三轴 + 顶点数。

**必须双向验证**（结论强度：对照实验）

| 对照 | 目标 | 结果 |
|---|---|---|
| 负对照（必须拦） | 已知偏 9.174 cm 的旧工程 | **FAIL (3/4)** —— 抓出 16 个零件 Y 偏移 **0.091740**，并报出多出的物体 |
| 正对照（必须放） | 修复后工程 | **PASS (7/7)** —— 最大残留 **9e-6 m** |

**实现要点**：**必须先量目标、再 `open_mainfile` 基准**（打开会摧毁当前场景）；
产品族通过**带子物体的 EMPTY（控制根）及全部后代**确定，**不能靠名字前缀猜**；
容差默认 **1e-4 m**；有意移动的物体走 `--allow-move` 白名单。

### 6. 输入色彩与显示变换 — `scripts/composite/fix_colorspace.py`

先核对[色彩管理](../basics/color-management.md)、素材编码和共享引用。输入解释与显示变换分别授权，不采用历史工程的 ACES 值作为缺省值。以下读操作只列出当前值与请求，不验证动态 OCIO 枚举：

```powershell
& $BL --background <源.blend> --python-exit-code 2 --python scripts/composite/fix_colorspace.py -- --dry
```

- 输入：用 `--clip <准确名>` 或 `--image <准确名>` 配合 `--video-colorspace <已核实编码>`。可重复指定同编码目标；Image 只接受影片和序列。不得默认批量改写素材或将线性 EXR 当作普通视频。
- 显示：仅授权修改当前场景显示时指定 `--view-transform <已确认值>`。未指定的输入及显示设置须保留。
- 写入：在独立后台进程打开已保存且无未保存修改的工程，去掉 `--dry`，同时指定目标参数、`--apply --save <新副本.blend>`。目标父目录须已存在，且支持同目录硬链接。选择不明、链接素材、拒写、回读差异或重开失败均不发布。结果仍须视觉复核。

### 7. 时序对齐 — `scripts/composite/sync_scene_timing.py`

```powershell
& $BL --background <源.blend> --python-exit-code 2 --python scripts/composite/sync_scene_timing.py -- --report <新报告.json>
```

1. 默认只核对，不修改工程。优先使用相机解算约束绑定的素材；要求活动素材时必须有 `scene.active_clip`。无有效约束时仅使用已指定的活动素材或唯一素材，多义时停止。
2. 按 `fps / fps_base` 核对有效帧率。`--fps` 不得改变已知素材速度。默认按素材起始帧和时长计算；`--start` 与 `--end` 为场景帧闭区间，不得越界。缺素材时，明确给出帧率和结束帧只能核对场景目标，不能证明已对齐素材。
3. 确认获准调整时序和渲染规格后，在独占、干净的后台进程追加 `--out <新副本.blend>`。本合成路线检查 CYCLES、素材分辨率、100% 比例及方形像素。输出须支持同目录硬链接，重开通过才发布；报告与工程不得覆盖旧版本。
4. 失败或非零退出时停止。时序检查不认证跟踪，`tracking_verified=false`；定机、纯旋转和有平移的镜头分别按实际约束验证，不以首尾平移作为共同通过条件。

### 8. 合成器输出（输出步骤）— `scripts/composite/setup_compositor.py`

```powershell
& $BL --background <v4.blend> `
  --python scripts\composite\setup_compositor.py -- `
  --mode both --out <product_final.blend> --report <报告.json>
```

三模式（`transparent` / `composite` / `both`），**幂等，保存后会重新打开验证**。`both` 的连线：

```
Movie Clip -> Movie Distortion -> Scale ------------------+
                                                           +--> Alpha Over.001 --+--> Group Output
Render Layers.Image ---------------------------------------+                     +--> Viewer
Render Layers.Image -------------------------------------------------------------> File Output.002
```

→ File Output 出**透明序列帧**，Viewer/Group Output 出**合成预览**，用户原有的 `Alpha Over` 未拆。

**透明输出异常的排查顺序**

1. 区分透明交付、叠底预览及不透明成片。`Alpha Over` 叠加不透明视频时，预览 alpha 全 255 可以是预期结果。核实活动节点树、实际分支及写入路径，不得直接重接用户工程。
2. 核对引擎能力、`film_transparent`、RGBA 格式与合成器连线。该案例由 `Render Layers.Image` 直连透明输出。实际路径取自 `File Output` 的 `directory` 和 `file_name`，不一定使用 `render.filepath`。
3. 已撤回“四项必须同时满足”和“相关尝试全部无效”的旧结论。Blender 5.2.2 的 EEVEE 反例中，RGBA PNG 的零 alpha 像素占 78.9%。本路线选用 CYCLES 源于阴影、材质与通道要求。
4. 样本调整后透明占比 90.07%、128.8 s/帧。`--factory-startup` 下 CPU / 0 设备、6 min/帧与 OPTIX GPU 对照属于性能证据，不能解释透明度。`save_as_render=False`、`scene.use_nodes=False`、删除节点组、改 World、引擎或位深在该例未解决问题，不能推广。现行方法见[透明输出规则](../basics/scene-light-compositing.md)。

### 9. 辅助通道（可选）— `scripts/composite/setup_passes.py`

```powershell
& $BL --background <product_final.blend> `
  --python scripts\composite\setup_passes.py -- `
  --out <product_passes.blend> --passdir <通道目录> `
  --passes "z,vector,normal,position,index,ao,crypto" `
  --report <报告.json> --test-render
```

产出 `passes_####.exr`（Z/MOTION/NORMAL/POSITION/OBJIDX/AO）+
`Cryptomatte_####.exr`（CryptoObject/Material 各 3 层）。**体积成本见 `references/composite/pitfalls.md` §6.3**
（全开 ≈ 31 GB / 97 帧；`z,vector` 只 ~3.2 GB）。

Blender 5.2 的 File Output 规则（已实测；**其中一条被后续更小的实验更正**，详见 `references/composite/pitfalls.md` §6.1）：
新建的 `CompositorNodeOutputFile` **默认是 `media_type='MULTI_LAYER_IMAGE'`**，
直接设 PNG 会报错；**先设 `media_type='IMAGE'` 再设 `file_format='PNG'` 即可**
（旧说法"只能 EXR multilayer"**已被实测证伪**，见交付检查第 8 项）；
一个节点 = 一个文件（多层即多通道）；两个节点**最终输出路径**碰撞才会**互相覆盖**；
`socket_type` 决定层里几个通道（**没有 `VALUE`**）；`file_slots` 在 5.2 叫 **`file_output_items`**。

在本例中 `use_pass_shadow` 不产生 `Shadow` 插座，主图 RGBA 的 alpha 含接触阴影。先量实际编码，再选择方法：

- 仅需轮廓外阴影时，可用产品遮罩排除轮廓内 alpha=1 区域。彩色间接光和专用通道需另行验证。
- 若需产品下方的独立阴影，可评估额外渲染：产品网格 `visible_camera=False`、`visible_shadow=True`。该方案未实测，需另核预算和授权。

### 10. 序列帧导出（输出步骤 之 4）— `scripts/composite/export_alpha.py` / `scripts/composite/export_solid_bg.py`

97 帧 × ~90–131 s ≈ **2.5–3.5 h**。导出前务必：

1. 用 `scripts/composite/check_consistency.py` 对照项目规格，未获授权的文件级差异必须为 0。
2. 确认通道组合（决定几十 GB 磁盘）。
3. 核对 `fps / fps_base` 与批准的帧区间；确认文件路径不冲突。

**两条导出路径**

- `export_alpha.py`（首选）：`File Output` 节点的 `directory`/`file_name` 指向 outdir，
  确保 `film_transparent=True`，渲染指定帧。实测第 13 帧透明占比 **91.7%**、alpha 范围 [0, 255]。
- `export_solid_bg.py`：透明路径不可用且获准改走抠像时，可用纯色背景（默认饱和绿）。先试帧核查边缘与反射污染；本样本由 `setup_compositor.py` 修正连线，未依赖此备选方案。

### 11. 一致性校验（每次产出 .blend 后必跑）— `scripts/composite/check_consistency.py`

```powershell
& $BL --background <blend> `
  --python scripts\composite\check_consistency.py -- `
  --spec 00_SPEC\02-用户常用渲染参数.json --json-out <报告.json>
```

上述路径来自历史规约「project-conventions」v1.5，旧布局也可能使用 `00_docs/`。仅在文件存在且适用时使用。新项目按实际规格与[制作工程规约](../../../conventions/modules/20-production-projects.md)定位，不另建共同规格副本。

历史 `product_final.blend` 的 42 项检查为 CONSISTENT、文件级差异 0 处。环境级 `compute_device_type` 另行核实。该结果不能替代[用户基线及新副本审计](../../modules/00-basics.md)。

### 复现顺序（示例）

```
原始工程.blend
  ↓ place_product.py            （落地 + 光照匹配；up 轴投票）
  ↓ check_position_gate.py      ← 位置门（必须 PASS）
  ↓ sync_scene_timing.py        ← 时序门（fps / 帧范围对齐 clip）
  ↓ setup_compositor.py --mode both
  ↓ setup_passes.py             （可选：辅助通道）
  ↓ export_alpha.py             （单帧验证 / 完整序列导出）
  ↓ 光照门 / 环境一致性          （见 references/composite/gates-and-metrics.md）
  ↓ check_consistency.py        ← 参数一致性（未授权文件级差异 0）
```

---
