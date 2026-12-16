# Blender 无头调用与故障定位

按[环境发现](environment.md)核对实际版本。启动、用户设置及独立审计命令见[基础操作规约](../../modules/00-basics.md)。下列编号保留历史索引；跟踪专项见[跟踪参考](../composite/pitfalls.md)。

## 1. 场景及参数

| 编号 | 症状 | 核查与处理 |
|---|---|---|
| 1.12、8.1 | 启动成功，但载入错误场景 | 直接打开工程时，`<blend>` 须在 `--` 之前且先于 `--python`。核对 `bpy.data.filepath` 非空并指向目标，按项目核实引擎。独立设置审计是例外：按其约定在分隔符后传 `--blend`，启动时不预载目标。 |
| 1.13 | 引擎、色彩、单位或采样与约定不符 | 默认不使用 `--factory-startup`。先只读审计，明确保留项及理由；仅获准后使用 `--apply --output-blend <新副本.blend>`，不得覆盖原件。 |
| 1.14 | EEVEE、AgX 与异常短的渲染时间同时出现 | 先按 1.12 核实工程身份，再按 1.13 核查启动设置。该组合不证明根因。 |
| 1.4 | Cycles 性能异常 | 检查用户偏好、实际设备与计算后端。仅在获准使用独立干净环境且需要 GPU 时，按可用后端显式配置设备；无 GPU 时不得承诺 GPU 性能。 |
| 1.7 | Windows 出现 GBK 编解码错误 | 使用 ASCII 日志标记 `[OK]`、`[NG]`，或设置 `PYTHONIOENCODING=utf-8`，按 UTF-8 解析子进程输出。 |
| 1.8 | PowerShell 转义改变 `--python-expr` 参数 | 改用独立 `.py` 文件并以 `--python` 传入。 |
| 1.9、8.3 | 空参数导致后续选项错位 | 区分占位空项与缺失值。仅跳过明确可忽略的空项；`--grid ""` 等缺值情形须按目标脚本契约处理，不得误用下一选项。 |
| 8.2 | 截断日志后非零退出 | `Select-Object -First N` 可能提前中断上游。用 `Out-File` 保留完整日志，再核对原生退出码和实际产物；不得直接判为成功。 |

## 2. 上下文与数据刷新

- **1.1–1.3**：`bpy.ops.clip.detect_features` 报 `context is incorrect` 时核对 `CLIP_EDITOR`。可在已授权的隔离实例临时复用现有 Area 的 `type`，结束后恢复。勿依赖 `bpy.data.screens.new()`；使用 `space.clip_user.frame_current`，不是 `space.frame_current`。不同版本须先核对 API。
- **1.5**：`bpy.ops.wm.open_mainfile` 或 `read_factory_settings` 后旧场景引用失效，须重新取得场景、合成组、渲染层、视图层和依赖图。本条不是重置工程的授权。
- **1.6**：修改后先调用 `view_layer.update()`，再以 `evaluated_depsgraph_get()` 获取新依赖图并重新求值网格。

## 3. 输出与判定

- **1.10**：按[文件输出规则](render-and-passes.md)检查各节点最终文件路径；节点显示名不是判据。渲染成功仍须核对磁盘中的文件数与内容。
- **1.11**：批量重定向时，主图可使用目标前缀；`__PASS_*` 通道节点加前缀后须保留原名，不得统一重写为相同 `file_name`。
- 运行脚本应核实 `--python-exit-code 2` 等退出码转发要求。发生超时或异步结果未知时，先查询原进程和输出，不能自动重发。设置审计中 `NO_TARGET` 仅表示采集基线；有硬差异、操作错误或重开不符时停止交付。
