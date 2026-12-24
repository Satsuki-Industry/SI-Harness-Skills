# Blender 基础操作规约

适用于 Blender 环境确认、无头调用、设置核对及通用故障诊断。[资产制作](10-production.md)与[跟踪合成](20-composite.md)仅补充各自的专业要求。

只交图也须按[复用验收](../references/production/workshop/handoff.md)保留可编辑制作源，不授权外发或诊断写入。

## 0. 环境确认

1. 核对 `references/basics/environment.local.md` 中的路径、版本、宿主与 MCP 状态。路径和版本有效时，直接使用已确认的程序。
2. 本机档案缺失或失效时，按[环境发现方法](../references/basics/environment.md)第 2 节依次核查当前宿主的集成配置、包管理器及安装器登记信息。
3. 仍无法定位时，应说明已检查的位置并请用户提供路径。不得遍历磁盘或根据常见安装位置推断版本。
4. 本机路径、偏好、启动文件及 OCIO 参数仅记入本机档案，不随公共资源发布。

## 1. 无头调用

```powershell
& $bl --background <已有场景.blend> --python <脚本.py> -- <脚本参数>
& $bl --background --python <脚本.py> -- <脚本参数>
```

### 1.1 启动与参数

- 打开既有场景时，工程路径须置于 `--` 之前。路径位置错误可能导致实际载入的场景与目标不符，应先核对场景身份。
- 新建场景时不传工程文件，默认沿用用户的 `userpref.blend` 与 `startup.blend`。不得默认使用 `--factory-startup`。需保留启动设置并新建空场景时，可调用 `bpy.ops.wm.read_homefile(use_empty=True)`；不得以 `bpy.ops.wm.read_factory_settings()` 替代。上述初始化不适用于未保存的用户工程。
- 脚本参数置于 `--` 之后，按 `sys.argv` 中分隔符的位置解析。涉及中文路径时，设置 `$env:PYTHONUTF8="1"`，按 UTF-8 解析子进程输出。

### 1.2 设置审计与写入限制

1. **确认基线**：以用户启动设置及项目明确要求为准，不以出厂默认值替代。新场景优先在启动时继承正确设置。
2. **确认文件用途**：检查近期打开记录、修改时间、文件大小及场景对象。存在用户正在编辑的可能，或无法确认工程用途时，须先向用户核实，不得写入。
3. **保留专用设置**：将透明合成的 `film_transparent`、渲染区域、白平衡等有意差异列入 `--keep`。不得直接按启动文件重置。
4. **枚举检查**：以独立后台进程加载用户启动设置，禁止预先打开工程。运行 `blender --background --python-exit-code 2 --python scripts/basics/audit_blender_settings.py -- --blend <源.blend> --keep "<保留键>" --out <新报告.json>`。检查降噪设备、透明反弹次数、背景透明度等，不能以抽样替代。未指定 `--blend` 时仅采集基线，`NO_TARGET` 不是通过。
5. **分类与修正**：会话标识、派生属性及插件界面状态只报告。仅明确获准时追加 `--apply --output-blend <新副本.blend>`。不得原地写回。仅已成功赋值的 `view_settings.white_balance_temperature` 可按不超过 0.25 K 的有限数值差认定量化。拒写、硬差异、重开不符或命令失败均不得放行。核对退出码、报告及 `verified_output`，不以技术匹配代替视觉检查。

## 2. 专项参考

| 问题 | 参考文件 |
|---|---|
| 启动、参数、路径、退出码、输出解析、超时、多版本及审计 | [无头调用](../references/basics/headless-and-cli.md) |
| 渲染通道、EXR 图层与 File Output | [渲染与通道](../references/basics/render-and-passes.md) |
| 视变换、ACES 与贴图色彩空间 | [色彩管理](../references/basics/color-management.md) |
| 光照、World、环境贴图、Alpha 与合成边缘 | [场景与合成](../references/basics/scene-light-compositing.md) |
| 悬空、穿插、上方向及落地 | [位置与朝向](../references/basics/placement-and-up-axis.md) |
| 指标灵敏度、检查失效及误判 | [工程验证方法](../references/basics/meta-lessons.md) |

### 2.1 重点核查

- Cycles 的阴影输出应按渲染与通道说明选择可用方法，不得假定存在独立的 Shadow 通道。
- 不得仅以面积最大的平面判断模型上方向。光照结果不能证明朝向正确，须单独检查位置与朝向。

### 2.2 证据要求

引用经验时，应保留来源及适用范围：`[实测·本项目]`、`[实测·外部复核]`、`[源码/API 事实]`、`[通行方法]` 或 `[待验证建议]`。被撤回的结论不得作为当前操作依据。

## 3. 职责边界

本模块维护通用环境、场景与集合、坐标系与变换、材质、色彩、渲染、合成节点、辅助通道及 `bpy` 版本差异。具体建模与跟踪方法由对应模块维护。流程调用与返回由 [pipelines](../../pipelines/SKILL.md)编排；项目文件、状态与验收依据见[工程规约](../../conventions/SKILL.md)。

## 4. 维护要求

1. 通用规则仅在本模块及其参考文件维护，其他模块引用原文，不重复定义。
2. 新增经验须附结论强度和可复核的证据路径。证据不足时标记为待验证建议。项目经验纳入正式规则前须经用户确认。
3. 被证伪的条目应保留撤回标记及反证说明。变更历史与决策依据归开发仓库，不写入操作条款。
