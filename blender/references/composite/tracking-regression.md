# 自动跟踪回归与结果契约

用于修改跟踪器、搜索顺序、探针或筛选规则后验证行为。真实生产阶段和 owner/schema 不变。

## 运行与证据

[run_tracking_benchmark.py](../../scripts/composite/run_tracking_benchmark.py) 读取用户提供的本机语料清单。随包的[清单模板](../../assets/composite/tracking-benchmark.json)是空表；不包含生产路径、素材、摘要或历史标签。自行另存填写 `cases`（每项至少 `id`、`source_relative`、`sha256`）；相对路径必须位于已授权的素材根内。没有语料，不报告真实素材已验证。

```powershell
python -B scripts/composite/run_tracking_benchmark.py `
  --source-root <已授权的素材根> --manifest <本机清单> --outdir <隔离输出> `
  --blender <可执行文件> --target REVIEW --max-runs 16 --timeout 120
```

- 开发仓库的输出目标使用 `_out/`；输出不得位于素材生产项目内。先验证全批哈希，再复制素材和脚本快照到独立运行目录。
- `--prepare-only` 只校验并复制输入；`--case P3` 可选样本，重复传参选择多个；正式比较必须使用同一语料集合和参数。
- `--profile default|last-refine|default-refine`明确指定并核对搜索策略。default-refine最多两档：默认首档+末帧优化。`--exhaust-budget`显式关闭时间目标提前停止以收集已配置候选，仍受梯度长度/尝试数/超时限制。对照时冻结同一跟踪实现、输入、目标等级、单次限时和尝试预算；分别保存新运行，不用旧梯度的最好结果与新策略首档直接比较。
- `--startup <文件>` 可只读记录启动基线哈希。Blender 仍按当前用户设置启动；不使用 factory 启动、不保存用户偏好、不连接已有 GUI 进程。
- 每个 Blender 子进程单独限时；顺序执行以避免多求解器互相抢资源。每档记录日志和完整命令，报告逐档保存。
- `latest.json` 指向本次汇总，带时间/随机 ID 的目录保存不可混淆的历史证据。没有自动续跑或跨运行缓存；重新执行得到新运行。

## 候选有效性

[tracking_contract.py](../../scripts/composite/tracking_contract.py)独立实现有效性与原片帧映射，供搜索器、跟踪器和离线故障测试复用。

1. 进程退出成功不等于求解成功。还必须有本档的 `run_id`、输入 SHA256、成功状态与实际 `.blend`，且产物位于本档目录。
2. 每一遍求解均清除旧解、确认零相机、检查算子 `FINISHED`、新解有效且非空；取消、异常或非有限误差均失败。
3. 报告包含每个相机的帧号和误差；重复/越界帧不接受，缺帧明确列出，不补零。
4. `track_camera2.py` 保留旧的 `gate/solve/blend` 字段，新增工具报告标记 `tracking-attempt-v1`；它不替换生产项目状态格式。
5. 搜索器拒绝旧版无身份报告。它只接受随本次调用产生的新报告；使用自定义 `--tracker` 时也必须遵守该报告契约。

## 区间与等级

| 字段 | 意义 |
|---|---|
| `requested_range` | 原片从1开始的闭区间；默认整片 |
| `source_range` | 变体实际对应的原片区间 |
| `source_offset` | 原片从0开始的偏移；变体首帧映射为 offset+1 |
| `coverage_pct` | 该求解窗口内有相机的比例 |
| `required_coverage_pct` | 请求区间内有相机的比例 |
| `required_missing_frames` | 请求范围内没有相机的原片帧号 |
| `scope` | full=窗口包含请求范围，partial=仅局部窗口，invalid=本次尝试无效 |

工具候选默认：请求范围覆盖≥95%、逐帧中位≤1px、最大≤2px为 PASS；覆盖≥95%、中位≤2px、最大≤10px为 REVIEW。两者都不是交付验收；项目可要求全部可见帧有解，并另验结构覆盖、定面、真实或指定尺度、代理物顶部视差、阴影与遮挡。

`best_full` 和 `best_partial` 分列。满足请求的 REVIEW 优先于局部 PASS，局部低误差不能覆盖完整请求。
默认只有 full 候选达到 `--target` 才停；显式 `--allow-partial` 可按局部候选停止，但范围标记保持 partial。

基准分类分别为 `full_pass`、`full_review`、`partial_only`、`no_usable_candidate` 与 `execution_error`。
未找到候选只表示本次预算内无可用方案，不表示已证明素材不可解。求解器异常/基础设施错误应查日志，不混入成功率分母后悄悄丢弃。

## 探针与统计

探针阈值只作风险提示，不跳过样本。用当前基准的 full/partial 标签复核风险线，分清误拒、漏报与无法测量。
用于调参的语料不能作为独立泛化证据；另留未参与调参的集合。

报告至少分列完整请求 PASS、完整请求 REVIEW、局部恢复、无候选/执行错误、尝试数和总耗时。
比较人工与自动时使用同一素材、同一区间、同一误差统计与验证观测；不能用一方逐帧中位与另一方全局平均直接排序。

## 策略对照的解释

例如分别运行`--profile default --max-runs 1 --timeout 90 --target PASS`与`--profile last-refine --max-runs 1 --timeout 90 --target PASS`，比较的是默认40mm首档与末帧反跟/焦距优化首档。它不代表多焦距、切窗和预处理的完整默认梯度成功率。

不要把策略之间的最佳结果并集算成一次运行的成功率。逐帧时间门通过后，再按[空间合同](tracking-selection.md)检查实际区域。
