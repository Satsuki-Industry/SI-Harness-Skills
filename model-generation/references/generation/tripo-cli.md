# Tripo 官方 CLI 兼容与记录要求

[文档事实] 基线为用户提供的官方 [CLI 指南](https://developers.tripo3d.com/en/docs/cli)及 [0.9.0 发布元数据](https://registry.npmjs.org/tripo-cli/0.9.0)。官方包为 `tripo-cli`，命令为 `tripo`，该版要求 Node.js >=20。0.7.3 仅为历史探针，不代表当前版本。授权和恢复边界见[服务适配](../../modules/generation/tripo.md)。

## 环境与参数

- 操作前核实 `tripo --version` 与实际命令的 `--help`。`tripo models` 在本版读取本地能力、模型 ID、别名与默认值，不调用 API。升级后须重验，不得假定最新版与本版相同，不自动安装或升级。
- 0.9.0 的PBR默认关闭，包括预设。需要时在已授权的目标操作中显式设置 `--param pbr=true`，验收时检查真实材质通道。模型别名由 CLI 映射为服务版本，不得强制沿用历史模型参数。
- 使用当前 CLI 账户或安全设置的 `TRIPO_API_KEY`。需要登录时核实站点 `ov` 或 `cn`，不得按语言推定。CLI 使用 API 积分，不使用 Studio 积分。实际定价、账户权限和服务能力以执行时为准。不得输出密钥或完整配置。
- Windows 应核对原生命令或 Node 包入口，不更改执行策略，不在发布资料记录本机路径。无需启用官方包附带的 AI、MCP 或其他 Skill。

## 输出解释

- 本版 `make` 与 `task watch` 为阻塞命令。`task watch --json` 的进度在 stderr，stdout为最终JSON。其他命令以实际帮助及响应为准，不统一假定单条 JSON 或 NDJSON。应同时检查退出码、结构化错误及任务状态。
- `doctor` 区分环境、认证、网络和余额。余额为零不代表安装失败。网络异常、HTTP 5xx 或超时均可能已有服务端任务，须先核实历史和原 ID。用量以实际 `usage`、`credits_consumed` 或 `credits_breakdown` 为依据。
- 保留原始响应、CLI 版本、脱敏参数和对象标识。模型文件使用实际返回路径；新项目的原始模型归 `02_PROJ/tripo/`，单项任务按指定目录处理，Blender 加工使用副本。

## 专项查询

按当前任务选择[多视图要求](tripo-views.md)、[故障定位](troubleshooting.md)或[底层记录边界](tripo-api.md)。[命令族与零提交预检](tripo-preflight.md)仅用于明确的服务能力核对，不随查询、等待或下载加载。需要具体操作时，返回[专业入口](../../SKILL.md)按目标选择单一分支。
