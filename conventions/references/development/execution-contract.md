# 软件开发执行清单契约

使用[只读校验器](../../../pipelines/scripts/development/check_development_contract.py)检查单次执行的输入和证据索引。[清单模板](../../../pipelines/assets/development/development-contract.template.json)默认未确认，不得直接用于放行。项目状态仍以既有记录为准。

## 1. 使用与边界

从入口模板复制到项目允许的任务记录位置；相对路径按**清单所在目录**解析。机器路径只用字面字符串，不填 Markdown 链接，不展开命令、环境变量或通配符。JSON 用 UTF-8 无 BOM，重复键拒绝。

```text
python <pipelines-root>/scripts/development/check_development_contract.py <contract-path> --gate plan --require-workflow
python <pipelines-root>/scripts/development/check_development_contract.py <contract-path> --gate release --require-workflow
```

校验器只向标准输出报告；退出 0 表示该 gate 的声明检查通过，退出 1 表示未满足。它不改输入、不执行清单字符串、不安装、不联网。调用者若需留档，把标准输出保存到新的任务证据文件。

**plan**：源改动或已授权隔离安装前预检，允许必要测试尚未执行，但结构、已有证据和路径必须有效。正式部署禁止用 plan。

**release**：所有必要测试必须 PASS，绑定当前候选与证据。安装／启动链／自宿主风险增加宿主生命周期检查；共享状态或数据迁移等非宿主高风险仍需外部恢复，但不机械要求插件目录。通过只表示声明符合策略，既不是授权凭证，也不是宿主实测。

## 2. 字段

| 字段 | 含义 |
|---|---|
| `schema_version` / `task_id` / `objective` | 当前版本1.0、一轮任务ID与预期行为 |
| `operation` | `source-change` / `isolated-install` / `live-deploy`；不因通过自动执行 |
| `baseline` | `revision`、明确布尔 `dirty` 和至少一份 `snapshots`；脏工作树不能只写提交SHA |
| `scope` | `allowed`、`protected`、`forbidden` 字符串列表；允许项与禁止捷径非空。相同条目不得既允许又受保护或被禁止。语义边界仍需人工审查，脚本不证明实际 diff 未越权 |
| `risk` | `shared_state` / `startup` / `self_hosted` / `data_migration` 均须明确布尔，未知不能填false；任一为true视为高风险 |
| `candidate` | 最终包或源清单的文件身份；release或安装操作必需。源码候选清单应列出文件内容哈希，不能只列文件名 |
| `verification` | 非空 `required` 检查ID列表与唯一ID的 `checks`；缺失检查拒绝 |
| `host` | 安装操作或启动链／自宿主风险release必需，含 `active` / `test` / `target` 环境；非宿主迁移不机械要求插件根 |
| `deployment` | 安装操作的授权记录：`authorized: true`、`authorization_ref`、准确 `target_id` 与 `candidate_sha256` |
| `recovery` | 高风险release或正式部署必需：外部 `executor`、`independent_of_host: true`、步骤文件 `procedure`、非空 `backups` |

文件身份统一为 `{ "path": "literal-path", "sha256": "64-lowercase-hex" }`，从磁盘重新计算；不接受仅存在目录。备份目录应提供可核对的备份清单及文件校验，不用目录名冒充恢复证据。

检查记录包含 `id`、`status`、`evidence`。非 `PASS` 结果须附 `reason`。`PASS` 须有至少一份文件证据，所列证据均须非空，且 `candidate_sha256` 匹配当前候选。基线可如实记录原有空文件。`WARN`、`NOT_TESTED`、`FAIL` 均不满足必要放行条件。普通源码交付的必要测试由任务定义，不得为通过检查而删减。

## 3. 宿主环境与证据绑定

每份环境包含：

- `id`：实际观测的环境身份，不是任意换名即可隔离。
- `runtime`：`version` 和 `binary` 文件身份；测试与目标的版本和字节哈希须相同，安装路径可不同。
- `roots`：至少 `plugins`、`config`、`data`、`cache` 的现存目录，其他可写共享根以额外键列出。从实际进程、配置和工具行为识别，不漏全局扩展／自动更新目录。

