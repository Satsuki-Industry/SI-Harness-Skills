### 2. 世界尺度标定（标定步骤）— `scripts/composite/align_world.py`

```powershell
& $BL --background <tracked.blend> `
  --python scripts\composite\align_world.py -- `
  --outdir <目录> --from-blend <已标定.blend> --ref-size 0.30 --tag v1
```

**关键点**（⚠️ 每条都注明适用范围：**本素材的对照实验 ≠ 所有素材的必需做法**）

- 解算输出在**求解规范坐标系**里（**尺度任意**；原点是初始化约定，
  **不等于素材首帧**——手选 `keyframe_a/b` 后原点随之改变）：
  实测自动解算的位移是用户手工标定场景的 **11.9 倍**。
- **尺度用轨迹比例反解**（实测 **0.08393881**）；
  **全相似变换在本例不可靠**（近直线相机中心导致旋转约束退化，出现负尺度；
  残差 **1.17 m** vs 参考 0.14 m，cond **7.8e5**）。
  ⚠️ 这**不能泛化**成"Sim(3) 永远不可靠"——**地标分布良好时它才是正解**。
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

⚠️ `--plate` **必须是 ffmpeg 从 mp4 抽的原始帧**。用之前存的图当基准前，
要先逐像素比对确认（实测 `mean|Δ| = 0.000000`）。

### 4. 产品落地 + 光照匹配（落地与光照步骤）— `scripts/composite/place_product.py`

```powershell
& $BL --background <原始工程.blend> `
  --python scripts\composite\place_product.py -- `
  --outdir <目录> --tag v3 --roots "Example_Product_Root.001" --ground-y 0.0
```

**落地：六种做法只有一种可靠**（结论强度：对照实验）

| 做法 | 结果 |
|---|---|
| ① 改每个网格的 `location` | ❌ 被父级缩放(0.001) × `matrix_parent_inverse`(1000) 抵消 |
| ② 改每个网格的 `matrix_world` | ❌ 部分物体生效，底部只走到 −0.0141 |
| ③ 手工设 `parent` + `matrix_parent_inverse` | ❌ 某物体变换完全不传导 |
| ④ `bpy.ops.object.parent_set(keep_transform=True)` | ❌ 后台模式下**静默无效** |
| ⑤ 直接平移网格顶点 | ⚠️ 能精确落地，但**破坏内部层级**，混合变体后错位 |
| ⑥ **移动控制根物体的 `location`** ✅ | ✅ 精确、干净、不破坏层级 |

**脚本内已修的四处**（结论强度：对照实验）

1. up 轴改为 **shadow catcher 承接面投票**（不再用"面积最大的平面"）。
   实测 `votes = {Y:1, Z:2}` → **Z** ✅（旧判据选中竖直背板 `Plane.001`，3.99 m²）。
2. `world_bbox` 改用**真实顶点**（不再用 `o.bound_box`）。
3. 场景已有水平 catcher 时**不自建承接面**（`--force-ground` 可强制）——
   自建 8×8m 面与用户桌面共面 z-fighting，实测接触阴影**弱 10.6%**。
4. 位移 > 产品该轴尺寸 **20%** 时告警（`--max-shift-ratio` 超限即中止）——
   实测曾出现位移达产品尺寸的 **142%** 却零提示（就是方向判错了）。

**光照匹配关键点**

- 用户场景**一个灯物体都没有**："灯光" 是同名 MESH（Emission 强度 50，`visible_camera=False`）；
  照明几乎全部来自那根自发光灯管（World 环境贴图对阴影光线是黑的 → NEE 被清零）。
- 因此默认**World 驱动为主、实体灯为辅**。
- `Background.Strength = 30` 是**用户原本的值**，"亮度偏高"是有意的。**不要改。**
- **不要往已连线的插槽写 `default_value`**：`World.Background.Color` 被环境贴图连线，
  写了是空改，且污染工程文件。**先查 `is_linked`**。

### 5. 位置门（🔴 不可省）— `scripts/composite/check_position_gate.py`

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

### 6. 色彩空间统一 — `scripts/composite/fix_colorspace.py`

| 设置 | 位置 | 目标值 | 曾犯的错 |
|---|---|---|---|
| 视频加载色彩空间 | `clip.colorspace_settings.name` | `ACES 1.3 sRGB` | ❌ 擅自改 `sRGB` |
| 渲染视图变换 | `scene.view_settings.view_transform` | `ACES 1.3` | ❌ 擅自改 `Standard` |

两者是**独立设置**，**作用不同**：一个解释输入的编码，一个把场景线性结果映射到显示。
⚠️ **不要要求两者字符串相同**，也不要把某个项目的 ACES 偏好当成所有素材的规则。
正确做法是**遵守项目的 OCIO 契约**：正确标记输入编码 + 使用项目规定的 view transform。
下表 `ACES 1.3` 是**本项目契约**的取值（案例），不是通用要求。

### 7. 时序对齐（时序步骤）— `scripts/composite/sync_scene_timing.py`

```powershell
& $BL --background <目标.blend> `
  --python scripts\composite\sync_scene_timing.py -- --out <目标_v4.blend> --report <报告.json>
