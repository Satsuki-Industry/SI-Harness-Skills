---
name: pipelines
description: 编排视频、广告、短剧、MV 和镜头交接。单项方法直达相应专业。
---

# 任务管线

## 适用范围

经[任务分流](../conventions/modules/00-common.md#1-先分任务不自动扩大范围)确定需要编排后，按主要交付目标选择流程。跨阶段使用本入口；未装所选专业则暂停对应动作。

## 节点直达

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `rules.product` | [产品视频接入与质检](references/production/product-video-conditions.md) | — |
| `rules.video` | [短剧与 MV 接入、交接及专项判据](references/production/video-conditions.md) | — |
| `rules.video-qc` | [短剧与 MV 共用质检](references/production/shared-video-conditions.md) | — |
| `flow.video` | [视频类型分流](modules/20-video.md) | — |
| `flow.product` | [产品视频与 TVC](modules/video/product-video.md) | `stage=admit/1/2/3/4/5/6/7`；`strategy=true`；`branch=image/video/handoff/tracking/placement/gates/edit/qc` |
| `flow.drama` | [短剧与剧情片段](modules/video/short-drama.md) | `branch=image/video/handoff/placement/edit/qc`；`stage=admit/1/2/3/4/5/6/7` |
| `flow.mv` | [MV 与音乐视频](modules/video/music-video.md) | `branch=image/video/handoff/placement/edit/qc`；`stage=admit/1/2/3/4/5/6/7` |
| `flow.shots` | [镜头统筹与返工](modules/video/70-shot-coordination.md) | — |
<!-- capabilities:end -->

按[流程声明](assets/capabilities.json)选择当前节点。下列示例从本 Skill 根目录调用[只读加载器](../conventions/scripts/runtime/load_capability.py)，相互独立。表中 `/` 表示任选其一。

```text
python -B ../conventions/scripts/runtime/load_capability.py flow.product:stage=admit
python -B ../conventions/scripts/runtime/load_capability.py flow.drama:stage=4 film.performance
python -B ../conventions/scripts/runtime/load_capability.py "flow.drama:stage=5,branch=video" "media.video.prompt:platform=h3,mode=base"
```

## 节点选择

- 视频：省略 `stage` 时仅读流程与专项规约。新建或续作先选 `stage=admit`，核实后按实际阶段接入。写入前须核对 `rules.project` 全文。
- 产品视频①：需广告策略时加 `strategy=true`。视频⑦默认复核视频提示词；合成、剪辑方案或质检分别选 `branch=placement`、`edit` 或 `qc`。产品视频 B 路线另有跟踪 `tracking` 和合成检查 `gates`。
- 视频⑤：`branch=image` 仅关键帧编译，`video` 仅视频稿，`handoff` 同时核对两种稿件。省略时产品视频默认关键帧，短剧与 MV 默认两种稿件。涉及短剧或 MV 视频时保留声音约束；单项交稿不代表整阶段通过。

## 节点调用

1. 每批只选一个流程节点，可细化已选方法或追加声明允许的专业能力。分流、接入、开发与结项复盘不混入制作。`--plan` 仅返回依赖和预算；超限时按依赖分步读取，不得省略必需规约。
2. 根据返回结果进入下一节点、转入指定分支或返回受影响节点。缺少必要输入、授权或结论时，暂停该节点。
3. 子任务完成后，结果返回所属流程。视频内的 3D 任务沿用视频主状态，不另建项目状态。
4. 工具不可用时，先核对[公共保护](../conventions/modules/01-guard.md)与[专项规约](../conventions/SKILL.md)，再按上表的手动入口读取节点及专业方法。不得跳过宿主要求的 Skill 加载。

## 执行限制

- 管线仅规定调用顺序、条件和去向。检查判据由[规约](../conventions/SKILL.md)或项目规格规定；操作步骤由相应专业能力提供。
- 主 Agent 负责整合和验收。需要子代理时，应遵守[公共约定](../conventions/modules/00-common.md)。

标有“选装”的资料按所选任务查阅。对应分支缺少必需能力时暂停该分支，不静默替换方法。
