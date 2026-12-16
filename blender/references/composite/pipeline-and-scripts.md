# 跟踪、标定与合成命令示例

> 历史测试环境（参数仅供复现，非本机配置）：Blender 5.2.2 LTS + CYCLES + OptiX，
> 素材 `aigcVideoGenFile_ag2.mp4` 1920×1080 / 97 帧 / 24 fps）。
> 环境：Windows，Steam 版 Blender
> `<blender-executable>`，
> GPU NVIDIA RTX 5070 Ti（sm_120，**需 Blender ≥ 4.5**），Cycles 渲染 **90–131 s/帧**。

---

## 〇、调用约定

```powershell
# 正确：<blend> 在 `--` 之前，且**不加** --factory-startup
& $BL --background <file.blend> --python <script.py> -- <脚本参数>

# 也正确：脚本内部自己 open_mainfile
& $BL --background --python <script.py> -- <file.blend> <脚本参数>
```

- 由 Blender 打开工程时，工程路径放在 `--` 前；仅脚本自行 `open_mainfile` 时按其参数传入。核对 `bpy.data.filepath` 与目标身份，避免误渲默认立方体。
- 默认保留用户 `userpref.blend`、`startup.blend`。历史 `--factory-startup` 试验出现 `BLENDER_EEVEE` / `AgX` / `cycles.device=CPU` / `length_unit=METERS`，与约定 `CYCLES` / `ACES 1.3` / `GPU` / OPTIX / `CENTIMETERS` 不符。样本曾记录慢 6 倍，不可推广。
- 命令均为参数示例，先核实实际版本、授权范围、源工程和全新路径。`03_tests` 下的工具为历史项目外部依赖，不随本套件分发。缺失时不得把示例当作可执行路径或跳过相应检查。

**交付前的[设置审计](../../modules/00-basics.md)**：

```powershell
& $BL --background --python-exit-code 2 --python scripts\basics\audit_blender_settings.py -- `
    --blend <产物.blend> --keep "<刻意保留的键,逗号分隔>" --out <新报告.json>
# 默认为只读审计。仅获准修正时另加 --apply --output-blend <新副本.blend>。
# 必须核对报告、退出码及重开结果，不以基线采集替代交付验收。
```

---

## 一、跟踪步骤 相机跟踪

自动搜索与完整/局部范围按 [当前跟踪方法](tracking.md)；固定语料复跑按 [回归契约](tracking-regression.md)。下列单锚点命令是已知案例起点。

**主脚本**：`track_camera2.py` ＋ 收尾用的 `setup_solver_camera.py`
**流程**：**播种锚点按"内容覆盖全程"选，只朝一个方向跟踪**
（推进/推近 → 末帧 + 向后；拉远/后退 → 首帧 + 向前；摇移/环绕 → 按内容重合度）。
分五遍跑，每遍两轮解算 + 双重筛选
（相对误差阈值 `median × mult` + 绝对上限）。

>  **不是"看到最多标记的那一帧"**（2026-09-30 修正）：样本推进镜头首帧检出 **243** 个标记
> （末帧只有 114），从首帧正跟得 **3.0376 px FAIL**，从末帧反跟得 **0.2842 px PASS** ——
> "标记数最多"是错的代理指标；判据是**该帧可见的内容是否在全程都可见**。
>  多锚点也**不是"更保险"**：同一镜头 6 锚点双向反而 **3.23 px FAIL**。两种策略按判据**二选一**。

```powershell
& $BL --background `
  --python scripts\composite\track_camera2.py -- `
  --video <场景视频.mp4> --outdir <输出目录> --fps 24 `
  --seed-at last --seed-direction backward --max-tracks 200 `
  --detect-threshold 0.3 --detect-min-distance 40 `
  --min-coverage 0.98 --err-mult 2.0 --err-ceiling 30 `
  --focal-mode fixed --focal-mm 24
