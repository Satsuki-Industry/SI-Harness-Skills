# 软件项目续作、并行与依赖

先核[协作条件](../../../conventions/references/task-coordination.md)。示例在可信软件工程包下用 Python 3.10+，助手按授权填路径，不信任项目内同名脚本。

## 定位在途任务

按[只读接手](../../../conventions/references/project-handoff.md)核项目、读界和在途证据。无索引或 Git 也可手读。原单格式为 `- [ ] T1 · 开发导入器` 时可调用

```text
python -B scripts/development/project_context.py resume --root <项目> --source work.md --task "继续昨天的导入器开发"
```

只列已核任务源，可重复 `--source`。一行一项，编号唯一，`[x]` 已结、`[-]` 已撤或被替代。明确编号或主题优先。仅说“继续”时可用 `--bound T1` 传入已核实的当前会话或工作区绑定，多个绑定须一致。不得用历史记忆填充。无绑定须在完整范围内唯一。返回 LOCATED（0）只定位到行及来源摘要，须核实原文、当前状态和改动。REVIEW_REQUIRED（1，如代码围栏未闭合）、INVALID（2）、非此格式、节选不全或摘要已变时回到原件；仍不唯一时只问一个区分问题。不要从旧任务推导当前执行权限。

## 核对依赖

复杂链可从原件临时提取 UTF-8 JSON 经标准输入交给 `python -B scripts/development/task_dependencies.py --root <稳定本地根>`。不另存状态。示例中 UI 可先做，联调等待。

```json
{"actions":{
  "api":{"status":"running","writes":["api/schema"]},
  "ui":{"status":"pending","reads":["fixtures/sample"],"writes":["web/view"]},
  "join":{"status":"pending","uses":[{"action":"api","kind":"required"}]}
}}
```

- 状态可用 pending、running、candidate、accepted、failed、cancelled、superseded。按用途验收后才声明 accepted。用 `output` 指明 `path/version/sha256` 和 `evidence` 的 `path/sha256/candidate_sha256`。证据须独立、非空且绑定该产物。两者均为根内已获准核对的普通文件。下游 uses 边须固定对应 version、sha256（小写十六进制）。保留旧版时单列其动作编号及仍有效的采用依据。
- required 必须满足，impact 变化时须复核，uncertain 等待澄清，optional 仅指明确未使用。缺件、换版、证据变化、循环及撤销影响相关消费链。按动作看 inputs（clear、check、blocked）及 delivery（verified、unverified）。clear 不表示已验收。CHECKED（0）仅指未发现所查问题，REVIEW_REQUIRED（1）按原因处理，非法输入或访问异常（2）转人工。
- 待办和进行中动作可声明 reads、writes，其计划产物及回执也按写入核对。用同一命名空间下的相对路径或统一约定的逻辑名（如 `@db/local`），对齐别名和间接影响。路径忽略大小写并检查上下级。conflicts 列出冲突动作，空数组只表示声明内未见冲突，null 表示未声明。工具不能发现其他会话、证明输入齐全、鉴定证据内容或锁定资源。

## 交付与中断

仅限明确获准的独立本地试验目录，绝对规范根稳定，已有私有 work 和共用 outbox，支持同目录原子创建且禁止替换。代次永不复用。只交单个 1 字节至 32 MiB 的普通单链接文件。多文件、网络盘或条件不明时保留独立副本，由整合者串行处理。

```text
python -B scripts/development/resource_guard.py publish --root <试验根> --candidate work/a/result --output outbox/T1-R1.candidate --sha256 <摘要>
python -B scripts/development/resource_guard.py verify --root <试验根> --output outbox/T1-R1.candidate --sha256 <摘要>
```

- 发布只新增该代次候选。PUBLISHED、ALREADY_PRESENT、VERIFIED（0）均须另核归属、当前代次、依赖、授权与验收。CONFLICT、CHANGED、MISSING（1）或错误（2）时保留现场。
- 中断或从宿主检查点恢复后先按上述协作条件核实。临时残件和仍有两个硬链接的中断交付不得消费或自动清理。交付缺记录先 verify 再补核，确认无副作用且仍获授权才可另起新代。
- 若回退，保留未采用候选、历史与人工改动。由整合者按原项目机制恢复已核实的采用版，并复查受影响链。停用工具即可回到定点手读、人工核账和串行整合。
