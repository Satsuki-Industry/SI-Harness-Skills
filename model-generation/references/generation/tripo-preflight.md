# Tripo 命令族与零提交预检

仅供核实[实际 CLI 版本](tripo-cli.md)和能力。查阅命令帮助不构成提交授权。仅查询原任务时直接使用[状态查询](../../modules/generation/tripo.md)。

| 目标 | 命令族与边界 |
|---|---|
| 文本、单图、多图生 3D | `generate` 的 `text-to-model`、`image-to-model`、`multiview-to-model`，明确模型与参数 |
| 图像与多视图编辑 | `text-to-image`、`image-to-image`、`image-to-multiview`、`edit-multiview`；不替代图像专业 |
| 贴图、转换、导入 | `model` 的 `texture`、`convert`、`import`；可能收费，导入不等于载入 Blender |
| 分割、补全、减面和 UV | `mesh` 的 `segment`、`complete`、`decimate`、`uv`、`smartsegment`；补全须有有效上游任务 |
| 绑定与动画 | `anim` 的 `check`、`rig`、`retarget`；需另核授权与真实质量 |
| 原任务与账户 | `task` 的 `get`、`list`、`watch` 以及 `history`；按授权核对 `balance`、`usage` 和 `doctor`。不得自动登录或切换账户 |
| 自动加工 | `make`、`batch`、`--then` 可能引入多笔费用，不作为默认入口 |

仅查所需命令的 `--help` 或 `tripo docs --topic commands/generate`。无提交授权、巡检或回归时不得执行创建、重做、处理、上传或批量操作。

以下为 0.9.0 的 `make` 预演样例。仅当已核实当前版本在此模式下不上传文件、不执行任务时使用，不得推断其他子命令支持同一参数。

```text
tripo --json --no-open make <CLI输入目录/front.png> <CLI输入目录/right.png> --model tripo-v3.1 --dry-run
```

不得以 `--no-wait`、`--no-download` 或 `--yes` 代替 `--dry-run`。离线回归使用独立配置、假凭据、本机回环端点并关闭统计及更新检查。不得读取真实账号，旧版回执不证明当前环境已验证。