```

用户原始工程实测 `scene.render.fps = 60`、`frame_start/end = 73/97`，而 clip 是 **97 帧 @ 24 fps**：

| 项 | 后果 |
|---|---|
| fps 60 vs 24 | Camera Solver 按**帧号**取数据所以相机位置对得上，但按 60 fps 出片**动作快 2.5 倍** |
| 帧范围 73–97 | 按场景范围导出**只出 25 帧** |

**纪律**：`fps` **不是跨项目偏好**，而是"必须等于源素材 clip 的 fps"的**逐项目不变量**。
对齐后还要验证**跟踪仍生效**（实测 f1→f97 相机位移 **0.14454 m**）。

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

**Alpha 透明的四层根因（必须同时满足）**

| # | 根因 | 表现 | 对策 |
|---|---|---|---|
| 1 | 合成器 `Alpha Over` 把视频当 Background | alpha 全 255 | `Render Layers.Image` **直连** `Group Output` / `File Output` |
| 2 | 产品实际写在 **`File Output` 节点自己的 `directory`**，不是 `render.filepath` | 看错文件 | 认节点的 `directory` + `file_name` |
| 3 | **透明背景查四件事，别先怪引擎** | 引擎能力 / `film_transparent` / RGBA 格式 / **合成器连线** | ⚠️ 旧说法"只有 CYCLES 出透明 alpha"**已被实测证伪**：本机 5.2.2 **EEVEE + `film_transparent` + RGBA PNG，零 alpha 像素占 78.9%**。本项目用 CYCLES 的理由是 **shadow catcher / 材质 / 通道需求** |
| 4 | `--factory-startup` → CPU / 0 设备 | 6 min/帧 | 显式配 OPTIX GPU |

实测修完后：**90.07% 透明、128.8 s/帧**。
**无效的尝试（别浪费时间）**：`save_as_render=False`、`scene.use_nodes=False`、
删除 node group、改 World、换引擎、改位深 —— 对 alpha **全部无效**。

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
（旧说法"只能 EXR multilayer"**已被实测证伪**，见硬规则 8）；
一个节点 = 一个文件（多层即多通道）；两个节点**最终输出路径**碰撞才会**互相覆盖**；
`socket_type` 决定层里几个通道（**没有 `VALUE`**）；`file_slots` 在 5.2 叫 **`file_output_items`**。

🔴 **Cycles 没有 Shadow 通道**（`use_pass_shadow` 不产生插座）。
**接触阴影本来就在主 RGBA 的 alpha 里**。要单独调阴影浓度：
**A（零额外渲染）** 从 alpha 拆（轮廓内 alpha=1 是产品本体，轮廓外用遮罩扣掉）；
**B（额外一趟渲染）** 产品网格 `visible_camera=False`（保留 `visible_shadow=True`）→ 渲出
**连产品底下都有**的纯阴影图，代价是序列帧时间翻倍。

### 10. 序列帧导出（输出步骤 之 4）— `scripts/composite/export_alpha.py` / `scripts/composite/export_solid_bg.py`

97 帧 × ~90–131 s ≈ **2.5–3.5 h**。导出前务必：

1. 跑 `scripts/composite/check_consistency.py`，**文件级差异必须为 0**。
2. 确认通道组合（决定几十 GB 磁盘）。
3. 确认 `scene.render.fps` 与帧范围已对齐 clip。

**两条导出路径**

- `export_alpha.py`（首选）：`Film Output` 节点的 `directory`/`file_name` 指向 outdir，
  确保 `film_transparent=True`，渲染指定帧。实测第 13 帧透明占比 **91.7%**、alpha 范围 [0, 255]。
- `export_solid_bg.py`（兜底）：输出**纯色背景**（默认饱和绿）在后期抠像键出 ——
  不依赖任何 alpha/透明行为，行为完全可预期；产品是深色/金属时尤其稳。
  仅当透明背景确实拿不到时启用（本素材最后由 `setup_compositor.py` 的接线修好了）。

### 11. 一致性校验（每次产出 .blend 后必跑）— `scripts/composite/check_consistency.py`

```powershell
& $BL --background <blend> `
  --python scripts\composite\check_consistency.py -- `
  --spec 00_SPEC\02-用户常用渲染参数.json --json-out <报告.json>
```

> ⚠️ 用户常用渲染参数文件的位置：`00_SPEC/02-用户常用渲染参数.json`（「project-conventions」 v1.5 起）。（历史名称；当前入口与方法按六入口路由。）
> **迁移前它在 `00_docs/`** —— 老项目未迁移时按 `00_docs/` 找，迁移后按 `00_SPEC/` 找。

做 **42 项**比对，区分两类：**文件级差异必须为 0**（否则说明"另搞了一套设置"）；
`compute_device_type` 属**环境级差异**（`--factory-startup` 所致，渲染脚本会显式配 GPU，不影响产物）。
实测 `product_final.blend`：**文件级差异 0 处**，结论 CONSISTENT。

### 复现顺序（一条链）

```
原始工程.blend
  ↓ place_product.py            （落地 + 光照匹配；up 轴投票）
  ↓ check_position_gate.py      ← 位置门（必须 PASS）
  ↓ sync_scene_timing.py        ← 时序门（fps / 帧范围对齐 clip）
  ↓ setup_compositor.py --mode both
  ↓ setup_passes.py             （可选：辅助通道）
  ↓ export_alpha.py             （单帧验证 / 完整序列导出）
  ↓ 光照门 / 环境一致性          （见 references/composite/gates-and-metrics.md）
  ↓ check_consistency.py        ← 参数一致性（文件级差异 0）
```

---
