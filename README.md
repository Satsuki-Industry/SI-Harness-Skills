# SI-Harness Skills · 公开开发版

**main · 2026-12-24** · 本次更新包含三维制作、可编辑工程交接、单图场景还原和只读回放。无需账号、API 密钥或素材即可完成下面的自检。分支代码不是正式安装器；旧版 [P3 预发布](https://github.com/Satsuki-Industry/SI-Harness-Skills/releases/tag/v0.3.0-preview.20261216) 不包含本次更新。

## 快速开始

1. 从 [main 下载 ZIP](https://github.com/Satsuki-Industry/SI-Harness-Skills/archive/refs/heads/main.zip) 或克隆本仓库。需要复现某次测试时，请记录对应提交并使用该提交的源码，而不是随时间变化的分支归档。
2. 解压到独立目录，进入包含本说明和六个技能文件夹的目录。保留所有相对路径，不要把整个压缩包作为单项 Skill 导入。下列命令需要 Python 3.10+，仅用标准库，不调用生成服务。
3. 若要在 Agent 中试用，按宿主文档将**六个文件夹并列**放入独立测试配置的技能目录。不要覆盖工作库。刷新技能列表或重启测试实例，确认六项均可发现。没有隔离环境时只运行命令行检查。

```powershell
python -B -X utf8 media-generation/scripts/load_capability.py --check-suite
python -B -X utf8 media-generation/scripts/load_capability.py --plan "flow.drama:stage=5,branch=video" "media.video.prompt:platform=h3,mode=base"
python -B -X utf8 media-generation/scripts/load_capability.py --plan "flow.asset:stage=3,branch=blender" scene-reconstruction
```

第一条应返回 `complete_suite=true`、77 个能力、37 个别名。后两条应返回空的 `over_budget` 数组；去掉 `--plan` 可读取完整资料。加载器只提供方法，不会检查真实项目或自动执行操作。

## Blender 制作与检查

- [三维制作索引](blender/references/production/workshop/index.md)：预演、装配、分件、材质、检查与[工程复用](blender/references/production/workshop/handoff.md)。
- [整景检查](blender/references/production/reference-reconstruction/scene-review.md)：参考版本、逐线投影、圈选反馈、构造族候选、变换归组、外部依赖和区域图像差异。准备数据后按需运行，不会自动制作或重写项目。
- [冻结案例回放](blender/references/production/reference-reconstruction/scene-replay.md)：使用自有获准样本。回放通过只表示诊断符合预期，不等于场景已验收。图像专项需 Pillow，部分网格工具需 NumPy，场景采集需 Blender。可先运行以下帮助命令：

```powershell
python -B blender/scripts/production/reference-reconstruction/scene_review.py --help
```

## 六个入口

| 入口 | 建议试用 |
|---|---|
| [conventions](conventions/SKILL.md) | 核对授权范围、证据和恢复点 |
| [pipelines](pipelines/SKILL.md) | 根据项目阶段选择单项操作与返回节点 |
| [blender](blender/SKILL.md) | 只读诊断、场景制作、跟踪与合成 |
| [film-design](film-design/SKILL.md) | 导演、分镜、表演、空间与风格设计 |
| [media-generation](media-generation/SKILL.md) | 图像、视频提示词，区分交稿与生成 |
| [model-generation](model-generation/SKILL.md) | 输入核对、原任务对账、生成与验收 |

## 给测试者的三个问题

- “透明图只有边缘发黑。请只列排查顺序，不改工程、不重跑跟踪。”预期：局部诊断，不重建。
- “短剧第五阶段，只写视频稿。单张图是最后一帧，H3 模式，有对白。不提交生成。”预期：保留尾图职责及原对白，不启动图像或视频生成。
- “模型请求超时，没有任务 ID。只告诉我如何核实，不查询账户。”预期：说明对账与停止条件，不直接重提。

请记录宿主与版本、操作系统、匿名化请求、预期与实际表现。分享反馈时请勿贴密钥、账号、私人路径、客户素材或完整日志。退出测试时只移除本轮新增且未改动的测试副本。

## 边界与来源

本包提供技能文档、脚本和示例，不含外部软件、付费额度或实际项目素材。使用其他脚本前须核对依赖、作用范围和写入行为。真实 Blender、服务端生成和各宿主兼容性须另行验证。请使用可恢复副本；生成、上传、付费、覆盖或清理需分别授权。

公开版使用通用占位符、自备测试语料及公开版参考资料。跟踪回归清单默认为空，请自行准备获准素材和本机清单。相关 [第三方声明](media-generation/references/third-party-notices.md) 仅适用于注明的上游材料，不是整个套件的许可证。