解析真实路径、符号链接和目录联接后，任意类别的相同或父子目录均判重叠。测试环境须与当前工作环境隔离；正式部署还须与正式目标隔离。隔离安装目标也不能与当前工作环境重叠。运行时二进制可共用；跨环境可写根不可共用。

plan输出 `environment_fingerprints`，对有效环境的ID、规范化根、运行时身份计算SHA-256；它不是对活进程的鉴证。release的宿主测试 `host-install`、`host-start`、`host-restart`、`host-uninstall`，以及需要时的 `external-recovery`，须在记录中填匹配测试环境的 `environment_sha256`，并绑定当前候选哈希。

高风险release必须有独立恢复步骤、备份及PASS的 `external-recovery`。不能把宿主内按钮／脚本当作启动失败后的唯一恢复通道。步骤文本及布尔字段并不证明恢复有效，必须审阅真实演练日志。

## 4. 统一流程增量workflow

新任务默认使用本节及require-workflow；schema仍为1.0。没有workflow的旧输入可兼容读取，但报告标legacy_not_requested，不表示通过新流程；严格模式拒绝缺失workflow。只要提供workflow就实际校验，不能用省略CLI开关忽略已声明的流程。

| 字段 | 要求 |
|---|---|
| `profile` / `change_kind` | lite／spec-driven／controlled；skill／plugin／code／docs。插件不可lite，安装／高风险必须controlled |
| `artifacts` | lite至少brief；其余需proposal／spec／design／tasks文件身份。可以引用同一文档不同职责，不强制四文件 |
| `scope_approval` | approved、实际basis（user-request／explicit-confirmation／existing-approved-spec）、reference和当前spec_sha256；lite绑定brief |
| `requirements` | 非空唯一ID和checks映射；每项至少一个非审查类验证，检查必须存在 |
| `tasks` | 非空唯一 ID，引用已定义的需求和相应检查。每项需求均有任务覆盖；任务与它引用的每项需求须共享至少一项非审查类验证。一次验证可覆盖多项需求 |
| `test_first` | 每任务 red-green、exception 或实现前 pending；release 不能 pending。red-green 含 red 文件身份、正整数 red_exit_code、expected_failure 与本任务的行为验证 green_check，审查不能代替绿测；exception 写 reason |
| `spec_sync` | release时done并有文件证据／理由，或not-needed并解释；plan可pending |

requirements/tasks只存ID映射，业务正文与执行清单在项目原文档；不把JSON再变成一套任务状态权威。校验器不解析需求正文／Markdown勾选状态，也不证明任务真正实现。

release自动要求spec-review与quality-review在verification.checks中PASS。两者除原候选／证据绑定外，还需当前spec_sha256、reviewer、independence（self／external）及整数open_blockers=0。self不能标为external。多个文件证据或两个PASS不自动证明两轮真实发生，执行者必须实际审查。

plan是实现前声明预检，不是探索／草拟文档的前置门；红绿和审查可以尚未发生，范围依据与必要设计信息仍须明确。scope_approval记录的是实际授权范围，不是密码学签名：直接请求可授权明确目标，但不能把新补的关键设计假称已获逐条批准。

红测正退出码仅核对声明结构；超时、依赖或语法失败不能靠填正数升级为有效红测，须人工读日志确认。例外理由不代表充分性已获批准；必要测试和风险门仍有效。新候选或规格变化会使不匹配的PASS／审查记录失效。

## 5. 已知限制

- 只比较声明过的路径，不自动发现进程、共享写入、容器挂载或全部文件系统别名；不对未列出的状态作隔离保证。
- 哈希证明报告文件未变化，不证明报告内容真实。执行者仍须核对测试过程、真实输出、授权来源和恢复能力。
- 清单与报告可以被人伪造；这不是对抗恶意执行者的安全边界，不替代权限或沙箱。
- 跨系统路径不能在当前系统可靠解析时直接拒绝，不猜另一系统挂载映射。
- 真实宿主测试未运行时如实保留NOT_TESTED；夹具通过不等于正式系统已获准安装。
