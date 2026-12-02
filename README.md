# SI-Harness Skills

面向影视、3D 与图像／视频制作的 Agent Skill 套件，也包含通用工程规约和开发工作流。这里是 **成品 Skill 的公开发布仓库**：规约定义工作边界，管线组织阶段和验收，专业 Skill 提供实际方法。

A modular Agent skill suite for film, 3D, and media production, with shared project conventions and development workflows.

## 六个入口

| Skill | 用途 |
|---|---|
| [conventions](conventions/SKILL.md) | 项目目录、命名、状态、证据和恢复约定；区分制作项目与开发项目。 |
| [pipelines](pipelines/SKILL.md) | 开发、视频、独立 3D／场景与结项复盘的流程和验收。 |
| [film-design](film-design/SKILL.md) | 导演、分镜、美术、空间调度、表演、电影风格和广告设计。 |
| [blender](blender/SKILL.md) | Blender 建模、资产制作、场景还原、相机跟踪和合成。 |
| [media-generation](media-generation/SKILL.md) | 图像／视频提示词编译、图像制作、加工和受控修复。 |
| [model-generation](model-generation/SKILL.md) | 生成式 3D 的输入准备、任务恢复、下载和模型技术记录。 |

## 如何使用

1. 克隆或下载本仓库。每个包含 `SKILL.md` 的顶层目录是一个独立入口；不要把整仓当成单个 Skill 导入。
2. 按你的宿主说明导入需要的 Skill，保留其内部相对路径。若要使用跨 Skill 的引导和完整流程，导入全部六个目录并保持它们并列。
3. 按任务加载入口：例如「把这段剧本拆成镜头表」用 `film-design`；「按已确定的分镜编写视频提示词，不提交生成」用 `media-generation`。

## 发布范围

仓库只保留成品 Skill、随包资源及本页导航，不包含开发工作区、安装器、私有素材、本机配置或凭据。实际生成、渲染和付费操作需要适用的工具、权限与用户授权；文档或离线检查通过不等于各平台、模型和作品效果都经过验证。

[第三方声明](media-generation/references/third-party-notices.md)仅适用于相应的上游材料，不是整个仓库的许可证。