```

**门（跟踪门）**：按**逐帧**判，看**中位 / p95 / 最大 / 连续超限段 / 缺帧 / 有效可见帧范围**
（用 `per_frame_error.py`），**不是**一个全局"解算误差 ≤ 1 px"的数字。
本项目这条素材实测 **0.4572 px**（手工基准 0.413 px）。
 阈值与可见范围由**项目契约**定义；未达门的较好候选标 **REVIEW 不写 PASS**；
**缺相机帧是 FAIL/待补，不填 0**。
 **不要用相机步长当门**（SfM 尺度任意；纯旋转/静止零位移本就正确）。

**结构覆盖（跟踪门的配套项，交付前必做）**：跑 `diag_track_coverage.py` ——
逐帧误差低**不等于**画面被约束住。实测出现过 **0.2842 px ＋ 97/97 帧覆盖**，
而重建点云是**一张纯平面（残差＝主轴跨度的 1.0%）、背景零重建**。
必须报出**三主轴跨度 / 平面拟合残差占比 / 轨迹空间分布**，并写出**适用范围**。
想量化"对画面哪一块有效"就跑 `crosscheck_plane_homography.py`（独立单应分带交叉验证）。

**跟踪工程交付：约束相机路线**
1. `setup_solver_camera.py` 补 `CAMERA_SOLVER` 相机 —— `track_camera2.py` **不建相机**，
   不补的话打开工程时间轴上相机不动。
2. `orient_world_axis.py` 将已确认的承载面定向至 Z-up、z = 0。原始重建采用求解规范坐标系，本例近似初始相机坐标系
   （世界 −Z = 视线、+Y = 画面向上），所以"前后落在 Z 上"且没有水平面：
   实测承载面（箱盖）法向与世界 +Z 差 **54.6°**。不定向就交付，等于交付一个朝向不对的场景。
    **只旋转不定心也不够**：那样地面会落在 z ≈ −(相机起始高度)（本例 −2.53），
   而通用约定是"**世界 z=0 是地面**" —— 默认把承载面质心放到 (0,0,0)（`--origin-xy surface`）。
   附带好处：原点落在承载面上以后，标定步骤按比例缩放 `__TRACK_ROOT__` 时**地面留在 z = 0**。
    **判据是承载面法向，不是相机 up**（俯拍时相机 up 与铅垂线差 51°，会误报）。
    `bpy.ops.clip.set_axis` **不是 Set Floor**：只接受 X/Y，且要求恰好一条带 bundle 的轨迹被选中。
   定向的载体是父空物体 `__TRACK_ROOT__`（与 `align_world.py` 共用：朝向与位置在这、尺度在那）。
   ⇒ 定向之后，"相机 = 解算"的判据要写成 `cam.matrix_world == T @ recon.cameras[f].matrix`。
3. `scale_world.py` **把世界标定成公制** —— 反求的世界**默认无量纲**；
   不标定就等于假设"1 单位 = 1 米"，把 0.70 m 的箱盖当成 **3.0 m**，产品放上去只占画面宽 **5.8%**。
   做法：**一个已知真实长度 ↔ 一个量出来的单位长度**（像素点反投到承载面最可控）。
   实测 **3.14063408 单位 ↔ 0.70 m ⇒ s = 0.22288493**，产品占比 → **15.6%（首帧）/ 25.9%（末帧）**。
    前提是地面在 z=0（上一步已做）：**地面过原点 ⇒ 绕原点缩放不会把地面推走**。
    **标定≠构图**：承托物与产品的尺寸比是物理事实，标定后若产品仍太小，要换素材或改机位。
4. `check_tracked_blend.py` **只读验收**（解算 / 结构覆盖 / 交付形态 / 世界朝向与地面 /
   尺度标定 / 剪辑源），退出码非零即未过 —— 交给别人之前、以及收到别人的工程时都跑一次。

**注意**：
- **`--focal-mode fixed` 不是普适必需** —— 只对"焦距已知且几何较弱"更稳；
  焦距未知可用 `refine`；**真变焦**需时变 K 或分段
  （共享焦距 refine **不是**逐帧 `f(t)`）。
- **焦距未知时必须做敏感性对照**：跑 3–5 档固定焦距 ＋ 一档 `refine`，
  各档位移量级与方向一致才可交付，并报**俯仰不确定带**（实测 18→50 mm 只让俯仰漂 5°、位移漂 2%）。
- 锚点必须**夹在 clip 范围内**。
- 求解前先 `clear_solution` 并确认相机数为 0；求解失败**直接 FAIL**，
  不得读旧 `reconstruction` 当本次结果。
- **运动模型对照要一并比符号**（俯仰增量、重建平面法向相对视轴）：
  实测 Affine 落到**镜像分支**而像素误差完全正常。

---

## 二、标定步骤 世界对齐

**主脚本**：`align_world.py`

```powershell
& $BL --background --python-exit-code 2 <tracked.blend> `
  --python scripts\composite\align_world.py -- `
  --outdir <目录> --from-blend <已标定.blend> --ref-size 0.30 --tag v1
```

- **尺度**：用**轨迹比例**反解可靠（实测 **0.08393881**）；
  **全相似变换不可靠**（近直线轨迹退化，出现负尺度；残差 1.17 m vs 参考 0.14 m，cond 7.8e5）。
- **相机烘焙**：把解算相机烘到 `__SOLVED_CAM__`（父级 `__TRACK_ROOT__`，scale = 比例）。
- **验证**：参考立方体世界包围盒 [0.3,0.3,0.3] m、底面 0.0。
- 以上为烘焙路线。另一条 `CAMERA_SOLVER` 约束路线的 `animation_data` 可为 `None`，须逐帧检查世界矩阵，不得重复叠加两种驱动。

---

## 三、落地与光照步骤 产品摆放 + 光照

**主脚本**：`place_product.py`

```powershell
& $BL --background --python-exit-code 2 <原始工程.blend> `
  --python scripts\composite\place_product.py -- `
  --outdir <目录> --tag v3 --roots "Example_Product_Root.001" --ground-y 0.0
