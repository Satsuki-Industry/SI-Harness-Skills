> **来源项目**：本文件正文抽自一个真实项目（目录名 `2026-09-23-ai-scene-blender-composite`）。
> 文中出现的路径**已相对化** —— 它们是**该项目内**的相对位置，不是本机绝对路径。
> 需要原始环境时，按 `environment.md` 的流程确认，不要照抄本文里的路径。

> 相关跟踪案例与方法见 `references/composite/pitfalls.md`；本文维护通用基础方法。历史行号不作为定位依据，样本环境与当前机器配置分别记录。

---

## 无头调用与运行环境

## 一、无头调用与运行环境

| # | 现象 | 根因 | 对策 |
|---|---|---|---|
| 1.1 | `bpy.ops.clip.detect_features` 报 `context is incorrect` | 跟踪算子要求 `CLIP_EDITOR` 上下文，无头模式没有 | 借一个 Area 改成 `CLIP_EDITOR`（`clip_context.py`），用完还原。**92 个 `clip.*` 算子在 4.5.2 / 5.0.0 / 5.2.2 上无差异** |
| 1.2 | `space.frame_current` 不存在 | 属性名不同 | 用 `space.clip_user.frame_current` |
| 1.3 | `bpy.data.screens.new()` 不存在 | 该 API 未实现 | 借用/改现有 Area 的 `Area.type`（无头下**可写**） |
| 1.4 | 单帧渲染 6 分钟 | ~~`--factory-startup` 重置**偏好** → Cycles 退回 CPU、**0 个设备**~~ **根因就是"剥掉了用户偏好"**：本机用户偏好是 `optix` + 2×RTX 5070 Ti ⇒ **不加 `--factory-startup` 即可**（实测 **6 min/帧 → 90–131 s/帧**）。只有确实需要剥掉偏好的干净会话里，才要显式 `addon_utils.enable("cycles")` + `compute_device_type='OPTIX'` + 启用非 CPU 设备 + `cycles.device='GPU'` |
| 1.13 🔴 | **交付件带着不是用户的设置**：`engine=BLENDER_EEVEE`、`view_transform=AgX`、`cycles.device=CPU`、`unit=CENTIMETERS→METERS`、`samples=4096`。用户打开后**要逐个改**；且双方环境不同 ⇒ **出问题无法复现、无法纠错** | 默认写法用了 `--factory-startup`（**忽略 `userpref.blend` 与 `startup.blend`**），新建场景于是沿用了 **Blender 出厂默认**，而不是**用户的启动文件**。⚠️ 这些值**是写进 `.blend` 的** ⇒ 交付物本身就是错的，不是"环境差异可以接受" | ① **默认不加 `--factory-startup`**；② 交付前跑 `scripts/basics/audit_blender_settings.py --blend <产物> --keep "<刻意保留>" [--apply]`，**退出码 2 = 有非刻意差异**；③ 刻意保留的键（如全片规格 `render.fps` / 分辨率 / 帧范围）必须显式列出并在项目文档写理由。⚠️ 判据是"**用户基线**"不是"出厂默认" |
| 1.14 ⚠️ | **同一签名有两个不同病因**：`engine=EEVEE` + `view_transform=AgX` + 出图极快 | ① `1.12`：`<blend>` 放在 `--` 之后，**根本没打开场景**；② `1.13`：用 `--factory-startup` 新建场景，**沿用出厂默认** | 看到这组签名**两个都要查**：先断言 `bpy.data.filepath` 非空（排除 ①），再跑设置审计（排除 ②） |
| 1.5 | 动作作用在**旧场景**上 / 试渲崩溃 / 存盘损坏 | `bpy.ops.wm.open_mainfile`、`read_factory_settings` 会**摧毁**旧 Scene 对象 | 重开后**重新取全部引用**（`sc`/`cg`/`rl`/`vl`/depsgraph）。**本项目重复犯过 2 次** |
| 1.6 | 改完物体后测量值不对 | 旧 depsgraph 给出过期的 evaluated mesh | 改完调 `view_layer.update()` 并**重新取** `evaluated_depsgraph_get()` |
| 1.7 | `UnicodeEncodeError: 'gbk' codec` | Windows 控制台编码 | 日志用 ASCII 标记（`[OK]`/`[NG]`），或设 `PYTHONIOENCODING=utf-8` |
| 1.8 | PowerShell 里 `--python-expr` 引号被吃 | shell 转义 | **写成 .py 文件**再 `--python` |
| 1.9 | 参数解析错位 | 传了空字符串参数（如 `--grid ""`） | 解析时**跳过空 argv 元素** |
| 1.10 | 两个 File Output 节点同名 → **互相覆盖** | 多节点用了同一 `file_name` | 每个节点**必须**不同名；脚本加**重名断言**（实测：两个都叫 `PASSES_A`，磁盘上只剩一个，**而渲染照样报告成功**） |
| 1.11 | 重定向输出目录时把通道节点的名字也覆盖了 | 批量设 `file_name = prefix` | 主图节点用 prefix，`__PASS_*` 节点**加前缀但保留原名** |
| 1.12 | **`<blend>` 放在 `--` 之后，静默渲染默认立方体** | Blender 把 `--` 之后全当脚本参数，**不打开场景** | `<blend>` 必须在 `--` **之前**；脚本断言 `bpy.data.filepath` 非空 + 引擎是 CYCLES。实测症状：EEVEE / AgX / **1.9 秒出图**、**零报错** |

---

## 二、相机跟踪与解算（阶段 ⑦⑧）


---

> 相关跟踪案例与方法见 `references/composite/pitfalls.md`；本文维护通用基础方法。历史行号不作为定位依据，样本环境与当前机器配置分别记录。

---

## 命令行与路径

## 八、命令行与路径

| # | 坑 | 症状 | 对策 |
|---|---|---|---|
| 8.1 | **`<blend>` 写在 `--` 之后** | 静默渲染 factory 默认立方体（EEVEE/AgX/1.9s），**零报错** | `<blend>` 在 `--` **之前**；加强断言 |
| 8.2 | `Select-Object -First N` 截断管道 | 上游进程被杀，**exit code 1** | 别把非零退码当命令失败；要看真错误就用 `Out-File` 存全量日志 |
| 8.3 | 空参数 `--grid ""` | 参数错位 | 跳过空 argv 元素 |

---

## 九、跟踪求解（627 帧手机手持案例，2026-09-24）
