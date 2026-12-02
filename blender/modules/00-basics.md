# Blender 通用基础与经验

> **本模块是Blender能力的基础层**。其他模块（`modules/20-composite.md` 的跟踪合成、
> `modules/10-production.md` 的资产生产编排）都站在它上面 —— 它们不重复写"Blender 怎么调"，
> 只写"在这个场景下怎么用"。
>
> **三层分工**（§5 有完整边界表）：
> `modules/00-basics.md`（Blender 本身）→ `modules/10-production.md` / `modules/20-composite.md`（某类活怎么干）
> → `pipelines`（按作品类型决定什么时候干、干到哪算过）

---

## 0. 先做这一件事：确认环境

先复用有效的本机档案，缺少或失效时按发现流程确认环境，不反复猜安装路径。档案与发现方法位于Skill根下的 `references/basics/`：

```
references/basics/environment.local.md     ← 这台机器上是什么（路径 / 版本 / 宿主 / MCP 状态）
references/basics/environment.md           ← 怎么找、该记什么、找不到怎么办（宿主无关，可发布）
```

```bash
# 档案里记的路径还在吗
test -e "<档案里的路径>" && "<档案里的路径>" --version
```

**路径有效 → 直接用，停止探索。** 这正是档案存在的意义。

**路径失效 / 档案不存在 → 按 `environment.md` §2 的顺序走**：

1. 读本地档案
2. 查**当前宿主**的 MCP / 集成配置（Blender 路径常被记在这里，因为要接 MCP 就得写它）
3. 查包管理器 / 安装器的登记（比遍历磁盘可靠）
4. **仍然找不到 → 停下来问用户**，不要遍历磁盘、不要继续猜

> **第 4 步是硬要求。** 这条本机实测失败过两次：六個"常见位置"全落空；
> 补记时又漏了同一父目录下的另外四个安装。**"常见位置"是探测者的视角，不是机器的事实。**
>
> 问的时候**给出你已经试过什么**，用户回一句就能解决。

**这个环境与宿主无关**：同一份 skill 在别的机器、用别的宿主软件（任何支持 MCP 或能执行命令的）
都应当可用。所有本机专属的值只在 `environment.local.md` 里 —— 那份**发布时排除**。

---

## 1. 无头调用：唯一可靠的写法

```powershell
& $bl --background <已有场景.blend> --python <脚本.py> -- <脚本的参数...>   # 打开已有工程
& $bl --background --python <脚本.py> -- <脚本的参数...>                   # 新建场景：**不传文件**
```

> 🔴 **永不默认加 `--factory-startup`。** 它的唯一作用就是**忽略用户的 `userpref.blend` 与 `startup.blend`**，
> 于是新建场景沿用 **Blender 出厂默认**（`BLENDER_EEVEE` / `AgX` / `cycles.device=CPU` /
> `samples=4096` / `length_unit=METERS` / `denoising_use_gpu=False` / `transparent_max_bounces=8` …），
> 而**这些值是写进 `.blend` 的** ⇒ 交付物本身就是错的，用户得逐个改。
>
> **用户的原话点破了这件事**："启动 blender 的时候直接调用用户的默认启动文件不就行了吗？
> 我自己打开 blender，blender 就是直接读我的启动文件呀。" —— **对的，而且更简单。**
> 实测（本机，不传文件、不传 `--factory-startup`）**11 项设置全部等于用户基线**，
> 一个键都不用事后改。**"事后审计 + apply"只是给"起手就起错了"打的补丁，不该是主机制。**
>
> **想要"空场景"也不必烧掉设置**：脚本里调 `bpy.ops.wm.read_homefile(use_empty=True)`
> —— 它读的是**用户的** home file 并清空物体，**设置仍然保留**（实测同样 11 项全中）。
> 而 `bpy.ops.wm.read_factory_settings()` 会连**偏好与设置一起**推回出厂，**不要用**。

**五条铁律**（违反会得到含糊的失败，不是明确报错）：

1. **`<场景.blend>` 必须在 `--` 之前。** 位置错了 Blender 会静默忽略它，然后你会在
   "为什么场景是空的"上耗半小时（签名：`EEVEE` + `AgX` + 出图极快）。
