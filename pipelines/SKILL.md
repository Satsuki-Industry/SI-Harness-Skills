---
name: pipelines
description: 用于软件开发、视频制作、3D 资产与场景制作的流程编排，以及已结束项目的只读复盘。按任务阶段指明调用对象、分支和返回节点。单项制作直接调用专业能力。
---

# 任务管线

## 适用范围

经[任务分流](../conventions/modules/00-common.md#1-先分任务不自动扩大范围)确定需要编排后，按主要交付目标选择流程。仅复盘已结束项目时，直接进入只读复盘流程。

## 节点直达

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `flow.video` | [视频类型分流](modules/20-video.md) | — |
| `flow.product` | [产品视频与 TVC](modules/video/product-video.md) | `stage=admit/1/2/3/4/5/6/7`；`strategy=true`；`branch=image/video/handoff/tracking/placement/gates/edit/qc` |
| `flow.drama` | [短剧与剧情片段](modules/video/short-drama.md) | `branch=image/video/handoff/placement/edit/qc`；`stage=admit/1/2/3/4/5/6/7` |
| `flow.mv` | [MV 与音乐视频](modules/video/music-video.md) | `branch=image/video/handoff/placement/edit/qc`；`stage=admit/1/2/3/4/5/6/7` |
| `flow.shots` | [镜头统筹与返工](modules/video/70-shot-coordination.md) | — |
| `flow.plan` | [资产路线分析](references/shared/asset-method-selection.md) | — |
| `flow.asset` | [3D 资产与场景](modules/30-3d-assets.md) | `stage=admit/1/2/3/4`；`branch=validate/extract/dual-view/split/blender/plan/recover/status/reconcile/download/convert/review` |
| `flow.review` | [已结束项目只读复盘](modules/shared/80-completed-review.md) | `retention=true` |
| `flow.dev` | [软件开发与交付](modules/10-development.md) | `step=continuity/change/test/review/host/release/deploy/github/contract/profile` |
<!-- capabilities:end -->

按[流程声明](assets/capabilities.json)选择当前节点。下列示例从本 Skill 根目录调用[只读加载器](../conventions/scripts/runtime/load_capability.py)，相互独立。表中 `/` 表示任选其一。

```text
python -B ../conventions/scripts/runtime/load_capability.py flow.product:stage=admit
python -B ../conventions/scripts/runtime/load_capability.py flow.drama:stage=4 film.performance
python -B ../conventions/scripts/runtime/load_capability.py "flow.drama:stage=5,branch=video" "media.video.prompt:platform=h3,mode=base"
python -B ../conventions/scripts/runtime/load_capability.py "flow.asset:stage=3,branch=recover"
python -B ../conventions/scripts/runtime/load_capability.py flow.dev:step=test
```

## 节点选择

- 视频与 3D：省略 `stage` 时仅读流程与专项规约。新建或续作先选 `stage=admit`，核实后按实际阶段接入。写入前须核对 `rules.project` 全文。
- 产品视频①：需广告策略时加 `strategy=true`。视频⑦默认复核视频提示词；合成、剪辑方案或质检分别选 `branch=placement`、`edit` 或 `qc`。产品视频 B 路线另有跟踪 `tracking` 和合成检查 `gates`。
- 视频⑤：`branch=image` 仅关键帧编译，`video` 仅视频稿，`handoff` 同时核对两种稿件。省略时产品视频默认关键帧，短剧与 MV 默认两种稿件。涉及短剧或 MV 视频时保留声音约束；单项交稿不代表整阶段通过。
- 3D ②：默认图像制作。仅检查输入用 `validate`，元素提取用 `extract`，双视图用 `dual-view`，已有拼图切分用 `split`。
- 3D ③：默认仅定位路线，原生制作选 `blender`，生成规划选 `plan`。原任务单查用 `status`，缺 ID 只读核对用 `reconcile`，恢复等待用 `recover`。另获授权后分别选 `download` 或 `convert`；技术检查用 `review`。新建模型另按[模型入口](../model-generation/SKILL.md)核实输入和费用。
- 软件开发：省略 `step` 时加载开发入口、[开发主流程](modules/development/00-development-workflow.md)及公共和软件规约。长期项目接手用 `step=continuity`，变更和审查按需复核方向。正式部署前用 `step=deploy`；读取资料不授予部署权限。
- 结项复盘：使用 `flow.review`。需要复核存储时加 `retention=true`。复盘仅返回检查结论，不触发续作。

## 节点调用

1. 每批只选一个流程节点，可细化已选方法或追加声明允许的专业能力。分流、接入、开发与结项复盘不混入制作。已知资产任务 ID 时可使用[任务定位](references/shared/asset-routing-contract.md)。`--plan` 仅返回依赖和预算；超限时按依赖分步读取，不得省略必需规约。
2. 根据返回结果进入下一节点、转入指定分支或返回受影响节点。缺少必要输入、授权或结论时，暂停该节点。
3. 子任务完成后，结果返回所属流程。视频内的 3D 任务沿用视频主状态，不另建项目状态。
4. 工具不可用时，先核对[公共保护](../conventions/modules/01-guard.md)与[专项规约](../conventions/SKILL.md)，再按上表的手动入口读取节点及专业方法。不得跳过宿主要求的 Skill 加载。

## 执行限制

- 管线仅规定调用顺序、条件和去向。检查判据由[规约](../conventions/SKILL.md)或项目规格规定；操作步骤由相应专业能力提供。
- 主 Agent 负责整合和验收。需要子代理时，应遵守[公共约定](../conventions/modules/00-common.md)。
- 复盘不得启动制作。用户声明结项、人工交付和 Agent 阶段验收应分别记录。
