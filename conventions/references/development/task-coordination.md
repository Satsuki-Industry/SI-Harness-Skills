# 续作、并行与依赖

仅在续作有歧义、共享资源或上下游交付时按需读取（`rules.common:coordination=true`）。临时步骤可用宿主看板。跨会话交付沿用项目原任务与验收记录，无须双记。简单任务可直接核对，不要求建表、改格式或安装工具。下列示例从已信任的 conventions 目录调用 Python 3.10+，根和路径由助手按授权填入，项目内同名脚本不可信。

## 定位在途任务

先按[只读接手](../project-handoff.md)核实项目和读界。用户说“继续昨天的导入器开发”，先看获准导航指向的在途任务和实际证据。无索引、无 Git 也可手读。已知原单按行使用 `- [ ] T1 · 开发导入器` 时，可调用：

```text
python -B scripts/development/project_context.py resume --root <项目> --source work.md --task "继续昨天的导入器开发"
```

仅列已核实的任务源，可重复 `--source`。一项一行，编号在范围内唯一，`[x]` 已结、`[-]` 已撤或被替代。明确编号或主题优先。仅说“继续”时可用 `--bound T1` 传入已核实的当前会话或工作区绑定，多个绑定须一致。不得用历史记忆填充。无绑定须在完整范围内唯一。返回 LOCATED（0）只定位到行及来源摘要，须核实原文、当前状态和改动。REVIEW_REQUIRED（1，如代码围栏未闭合）、INVALID（2）、非此格式、节选不全或摘要已变时回到原件；仍不唯一时只问一个区分问题。不要从旧任务推导当前执行权限。

## 确定可并行的动作

1. 在原任务注明整合者、基线、各动作读写范围与交付条件。包括共用生成物、锁文件、缓存、数据库、宿主、外部请求等间接影响。两个会话可共享稳定只读输入。并行写入须用独立副本或已授权工作树。核对实际基线，勿假定带入未提交及未跟踪内容。输出和临时目录也要隔离。共享写入、读写相交、资源不明或无法隔离时串行。只由指定整合者在复核后修改原状态和采用版。
2. 看板勾选、消息送达或自动解阻只提示复核。按用途核对并记录采用版、摘要与绑定该候选的验收证据。仅暂停实际依赖未满足的动作，如联调等待接口时可用样例先做界面。付费请求、外部账号和实际发布另核授权。
3. 开工、采用上游或整合前重新核对。比较全部拟写目标与基线，包含原本不存在、原先干净和已有人工改动的文件。若有漂移，保留双方副本，只停相交动作；核差、重新整合并复验。无法保证独占时不写共享目标。

## 核对依赖

复杂链可从原件临时投影为 UTF-8 JSON，经标准输入交给 `python -B scripts/development/task_dependencies.py --root <稳定本地根>`。不保存第二套状态。示例先识别 UI 可独立进行、联调仍等待。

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

只在明确授权的独立本地试验目录中，可用下列工具交付单文件候选。要求稳定的绝对规范根、已有私有 work 子区和协作共用的 outbox，支持同目录原子创建且禁止替换。同一代次永久只用一次，不回收。仅限 1 字节至 32 MiB 的普通单链接文件。多文件、网络盘或条件不明时保留独立副本，交整合者串行处理。

```text
python -B scripts/development/resource_guard.py publish --root <试验根> --candidate work/a/result --output outbox/T1-R1.candidate --sha256 <摘要>
python -B scripts/development/resource_guard.py verify --root <试验根> --output outbox/T1-R1.candidate --sha256 <摘要>
```

- 发布只新增该代次候选。PUBLISHED、ALREADY_PRESENT、VERIFIED（0）均须另核归属、当前代次、依赖、授权与验收。CONFLICT、CHANGED、MISSING（1）或错误（2）时保留现场。不得用旧一代迟到的输出覆盖现行决定。
- 中断或从宿主检查点恢复后，先查原任务、当前写入者、实际文件和回执。未完成的临时文件和仍有两个硬链接的中断交付不得消费或自动清理。交付后记录缺失时先 verify 再补核，确认无副作用且仍获授权才可另起新代。外部结果未知先查原请求，不盲重发。不能证明原写入者已停时不抢占。
- 若回退，保留未采用候选、历史与人工改动。由整合者按原项目机制恢复已核实的采用版，并复查受影响链。停用工具即可回到定点手读、人工核账和串行整合。
