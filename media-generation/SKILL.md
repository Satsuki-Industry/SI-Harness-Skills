---
name: media-generation
description: 用于图像与视频提示词编译、生成、图像加工、元素提取、正侧视图制作及受控修复。影视设计由 film-design 负责，生成式 3D 由 model-generation 负责。
---

# 图像与视频制作

## 适用范围

依据已确认的设计、产品资料和参考用途，选择与交付目标对应的模块。提示词交稿与实际生成属于不同任务。

预演（选装 `blender/references/production/workshop/previs.md`）用于视频引导时先核对平台是否接收该类控制输入。导演审片版不能直接当生成母版，代理色块不定义角色外观；没有相应接口时只提取已批准的时空约束，不上传预演。

## 能力选择

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `media.video.prompt` | [视频提示词编译](modules/prompting/00-entry.md) | `platform=seedance/h3`；`mode=base/first-frame/last-frame/first-last-frame/ref2va`；`audio=true/false`；`continuity=true/false` |
| `media.image.prompt` | [图像提示词编译](modules/prompting/00-entry.md) | `target*=general/keyframe/repair`；`platform=gpt-image` |
| `media.prompt.review` | [提示词诊断与压缩](modules/prompting/00-reasoning.md) | — |
| `media.image.validate` | [图像输入检查](modules/images/01-input-validation.md) | — |
| `media.image.generate` | [图像制作与概念方案](modules/images/10-image-production.md) | — |
| `media.image.extract` | [独立元素提取](modules/images/11-element-extraction.md) | — |
| `media.image.dual-view` | [正侧视图制作](modules/images/12-dual-view.md) | — |
| `media.image.split` | [已有网格图切分](modules/images/12-dual-view.md) | — |
| `media.image.repair` | [既有图像的受控修复](modules/repair/00-entry.md) | — |
<!-- capabilities:end -->

## 按需加载

任务明确且允许执行本地命令时，在本 Skill 根目录调用[共用只读加载器](../conventions/scripts/runtime/load_capability.py)，一次取得当前节点所需的正文。无需先查询目录或逐层读取。无 Python 3.10+ 或命令不可用时，先核对[公共保护](../conventions/modules/01-guard.md)，再读取表中链接及必要依赖。图像输入、制作、提取与双视图均适用[资产输入规约](../asset-contracts/references/production/asset-input-contract.md)。

```text
python -B ../conventions/scripts/runtime/load_capability.py "media.video.prompt:platform=seedance,mode=first-last-frame,audio=true"
python -B ../conventions/scripts/runtime/load_capability.py "media.image.prompt:target=keyframe,platform=gpt-image" media.image.generate
```

1. 每个参数为一个能力请求。`/` 表示任选其一，`*` 不写入命令。平台未指定时省略 `platform`。图像目标必填。仅编译修复稿用 `target=repair`，实际修复诊断用 `media.image.repair`。
   - `first-frame` 仅首帧，`last-frame` 仅尾帧，`first-last-frame` 首尾双帧。H3 对应 I2VA、L2VA、FL2VA；文本 T2VA 用 `base`，全参考用 H3 专属的 `ref2va`。原 `base` 仍可查基础规范，不得据此推定未说明的帧职责。加载方法不证明平台支持该输入。
   - 声音和续接仅补充内容约束，不选择平台。读取 `resources[].text`；`--plan` 与已复用资源不返回正文。
2. 顺序读取 `resources`，共享正文每批只返回一次。仅当完整正文在当前上下文仍可见时，才可用 `--seen <sha256>` 逐份复用，或用 `--reuse-stdin` 从标准输入传入同任务上一份完整的 UTF-8 JSON 响应。不可传计划、摘要或已省略正文的增量。换会话、压缩或不确定时重新加载。
3. 一次最多请求 16 项，完整返回包上限为 60,000 字节，可用 `--max-bytes` 调低。超限时先用 `--plan` 核对 `over_budget`。按[预算规则](modules/prompting/00-entry.md#4-复核与资料预算)分别统计规约、H3 平台契约及专业参考；提示词任务累计最多两份专业参考。复用与手动读取也须计数，不得通过拆批绕过限制。缺少必需正文时暂停。
4. 路径相对各入口的共同父目录。能力索引使用 `--catalog` 查询，声明见[能力清单](assets/capabilities.json)。图像检查从[空白记录](assets/image/review-log.blank.json)开始，按[字段说明](references/image/output-schemas.md)填写。[历史示例](assets/image/review-log.template.json)仅供查阅，不作新记录。

## 执行限制

1. 仅要求提示词时，不得提交生成任务。执行前应核实模型、参考输入、通道能力及费用授权；结果未知时应查询原任务 ID，不得重复提交。
2. 检查记录应以实际产物为准。不得预填通过结论，不得以生成结果证明未知几何结构。
3. 设计变更转交 film-design（选装 `film-design/SKILL.md`），原生三维加工转交 blender（选装 `blender/SKILL.md`）。项目记录遵循 [conventions](../conventions/SKILL.md)，阶段结果返回所属管线（选装 `pipelines/SKILL.md`）。
4. 加载器只返回资料，不执行工具、不取得授权、不改变阶段。批量读取不允许并发生图。制作前另核实真实输入、适用规约、通道与授权。宿主要求加载相关 Skill 时不得省略。

标有“选装”的资料按所选任务查阅。对应分支缺少必需能力时暂停该分支，不静默替换方法。