2. **不要剥掉用户偏好**（见上）。渲染耗时的差异不是唯一后果 —— **设置会被写进产物**。
3. 🔴 **产物里的设置不许是"意外"**，而保证方式按代价从低到高：
   ① **起手就对**（新建场景不传文件 / 用 `read_homefile(use_empty=True)`）—— **首选**；
   ② **验证**：`scripts/basics/audit_blender_settings.py --blend <产物> --keep "<刻意保留>"`，
      **枚举式**比对（488 个键），退出码 `0` 无硬差异 / `2` 有硬差异，**可当交付门**；
   ③ 仅对**既存文件 / 别人给的文件**才用 `--apply` 修。
   - ⚠️ 判据是"**用户基线**"，不是"Blender 出厂默认"。二者常常不同。
   - 🔴 **必须枚举，不能手挑键**：手挑版第一轮就漏了 `cycles.denoising_use_gpu` 与
     `cycles.transparent_max_bounces`，且**没抓到 `film_transparent` 变过**；
     枚举版一次翻出 21 条。**"还有没有别的差别"不能靠人肉回答。**
   - ⚠️ 枚举会撞上**不是设置的键**（会话 `session_uid` / 派生 `frame_float`、
     **插件 UI 状态** `NW*`、`jimeng_*`、**属性量化**如 `white_balance_temperature` 6500→6499.75）——
     按类别隔离、**照原样报告**、**绝不写进产物**。
   - 🔴🔴 **`--apply` 之前必须先判断"这个文件是什么角色"**：若它**不是**我们刚生成的产物，
     而是**用户正在编辑的工作文件**（判据：出现在 `recent-files.txt`、mtime 很近、
     体积异常大、含不该有的物体如产品/灯光/背景板），**先问，不要写**。
     实测事故：把一个 570 MB 的**合成工作文件**当成"纯跟踪交付件"，用启动文件基线 `--apply`，
     **把用户为透明合成设的 `film_transparent=True` 冲成了 `False`**。
     ⇒ 文件角色特有的值（透明背景、渲染区域、白平衡…）必须进 `--keep`，**不是在启动文件里找答案**。
4. **脚本参数走 `--` 之后**，用 `sys.argv` 里 `--` 的**下标**取，不要按位置硬数。
5. **中文路径**：设 `$env:PYTHONUTF8="1"`，否则子进程按 GBK 解码 stderr 会崩。

细节（退出码含义、stdout 解析、超时、多版本共存、设置审计）→ [`references/basics/headless-and-cli.md`](../references/basics/headless-and-cli.md)
本机实测值（可执行文件、偏好、启动文件、OCIO）记录在可选的 `references/basics/environment.local.md`；该文件不随仓库发布，缺少时按环境发现流程建立。

---

## 2. 经验库导航

**按你遇到的问题查**，不要通读：

| 现象 / 需求 | 看这里 |
|---|---|
| 无头跑不起来、参数没生效、路径不认、退出码看不懂 | [`references/basics/headless-and-cli.md`](../references/basics/headless-and-cli.md) |
| 渲染通道没出来 / EXR 里找不到层 / File Output 行为怪 | [`references/basics/render-and-passes.md`](../references/basics/render-and-passes.md) |
| 颜色不对、视变换、ACES、贴图色彩空间 | [`references/basics/color-management.md`](../references/basics/color-management.md) |
| 光照不像、World 结构、环境贴图强度 | [`references/basics/scene-light-compositing.md`](../references/basics/scene-light-compositing.md) |
| Alpha 不对、合成器接不上、边缘有黑边 | [`references/basics/scene-light-compositing.md`](../references/basics/scene-light-compositing.md) |
| 物体悬空/陷地、上方向判反、落地方式 | [`references/basics/placement-and-up-axis.md`](../references/basics/placement-and-up-axis.md) |
| 指标不敏感、门形同虚设、静默失败 | [`references/basics/meta-lessons.md`](../references/basics/meta-lessons.md) |

### 2.1 两条最贵的经验（先看这两条能省最多时间）

- **🔴 Cycles 没有 Shadow 通道。** 想要阴影 pass 得走别的路，不是"参数没调对"。
  → `render-and-passes.md`
