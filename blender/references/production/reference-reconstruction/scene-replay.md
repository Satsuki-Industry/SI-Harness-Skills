# 冻结案例回放

用于升级前后复核同一输入是否仍产生预期诊断。不是制作关卡。先确认样本使用范围，隔离保存已核对的输入、标注与反例，避免把私有场景、报告或绝对路径写入分发树。用独立 Python 在 Blender Skill 目录运行[只读入口](../../../scripts/production/reference-reconstruction/scene_review.py)：

```text
python -B scripts/production/reference-reconstruction/scene_review.py replay cases/manifest.json
python -B scripts/production/reference-reconstruction/scene_review.py replay cases/manifest.json --full
```

## 最小例

使用已冻结的投影采集记录，假设 JSON 的 `measured` 保存[方向验证](scene-orientation.md)完整输入，含 `capture`。将下例 `sha256` 换为独立核对的原始文件摘要，按真实反例填写错误原因和应保留的测量数量。独立保留清单自身的版本和摘要，不能根据新输出改写期望以消除失败。

```json
{
  "schema":"scene-replay-v1",
  "files":{"projection":{"path":"evidence/lines.json","sha256":"替换为实际文件小写 SHA-256"}},
  "cases":[{
    "id":"direction-before","action":"orientation","permutations":true,
    "input":{"$json":"projection","select":["measured"]},
    "expect":{"status":"FAIL","checks":[
      {"path":["errors"],"contains":"angle:step"},
      {"path":["measurements"],"length":2}
    ]}
  }]
}
```

- [回放器](../../../scripts/production/reference-reconstruction/scene_replay.py)只执行白名单内的本地复算，不启动 Blender，不执行案例脚本、触发批准、写回或恢复。`files` 只能用清单所在目录下的普通文件，路径用 `/`，不能含链接、盘符或上级目录。运行前后均核摘要。每个案例独立 ID，共 1–128 项，每项至少一处关键检查输入须来自已登记文件。仅在备注、未使用字段或方向检查的 `reference_id` 中引用文件，不能把内联量测当作冻结回放。未列的历史文件不自动找到或读取。
- `input` 是相应只读动作的参数对象，可嵌 `{"$json":"清单键"}` 取已登记的 JSON，或用 `select` 字段路径取局部数据（字符串键、从零起的整数下标）。读出的内容不再展开。`{"$file":"清单键"}` 生成绝对路径和摘要二元记录。输入中涉及读取的文件也必须有清单项；已有 JSON 中的读取路径须是与清单解析结果相同的本地绝对路径，移位后先生成单独的路径适配副本，记录原件摘要与对应关系，不能用换路径重签旧结论。
- 支持 `orientation`、`impact`、`selection`、`semantics`、`motion_roots`、`dependencies`、`baseline`、`optics`（仅 `focus/regression/reuse`）及 `status`。两份清单归组可用 `{"before":{"$json":"old"},"after":{"$json":"new"}}`；单样本排查用 `{"objects":{"$json":"items"},"feedback":[{"target":"已核实的对象 ID"}]}`。`status` 用 `stage_file` 的 `$file` 替代 `artifact_dir`，同目录的参考门与观察记录也要登记；`pipeline_state/adopted_blend/reference` 用 `$file`，独立保留原预期摘要。带路径的回执与资料均留在私有目录。
- `expect.status` 必填，`checks` 不能为空。每项给 `path` 和一个断言：`equals` 完整 JSON 值、`contains` 数组中精确文本、`length` 数组或对象长度，或 `near` 与非负绝对 `tolerance` 同传。`FAIL` 还须核对 `errors`，`REVIEW_REQUIRED` 须核对 `warnings`，不能把异常、缺文件或不相关失败当作命中。方向项可用 `permutations:true` 枚举 2–5 个锚点的全部顺序，同时核对量测和诊断是否随顺序变化。排序会变的数组不要按固定下标取断言。
- 退出 0 仅代表所有预期复现，包含**预期失败**的场景。`observed_cases` 按案例计实际判定，不按排列重复计数；`runs` 是实际检查次数。错误返回非零，`--full` 可查各项首份实测和失败原因。实测输出可能较长并含路径，不直接外发。保留同一候选的适用范围、误报和漏报；历史已有结果回放不等于新项目盲测。

## 冻结输入的位置

`$json` 可直接提供完整输入，也可将 `select` 读出的片段放在下表位置或其上层记录、数组。`[]` 表示任一数组项。例如 `capture.segments` 可取自冻结采集记录，容差另按核准值填写。`$file` 只在表中注明的文件记录位置计入绑定，不代替完整量测记录。

|动作|可绑定的输入|
|---|---|
|`orientation`|`anchors[].reference_px`、`capture.segments[].world`、`capture.world_to_clip`|
|`selection` / `motion_roots`|圈选的 `capture.hits[]`、`region.polygon_px[]`；归组的 `before[].transform`、`after[].transform`|
|`impact`|`objects`、`relationships`、`changes`、`feedback`、`evidence`、`before`、`after` 数组或其中的一项|
|`semantics` / `dependencies`|语义的 `inventory[]`、`objects[]`、`regions[].objects`；依赖的 `references[]`、`legacy_info`、`legacy_reuse`|
|`baseline`|`reference_files[]`、`observations[].bbox_normalized`、`previous`|
|`optics`|`focus.targets` 或其中一个目标；`regression.before/after` 用含文件信息的完整采集记录，`reuse.source/report` 文件记录可用 `$file`|
|`status`|`pipeline_state`、`adopted_blend`、`reference`、`stage_file` 文件记录（可用 `$file`）|
