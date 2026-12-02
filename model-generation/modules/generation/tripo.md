# Tripo 官方 CLI 服务适配

使用官方 `tripo-cli`，直接处理文本/单图/多视图生成、转换、任务查询和下载恢复。不维护自建REST客户端，也不依赖Blender插件；不要另起HTTP封装、自动退回旧SDK或启用另一个Agent。

## 先确认当前动作

- 已有task_id：直接查询/等待/下载该任务，不重做分析、不生成新任务。命令见下方只读与恢复示例。
- 新生成、转换、贴图或其他处理：先确认用户已有授权覆盖对象、通道、参数、费用和重试；覆盖时沿用，缺少时补确认。**选择CLI不是生成付费授权**。
- 无授权、巡检、探测或回归：只允许版本/帮助、明确只读查询与受控dry-run；禁止调用任何生成/处理提交、redo、批处理或自动加工链。CLI的`--yes`及非TTY自动确认不是付费护栏；此处没有旧Python客户端的运行时提交硬闸。

## 环境与官方能力

[文档事实] 官方包为`tripo-cli`，命令名为`tripo`；本轮文档基线为0.9.0、Node.js>=20，旧0.7.3探针只作历史证据。先检查实际`tripo --version`及目标命令help；换版本需重验，不自动追latest。模型先用本地`tripo models`核对当前能力、默认值和别名，不强制沿用旧版本号。安装/升级是独立环境动作，不顺带写正式宿主技能库。

0.9.0的PBR默认关闭，预设也一样；需要时明确传`--param pbr=true`并在输出中实际检查材质通道，不能仅凭成功或预览图宣称PBR完整。CLI内部使用官方API服务及API积分，不等于恢复套件自调API。

登录沿用当前CLI账户或安全的TRIPO_API_KEY环境变量；仅需要登录时确认账户站点/ov或cn，不按语言猜。不要输出Key或完整配置。CLI使用API积分，不使用Studio积分。Windows核对原生命令入口或Node包入口，不为运行CLI更改执行策略。本机路径不写入发布正文。

详细命令、版本依据、参数边界见[CLI参考](../../references/generation/tripo-cli.md)；底层概念见[API记录边界](../../references/generation/tripo-api.md)，错误见[故障定位](../../references/generation/troubleshooting.md)。仅加载当前步骤所需官方help/docs，不把官方附带Skill另装为本套件入口。

## 任务查询与恢复

```text
tripo --json --no-open task get <task_id>
tripo --json --no-open task watch <task_id> --download --out <任务输出根>
tripo --json --no-open task get <task_id> --download --out <任务输出根>
```

首次下载使用新版本目录；恢复时先核对已存在文件、下载日志和任务状态，不盲目覆盖已引用产物。自动化始终传明确task_id，不用共享的@last猜对象。等待超时继续查询同一任务；redo是重新生成，不是恢复。失败改参最多1次且受原授权约束；认证/余额问题返回原因，不反复重提。

## 生成输入

- 文本/单图：先完成当前用途的输入检查，然后选明确的generate子命令与模型/参数；不强制先出概念图或双视图。
- 多视图：同物体、合格的2–4张图，包含front和真实侧别；整张双视图板先切开。CLI按basename关键词识别front/back/left/right，无关键词才按front/left/back/right补位，不能靠物体ID或文件顺序猜侧别。
- 本套件dual切图回执用[视图准备工具](../../scripts/generation/prepare_tripo_views.py)校验哈希并复制为独立新目录内的front.png与left.png/right.png；不直接把通用side.png提交，也不带可能含front/back等词的object_id作为CLI输入文件名。源文件与回执保留不动，准备工具不联网、不执行CLI、不代表视觉通过。
- 其他多视图按真实登记准备精确视图名并逐张核对来源。重复/未知侧别或缺front时阻止提交，不镜像假装另一侧。
- 优先使用确定性generate/model子命令，不默认使用make场景预设、ai或--then；这些可引入模型选择或额外付费任务。确需加工链时逐项确认计划与预算。

## 提交与记录

[源码/API 事实] `--no-wait`是提交后立即返回task_id，**仍然收费**；`--no-download`也不阻止提交。正式授权后可先no-wait保存任务ID，再watch；失去提交响应时保留日志并核对任务/用量，不能重新运行创建命令猜恢复。

CLI负责上传、API适配、轮询和下载。记录stdout/stderr、实际CLI版本、无密钥命令/参数与task_id；下载路径以CLI实际output_dir/files为准，不假定与旧SDK目录相同。原始输出和已引用版本不覆盖，单项任务使用实际传入目录，新项目原始模型归02_PROJ/tripo/；Blender加工走副本。

保留metadata的object_id/source/task_id/type/params/credits_consumed/duration_seconds/files/quality_note等已有字段和历史读取。type按当前业务动作映射为text_to_model/image_to_model/multiview_to_model/convert等旧语义，不用CLI服务端type覆盖旧含义。费用/耗时只有实际证据才填值，缺失标未验证，不用0冒充实测。执行原文与综合记录分开，CLI任务回执不冒充validation_report或视觉质检，也不自动推进项目阶段。

模型必须实际检查文件、贴图、比例/朝向、拓扑和用途；返回通过、失败与未验证项。CLI命令存在、任务success与文件下载均不代表生成质量通过。