- **🔴 上方向判定不要用"面积最大的平面"。** 这个启发式在真实模型上会判反，
  而判反的后果是产品整体翻转 —— 且**光照门会给 PASS**（它能证明"明暗对"，证明不了"朝向对"）。
  → `placement-and-up-axis.md`
- **M1–M8 八条元教训**适用范围**不限于 Blender**（原作者就写着"适用于任何用数字给产物做验收的工程"）。
  其中 **M8「同一个事实散落在多处必然漂移」** 是 `conventions/modules/20-production-projects.md` 把变更记录与决策点
  移出 skill 源码的直接理由。→ `meta-lessons.md`

### 2.2 结论强度：每条经验都标了来源

`[实测·本项目]` / `[实测·外部复核]` / `[源码/API 事实]` / `[通行方法]` / `[待验证建议]`。
**引用前看标签** —— 本模块 里存在被后续实验**证伪并撤回**的旧条目（正文保留了更正痕迹，
因为"曾经错过"本身是信息）。

---

## 3. 本模块 负责什么

- **环境事实**：路径、版本、MCP 有无、多版本共存、环境变量
- **调用约定**：无头命令行、参数传递、退出码、stdout/stderr 解析
- **通用操作**：场景与集合组织、对象变换与坐标系（Z-up）、材质与色彩管理、渲染与输出设置、
  合成器节点、辅助通道、常用 `bpy` 片段与版本差异
- **经验沉淀**：实测坑、被证伪的旧说法、跨领域的工程元教训

## 4. 本模块 不负责什么

| 不做 | 找谁 |
|---|---|
| 相机跟踪解算、世界尺度标定、产品落地合成、跟踪/位置/光照门 | `modules/20-composite.md` |
| 3D 资产的建模/UV/材质/绑定/动画/几何节点的**生产编排与路由** | `modules/10-production.md` |
| 什么时候做、做到哪算过、产物叫什么 | `pipelines`（管线层） |
| 文件放哪、命名与版本号、状态文档怎么写 | `conventions/modules/20-production-projects.md`（规约层） |

---

## 5. 与其他 skill 的边界（谁写什么）

**同一个事实只在一个地方写**（这是 M8 的教训）：

| 事实 | 唯一作者 |
|---|---|
| Blender 装在哪、什么版本、有无 MCP | **本模块** `references/basics/environment.md` |
| 无头命令行长什么样、参数怎么传 | **本模块** `references/basics/headless-and-cli.md` |
| 通用渲染/色彩/通道行为 | **本模块** `references/basics/*.md` |
| 相机跟踪的求解窗口、轨迹清理、误差门 | `blender/references/composite/*` |
| 某条产线里 Blender 出现在哪一关、产物落哪 | 对应的管线 skill |

**发现某条经验同时适合两层时**：通用部分放本模块，场景专属的放上层 skill 并**引用**本模块，
不要复制。

## 6. 其他 Blender skill 怎么用本模块

```text
modules/20-composite.md
  > Blender 调用约定与环境 → `modules/00-basics.md`（本模块 不重复）
```

上层 skill **只写一行指向本模块 的引用**，不复制正文。若发现上层在复制，按 M8 处理：改一处、全文搜副本。

---

## 7. 写入纪律

- 本模块 **只沉淀"Blender 本身"的知识**。任何"某条产线该怎么做"的内容属于上层，不进来。
- 每条经验必须带**结论强度标签**与**证据路径**（可复现）。拿不出证据的写 `[待验证建议]`。
- **被证伪的条目不删，标 ⛔ 并写清是被什么实验证伪的** —— 撤回痕迹本身就是防止重犯的信息。
- 经验从哪来：项目里实测出的 → 按开发仓库的候选经验清单的规矩，
  **升级成 skill 前要用户拍板**。

---

> **本模块 的变更记录与决策依据**不在正文里 —— 它们在开发工作区的项目 spec 中
> （`skill-变更记录.md` 记「改了什么」，`decisions.md` 记「为什么这么定」）。
> 所有 skill 都遵循这一条：**正文只写「现在是什么」，历史去项目 spec 查**。
