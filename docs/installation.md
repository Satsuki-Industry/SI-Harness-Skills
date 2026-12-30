# 独立安装、组合与旧版迁移

[返回首页](../README.md) · [目录和依赖表](../README.md#功能地图) · [从旧版迁移](#从旧版迁移) · [旧路径对照](#旧路径对照) · [恢复](#恢复)

每个技能是一个内含 `SKILL.md` 的目录。下面的“根目录”指这些目录的共同上级。先在宿主发现范围外准备空白副本。整个过程无须修改软件项目或制作项目中的文件。

## 选择需要的目录

每行已包含必需的目录。合并多行时，共用目录只取一次。需要完整目录，包括子目录、模板、声明、脚本和第三方声明。不要只复制 `SKILL.md`。

| 要做的工作 | 完整目录集合 | 代表性请求 |
|---|---|---|
| 只读接手、核对授权 | `conventions` | `rules.common:handoff=true` |
| 软件开发或评估外部方法 | `conventions`、`software-engineering` | `flow.dev:step=continuity` |
| 软件开发兼做分镜设计 | `conventions`、`software-engineering`、`film-design` | 分别查开发和分镜 |
| 只做影视设计 | `conventions`、`film-design` | `film.directing:mode=shots` |
| 制作工程复盘 | `conventions`、`production-projects` | `flow.review` |
| 只评估资产路线 | `conventions`、`asset-contracts` | `rules.asset-analysis` |
| 视频策划与镜头统筹 | `conventions`、`production-projects`、`film-design`、`pipelines` | `flow.shots` |
| 独立三维资产规划 | `conventions`、`production-projects`、`asset-contracts`、`asset-workflows` | `flow.asset:stage=1` |
| 图像与视频生成 | `conventions`、`asset-contracts`、`media-generation` | `media.image.validate` |
| 生成式三维 | `conventions`、`asset-contracts`、`model-generation` | `model.review` |

**安装依赖和执行条件分开核对。** 例如制作产品视频时，先按视频策划一行取包。若还要生成背景，追加 `asset-contracts` 和 `media-generation`。只在分镜阶段用不到这两个目录。需要用到时还须确认素材权利、可用服务和费用授权。视频中的三维任务沿用原来的镜头和项目状态。

## 首次组装

1. 先选定一个公开提交并记下提交号。可以在 GitHub 的提交页打开对应文件树，从 Code 下载 ZIP 并解压到空目录。也可在干净的 Git 副本中按下例导出。避免从会变化的分支逐个下载文件。
2. 在一个新目录中并列放置表内所选目录。以软件开发为例，应能直接看到 `conventions/SKILL.md` 和 `software-engineering/SKILL.md`。不必把文档目录或 Git 元数据装进宿主。
3. 在该目录执行下方自查。通过后，按所用宿主的本地技能说明把同一组目录接入隔离测试配置。确认用户级、项目级、插件或其他发现路径中没有同名旧入口，刷新后新开会话，核对宿主实际读取的文件位置。无法确认来源时先留在离线检查阶段。

### 可选的 Git 导出

在已核对来源的本仓库副本根目录执行。先确认输出文件尚不存在。第一条记录版本，第二条只打包该提交中的软件组合，不带历史或工作区改动。解压到空目录后再自查。其他组合把命令末尾的目录名换成上表对应集合即可。

```shell
git rev-parse HEAD
git archive --format=zip --output=../si-software.zip HEAD conventions software-engineering
```

## 验收所选组合

以下为软件组合的检查，需 Python 3.10+。其他组合将 `--plan` 后的请求换成上表中的一个。按需检查专用工具的额外依赖。

```shell
python -B -X utf8 conventions/scripts/runtime/load_capability.py --check
python -B -X utf8 conventions/scripts/runtime/load_capability.py --plan "flow.dev:step=continuity"
```

- 只装软件时，本版应有 13 个能力。预览应包含软件项目方向说明和 `software-engineering/scripts/development/project_context.py`。`over_budget` 应为空。可以再试一句「继续上次的导入器，只读核对下一步」，让助手指出实际依据和未确认项。
- 复制本版全部公开目录时，应有 57 个能力、33 个别名，`missing_owners` 仅含 `blender`。`--check-suite` 要求登记的所有能力提供者到齐，本版预期会拒绝。已移出的[专业及原因](../README.md#版本与来源)仍保留名称，防止其他技能代答。
- **先核来源，再看数量。** 同名旧模块混入后，即便数字相同，内容也可能不同。曾在隔离副本中混入旧 Blender，完整性检查反而显示全部到齐。看到这个结果时，应先找出多余来源，重新从同一提交组装。
- 如需核对字节，可在首次接入前用本地目录比较工具逐项对照干净解压目录。检查相对路径、是否缺文件或多文件、文件内容和换行。只在已授权、未含私人数据的目录内做比较。`--check` 只检查登记关系和部分资源，不能代替逐文件比对、宿主加载或真实任务验证。

## 从旧版迁移

旧版常见组合是 `conventions` 与 `pipelines` 共管多个流程。现在前者是公共核心，后者只编排视频。**以前用这两个目录开发软件的用户，改取同一新版的 `conventions` 和 `software-engineering`。** 有视频任务才按上表加回新版视频组合。

1. **盘点。** 记录当前提交、受管技能、实际来源、调用脚本、在途任务、改过的文件和本机档案。检查不同发现根中是否有同名入口。不能判断归属时保留原件，另建测试根。
2. **备份。** 先正常保存并结束相关任务，确认替换期间没有进程使用或写入目标目录。在发现范围外保留可恢复的旧组合、必要的本机设置和人工改动。保留第三方技能原位。未完成的旧升级或恢复先按原流程处理。
3. **重组。** 重新从目标提交取齐所需目录，按上节离线验收。不要往旧目录叠加复制，不混用新旧加载器、声明和模板。备份名即便带有 `-old`，若仍处于发现根也可能被加载。
4. **改调用方。** 核对快捷方式、项目说明、自动任务和手写命令。按下表改路径并核实工作目录。既有项目、人工素材、状态中的历史标识以及采用记录无需批量改名。不要把 `*.local.md` 随包分发。确有本地设置时按用途核对兼容性，经确认后单独保留。
5. **切换和复测。** 先在隔离配置使用新组合。实际替换时，只处理确认属于这套技能的目录，确保旧副本已经退出发现范围。重开会话后复核来源，重放一项常用任务和一项不应执行的请求。以软件组合为例，接手预览应成功，视频请求应明确缺件，不能调用旧版视频流程。

### 增加或移除领域

在新目录从同一提交重建想要的组合，再整体切换。软件开发增加分镜只多一个 `film-design`。如果还在使用视频管线，就不能单独去掉影视设计。媒体生成和生成式三维共用 `asset-contracts`，移走其中一项时先检查另一项仍需要什么。跨版本更新时，把所有保留的包一起重建。

## 恢复

校验异常、来源不明、原有行为改变或发现私人改动时，先停止切换。保留新副本和试用期间的人工增量，停用新组合。对仍获准使用的旧组合，恢复原来的整个版本及对应设置。无法安全恢复时保持停用，保留证据。重新确认入口、版本及一项原有任务。不要覆盖后来产生的项目文件，也不要从历史附件补入当前缺授权的专业。

## 旧路径对照

共用加载器仍在 `conventions/scripts/runtime/load_capability.py`。旧媒体脚本仅作转发。下表均相对于技能根目录，路径迁移不会替你修改脚本。

| 原用途或位置 | 新位置 |
|---|---|
| `conventions/scripts/development/project_context.py` | [软件接手、定位与复核](../software-engineering/scripts/development/project_context.py) |
| `conventions/scripts/development/` 下的任务依赖和候选交付 | [task_dependencies.py](../software-engineering/scripts/development/task_dependencies.py) · [resource_guard.py](../software-engineering/scripts/development/resource_guard.py) |
| `pipelines/scripts/development/` 的清单工具 | [check_development_contract.py](../software-engineering/scripts/development/check_development_contract.py) · [workflow_contract.py](../software-engineering/scripts/development/workflow_contract.py) |
| `conventions/scripts/production/` 的状态、工作区和保留检查 | `production-projects/scripts/production/` |
| `pipelines/scripts/video/inspect_completed_project.py` | [制作复盘](../production-projects/scripts/video/inspect_completed_project.py) |
| `pipelines/scripts/video/inspect_asset_context.py` | [资产上下文](../asset-workflows/scripts/video/inspect_asset_context.py) |
| `pipelines/scripts/shared/resolve_asset_route.py` | [资产路线](../asset-workflows/scripts/shared/resolve_asset_route.py) |

<details>
<summary>展开全部迁移文件，按旧路径搜索</summary>

| 旧路径 | 本版文件 |
|---|---|
| `conventions/assets/development/continuity.example.json` | [software-engineering/assets/development/continuity.example.json](../software-engineering/assets/development/continuity.example.json) |
| `conventions/assets/production/templates/brief.md.template` | [production-projects/assets/production/templates/brief.md.template](../production-projects/assets/production/templates/brief.md.template) |
| `conventions/assets/production/templates/decisions.md.template` | [production-projects/assets/production/templates/decisions.md.template](../production-projects/assets/production/templates/decisions.md.template) |
| `conventions/assets/production/templates/pipeline_state.md.template` | [production-projects/assets/production/templates/pipeline_state.md.template](../production-projects/assets/production/templates/pipeline_state.md.template) |
| `conventions/assets/production/templates/project_readme.md.template` | [production-projects/assets/production/templates/project_readme.md.template](../production-projects/assets/production/templates/project_readme.md.template) |
| `conventions/assets/production/templates/project_spec.md.template` | [production-projects/assets/production/templates/project_spec.md.template](../production-projects/assets/production/templates/project_spec.md.template) |
| `conventions/assets/production/templates/qc_gate_record.md.template` | [production-projects/assets/production/templates/qc_gate_record.md.template](../production-projects/assets/production/templates/qc_gate_record.md.template) |
| `conventions/assets/production/templates/qc_scorecard_index.md.template` | [production-projects/assets/production/templates/qc_scorecard_index.md.template](../production-projects/assets/production/templates/qc_scorecard_index.md.template) |
| `conventions/modules/20-production-projects.md` | [production-projects/modules/20-production-projects.md](../production-projects/modules/20-production-projects.md) |
| `conventions/modules/30-software-projects.md` | [software-engineering/modules/30-software-projects.md](../software-engineering/modules/30-software-projects.md) |
| `conventions/references/development/10-change.md` | [software-engineering/references/development/10-change.md](../software-engineering/references/development/10-change.md) |
| `conventions/references/development/20-testing.md` | [software-engineering/references/development/20-testing.md](../software-engineering/references/development/20-testing.md) |
| `conventions/references/development/30-host-integration.md` | [software-engineering/references/development/30-host-integration.md](../software-engineering/references/development/30-host-integration.md) |
| `conventions/references/development/40-release-recovery.md` | [software-engineering/references/development/40-release-recovery.md](../software-engineering/references/development/40-release-recovery.md) |
| `conventions/references/development/change-protocol.md` | [software-engineering/references/development/change-protocol.md](../software-engineering/references/development/change-protocol.md) |
| `conventions/references/development/execution-contract.md` | [software-engineering/references/development/execution-contract.md](../software-engineering/references/development/execution-contract.md) |
| `conventions/references/development/github-operations.md` | [software-engineering/references/development/github-operations.md](../software-engineering/references/development/github-operations.md) |
| `conventions/references/development/project-continuity.md` | [software-engineering/references/development/project-continuity.md](../software-engineering/references/development/project-continuity.md) |
| `conventions/references/development/skill-and-plugin-profiles.md` | [software-engineering/references/development/skill-and-plugin-profiles.md](../software-engineering/references/development/skill-and-plugin-profiles.md) |
| `conventions/references/development/task-coordination.md` | [software-engineering/references/development/task-coordination.md](../software-engineering/references/development/task-coordination.md) |
| `conventions/references/production/3d-asset-conditions.md` | [asset-workflows/references/production/3d-asset-conditions.md](../asset-workflows/references/production/3d-asset-conditions.md) |
| `conventions/references/production/asset-input-contract.md` | [asset-contracts/references/production/asset-input-contract.md](../asset-contracts/references/production/asset-input-contract.md) |
| `conventions/references/production/engineering-retention.md` | [production-projects/references/production/engineering-retention.md](../production-projects/references/production/engineering-retention.md) |
| `conventions/references/production/product-video-conditions.md` | [pipelines/references/production/product-video-conditions.md](../pipelines/references/production/product-video-conditions.md) |
| `conventions/references/production/review-conditions.md` | [production-projects/references/production/review-conditions.md](../production-projects/references/production/review-conditions.md) |
| `conventions/references/production/shared-video-conditions.md` | [pipelines/references/production/shared-video-conditions.md](../pipelines/references/production/shared-video-conditions.md) |
| `conventions/references/production/video-conditions.md` | [pipelines/references/production/video-conditions.md](../pipelines/references/production/video-conditions.md) |
| `conventions/scripts/development/project_context.py` | [software-engineering/scripts/development/project_context.py](../software-engineering/scripts/development/project_context.py) |
| `conventions/scripts/development/resource_guard.py` | [software-engineering/scripts/development/resource_guard.py](../software-engineering/scripts/development/resource_guard.py) |
| `conventions/scripts/development/task_dependencies.py` | [software-engineering/scripts/development/task_dependencies.py](../software-engineering/scripts/development/task_dependencies.py) |
| `conventions/scripts/production/audit_reachability.py` | [production-projects/scripts/production/audit_reachability.py](../production-projects/scripts/production/audit_reachability.py) |
| `conventions/scripts/production/plan_retention.py` | [production-projects/scripts/production/plan_retention.py](../production-projects/scripts/production/plan_retention.py) |
| `conventions/scripts/production/schemas/3d-asset.json` | [production-projects/scripts/production/schemas/3d-asset.json](../production-projects/scripts/production/schemas/3d-asset.json) |
| `conventions/scripts/production/schemas/music-video.json` | [production-projects/scripts/production/schemas/music-video.json](../production-projects/scripts/production/schemas/music-video.json) |
| `conventions/scripts/production/schemas/product-video.json` | [production-projects/scripts/production/schemas/product-video.json](../production-projects/scripts/production/schemas/product-video.json) |
| `conventions/scripts/production/schemas/short-drama.json` | [production-projects/scripts/production/schemas/short-drama.json](../production-projects/scripts/production/schemas/short-drama.json) |
| `conventions/scripts/production/schemas/tracker-test.json` | [production-projects/scripts/production/schemas/tracker-test.json](../production-projects/scripts/production/schemas/tracker-test.json) |
| `conventions/scripts/production/validate_state.py` | [production-projects/scripts/production/validate_state.py](../production-projects/scripts/production/validate_state.py) |
| `conventions/scripts/production/workspace_scope.py` | [production-projects/scripts/production/workspace_scope.py](../production-projects/scripts/production/workspace_scope.py) |
| `pipelines/assets/development/change-brief.md.template` | [software-engineering/assets/development/change-brief.md.template](../software-engineering/assets/development/change-brief.md.template) |
| `pipelines/assets/development/development-contract.template.json` | [software-engineering/assets/development/development-contract.template.json](../software-engineering/assets/development/development-contract.template.json) |
| `pipelines/assets/shared/asset-task-routes.json` | [asset-workflows/assets/shared/asset-task-routes.json](../asset-workflows/assets/shared/asset-task-routes.json) |
| `pipelines/assets/video/3d-asset/asset_brief.md.template` | [asset-workflows/assets/video/3d-asset/asset_brief.md.template](../asset-workflows/assets/video/3d-asset/asset_brief.md.template) |
| `pipelines/assets/video/3d-asset/gates.json.template` | [asset-workflows/assets/video/3d-asset/gates.json.template](../asset-workflows/assets/video/3d-asset/gates.json.template) |
| `pipelines/assets/video/3d-asset/pipeline_state.md.template` | [asset-workflows/assets/video/3d-asset/pipeline_state.md.template](../asset-workflows/assets/video/3d-asset/pipeline_state.md.template) |
| `pipelines/modules/10-development.md` | [software-engineering/modules/10-development.md](../software-engineering/modules/10-development.md) |
| `pipelines/modules/30-3d-assets.md` | [asset-workflows/modules/30-3d-assets.md](../asset-workflows/modules/30-3d-assets.md) |
| `pipelines/modules/development/00-development-workflow.md` | [software-engineering/modules/development/00-development-workflow.md](../software-engineering/modules/development/00-development-workflow.md) |
| `pipelines/modules/development/10-change.md` | [software-engineering/modules/development/10-change.md](../software-engineering/modules/development/10-change.md) |
| `pipelines/modules/development/20-testing.md` | [software-engineering/modules/development/20-testing.md](../software-engineering/modules/development/20-testing.md) |
| `pipelines/modules/development/30-host-integration.md` | [software-engineering/modules/development/30-host-integration.md](../software-engineering/modules/development/30-host-integration.md) |
| `pipelines/modules/development/40-release-recovery.md` | [software-engineering/modules/development/40-release-recovery.md](../software-engineering/modules/development/40-release-recovery.md) |
| `pipelines/modules/shared/80-completed-review.md` | [production-projects/modules/shared/80-completed-review.md](../production-projects/modules/shared/80-completed-review.md) |
| `pipelines/references/development/execution-contract.md` | [software-engineering/references/workflow/execution-contract.md](../software-engineering/references/workflow/execution-contract.md) |
| `pipelines/references/development/github-operations.md` | [software-engineering/references/workflow/github-operations.md](../software-engineering/references/workflow/github-operations.md) |
| `pipelines/references/development/skill-and-plugin-profiles.md` | [software-engineering/references/workflow/skill-and-plugin-profiles.md](../software-engineering/references/workflow/skill-and-plugin-profiles.md) |
| `pipelines/references/shared/asset-method-selection.md` | [asset-workflows/references/shared/asset-method-selection.md](../asset-workflows/references/shared/asset-method-selection.md) |
| `pipelines/references/shared/asset-routing-contract.md` | [asset-workflows/references/shared/asset-routing-contract.md](../asset-workflows/references/shared/asset-routing-contract.md) |
| `pipelines/references/video/3d-asset/acceptance.md` | [asset-workflows/references/video/3d-asset/acceptance.md](../asset-workflows/references/video/3d-asset/acceptance.md) |
| `pipelines/scripts/development/check_development_contract.py` | [software-engineering/scripts/development/check_development_contract.py](../software-engineering/scripts/development/check_development_contract.py) |
| `pipelines/scripts/development/workflow_contract.py` | [software-engineering/scripts/development/workflow_contract.py](../software-engineering/scripts/development/workflow_contract.py) |
| `pipelines/scripts/shared/resolve_asset_route.py` | [asset-workflows/scripts/shared/resolve_asset_route.py](../asset-workflows/scripts/shared/resolve_asset_route.py) |
| `pipelines/scripts/video/inspect_asset_context.py` | [asset-workflows/scripts/video/inspect_asset_context.py](../asset-workflows/scripts/video/inspect_asset_context.py) |
| `pipelines/scripts/video/inspect_completed_project.py` | [production-projects/scripts/video/inspect_completed_project.py](../production-projects/scripts/video/inspect_completed_project.py) |

</details>

## 本版离线验收

用当前分发的技能目录组合，按声明补齐依赖。511 种非空选择合并为 74 种不同的实际目录集合，逐一在隔离根核对。381 次已安装领域的代表请求与本版全部公开目录的结果一致，359 次缺席领域的请求均被拒绝。该对照覆盖入口、链接、工具位置和选定的调用，不代表所有业务分支、宿主自动发现、外部服务或成片质量已经验证。