```

**脚本内已修的四处**：
1. up 轴改为 **shadow catcher 承接面投票**（不再用"面积最大的平面"）
2. `world_bbox` 改用**真实顶点**（不再用 `o.bound_box`）
3. 场景已有水平 catcher 时**不自建承接面**（`--force-ground` 可强制）
4. 位移 > 产品该轴尺寸 **20%** 时告警（`--max-shift-ratio` 超限即中止）

**三道门**（`check_position_gate.py` / `eval_shadow_gate.py` / `sync_scene_timing.py`）：

```powershell
# 位置门（必须与基准工程一致；先量目标再 open 基准）
& $BL --background --python-exit-code 2 <目标.blend> `
  --python scripts\composite\check_position_gate.py -- `
  --baseline <基准.blend> --report <报告.json> --tol 1e-4

# 时序只读核对；获准写入时另加 --out <新副本.blend>，有效帧率按 fps / fps_base 检查。
& $BL --background <目标.blend> --python-exit-code 2 `
  --python scripts\composite\sync_scene_timing.py -- --report <新报告.json>

# 仅限有对应外部脚本的旧项目：光照门（纯 Python）
python 03_tests\eval_shadow_gate.py `
  --render <产品RGBA渲染.png> --plate <同一帧的原始视频帧.png> `
  --outdir <目录> --tag v5

# 环境一致性
python 03_tests\eval_env_consistency.py `
  --render <产品RGBA渲染.png> --plate <原始视频帧.png> `
  --geometry <光照几何.json> --frame 13 --outdir <目录> --tag v1
```

>  `--plate` **必须是 ffmpeg 从 mp4 抽的原始帧**。用之前存的图当基准前，
> 要先逐像素比对确认（实测 `mean|Δ| = 0.000000`）。

---

## 四、输出步骤 渲染输出

### 4.1 合成器（透明 + 合成预览）

```powershell
& $BL --background --python-exit-code 2 <v4.blend> `
  --python scripts\composite\setup_compositor.py -- `
  --mode both --out <product_final.blend> --report <报告.json>
```

`both` 的连线：

```
Movie Clip -> Movie Distortion -> Scale ------------------+
                                                           +--> Alpha Over.001 --+--> Group Output
Render Layers.Image ---------------------------------------+                     +--> Viewer
Render Layers.Image -------------------------------------------------------------> File Output.002
```

→ File Output 出**透明序列帧**，Viewer/Group Output 出**合成预览**，用户原有的 `Alpha Over` 未拆。

### 4.2 辅助通道

```powershell
& $BL --background --python-exit-code 2 <product_final.blend> `
  --python scripts\composite\setup_passes.py -- `
  --out <product_passes.blend> --passdir <通道目录> `
  --passes "z,vector,normal,position,index,ao,crypto" `
  --report <报告.json> --test-render
```

产出 `passes_####.exr`（Z/MOTION/NORMAL/POSITION/OBJIDX/AO）+
`Cryptomatte_####.exr`（CryptoObject/Material 各 3 层）。
**体积成本见 `pitfalls.md` §6.3**（全开 ≈ 31 GB / 97 帧）。

### 4.3 单帧渲染（历史项目专用脚本，并非发布工具）

```powershell
& $BL --background --python-exit-code 2 <product_final.blend> `
  --python 03_tests\render_frame_toggle.py -- `
  --outdir <目录> --prefix vp --frames 13
```

`--hide <物体名>` 可临时隐藏物体做 A/B 对照；`--camera-invisible` 概念见
「独立阴影序列」（本 skill 尚未实现）。

### 4.4 完整序列导出

97 帧 × ~90–131 s ≈ **2.5–3.5 h**。本项目**尚未跑完整序列**（用户要求先不跑）。
导出前务必：
1. 跑 `check_consistency.py`，**文件级差异必须为 0**
2. 确认通道组合（决定几十 GB 磁盘）
3. 按 `fps / fps_base` 核对有效帧率和指定场景帧区间。

---

## 五、一致性校验（每次产出 .blend 后必跑）

```powershell
& $BL --background --python-exit-code 2 <blend> `
  --python scripts\composite\check_consistency.py -- `
  --spec 00_SPEC\02-用户常用渲染参数.json --json-out <报告.json>
```

按实际工程基线和授权差异表核实，未授权文件级差异必须为 0。`compute_device_type` 等环境项单列复核，不能由启动参数推断设备生效。

---

## 六、历史案例执行顺序（含未随套件分发的命令）

```
原始工程.blend
  ↓ place_product.py            （落地 + 光照匹配；up 轴投票）
  ↓ check_position_gate.py      ← 位置门（必须 PASS）
  ↓ sync_scene_timing.py        ← 时序门（fps / 帧范围对齐 clip）
  ↓ setup_compositor.py --mode both
  ↓ setup_passes.py             （可选：辅助通道）
  ↓ render_frame_toggle.py      （单帧验证 / 完整序列导出）
  ↓ eval_shadow_gate.py         ← 光照门
  ↓ eval_env_consistency.py     ← 环境一致性
  ↓ check_consistency.py        ← 参数一致性（未授权文件级差异 0）
```
