---
name: film-design
description: 用于影视文案、导演与分镜、美术、场景布局、表演、电影风格、关键帧设计及 TVC 广告策略。适用于短剧、MV、广告与单幅画面，支持三渲二风格及镜头连续性分析。
---

# 影视设计

## 适用范围

依据剧本、需求说明或已确认资产，制定可执行的设计方案。单项任务仅调用对应模块；综合任务按设计依赖选用模块。资源路径以本 Skill 为基准，Markdown 链接以所在文件为基准。

## 能力选择

<!-- capabilities:start -->
| 能力 ID | 任务与手动入口 | 选项（* 必填） |
|---|---|---|
| `film.directing` | [导演、调度与分镜](modules/10-directing.md) | `mode=analysis/beats/book/shots/keyframe/motion/continuity/sound/edit/qc/repair` |
| `film.art-direction` | [美术与资产母版](modules/20-art-direction.md) | `reference=true` |
| `film.spatial-layout` | [空间、机位与轴线](modules/30-spatial-layout.md) | `views=true` |
| `film.performance` | [情绪与表演](modules/40-performance.md) | `crying=true`；`animal=true`；`taxonomy=true` |
| `film.cinematic-style` | [电影风格与关键帧](modules/50-cinematic-style.md) | `lookup=true`；`card=east-asian-period/period-pastoral/speculative-surreal/stylized-rendering/urban-observation/youth-memory` |
| `film.commercial` | [TVC 策略与广告分镜](modules/60-commercial.md) | `brief=true`；`storyboard=true`；`review=true` |
| `film.coordination` | [镜头交接与连续性复核](references/directing/video-shot-coordination.md) | — |
<!-- capabilities:end -->

## 组合读取

已确认任务时可在本 Skill 根目录使用[共用只读加载器](../conventions/scripts/runtime/load_capability.py)，无需先查询索引。每个能力为一个参数，`/` 表示可选值。下例分别用于单镜综合设计和正式镜头表交接：

```text
python -B ../conventions/scripts/runtime/load_capability.py film.directing film.spatial-layout film.performance film.cinematic-style
python -B ../conventions/scripts/runtime/load_capability.py "film.directing:mode=shots" film.coordination
```

1. 仅加载尚需判断的专业。已确认的剧本、空间、表演、风格与母版应直接作为输入。单镜简案无需镜头表；正式分镜表用 `mode=shots`，仅复核交接时用 `film.coordination`，不创建项目状态。
2. 哭戏、动物表演须分别选 `crying=true`、`animal=true`，两者同时适用时用逗号组合。需要风格检索时选 `lookup=true`；已知分类时直接选 `card`，含索引和对应分类。TVC 完整项目、编写分镜、审查分别选 `brief=true`、`storyboard=true`、`review=true`。按模块规定补读必要专项。
3. 正文超限时使用 `--plan` 核对体量，按实际阶段分组。仅在完整正文仍可见时，才可用 `--seen <sha256>` 复用。无 Python 3.10+ 或加载器时，先核对[公共保护](../conventions/modules/01-guard.md)，再通过表中链接手动读取。镜头交接须核对统筹与返工（选装 `pipelines/references/production/video-conditions.md#统筹与返工`），按任务补充[参考风格分析](references/asset-style-reference-library.md)等资料。
4. [能力声明](assets/capabilities.json)用于生成上表。原[任务定位器](scripts/resolve_design_route.py)及[路由表](assets/design-routes.json)仍可按原任务 ID 查询文件。旧名称仅作查询别名；两种工具均不负责自然语言分类或项目写入。

## 专业衔接

- 设计已确认且仅需提示词时，直接调用媒体入口（选装 `media-generation/SKILL.md`）的 `media.image.prompt:target=keyframe` 或 `media.video.prompt`，不重复加载设计模块。手动读取时按提示词编译（选装 `media-generation/modules/prompting/00-entry.md`）和推演要求（选装 `media-generation/modules/prompting/00-reasoning.md`）执行；图像关键帧另用关键帧编译（选装 `media-generation/modules/prompting/30-image-keyframe.md`）。E/F 模式和动作示例只约束设计，不决定平台格式。先核对宿主要求的相关 Skill，不得用资料包代替必要的入口加载。
- 概念图、资产图及双视图调用图像制作（选装 `media-generation/SKILL.md`）；伪细节和空间缺陷调用受控修复（选装 `media-generation/modules/repair/00-entry.md`）。原生建模、跟踪、合成与渲染调用 Blender（选装 `blender/SKILL.md`）；生成式建模调用模型生成（选装 `model-generation/modules/20-3d-generation.md`）。
- 项目记录遵循制作工程规约（选装 `production-projects/modules/20-production-projects.md`）。镜头队列交由镜头统筹流程（选装 `pipelines/modules/video/70-shot-coordination.md`）编排；产品视频的检查条件见专项规约（选装 `pipelines/references/production/product-video-conditions.md`）。

## 执行限制

1. 用户指定的画幅、风格、版本及已确认的人工成果应予保留。记录缺失不得作为重做依据。设计冲突应列明影响范围，未经批准不得变更镜头目的、身份、场景布局或连续性。
2. 仅在需要设计传播目标、卖点或露出策略时调用广告模块。短剧或 MV 中出现产品不构成调用依据。
3. 设计任务不自动启动子代理、生成、渲染或剪辑。设计交付、技术检查、实际效果与用户验收应分别记录，历史检查结果不得用于本次验收。

标有“选装”的资料按所选任务查阅。对应分支缺少必需能力时暂停该分支，不静默替换方法。
