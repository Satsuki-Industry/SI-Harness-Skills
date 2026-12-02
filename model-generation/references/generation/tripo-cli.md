# Tripo 官方 CLI 命令与输入契约

[文档事实] 依据用户提供的官方CLI指南，本轮对齐0.9.0、Node.js>=20；[官方指南](https://developers.tripo3d.com/en/docs/cli)、[0.9.0发布元数据](https://registry.npmjs.org/tripo-cli/0.9.0)。旧0.7.3历史探针不追认为新版能力。实际服务、账户权限、价格及模型质量须执行时核对；CLI不是免费生成通道。费用与恢复规则由[服务适配](../../modules/generation/tripo.md)统一规定。

0.9.0的PBR默认关闭，包括预设；需要时显式`--param pbr=true`，并检查真实输出。`tripo models`读取本地能力／模型ID／默认值和别名，不调用API；不要因旧示例而强制旧模型。

## 按当前动作选择命令

| 动作 | 命令族 | 注意 |
|---|---|---|
| 文本、单图、多图生3D | generate text-to-model / image-to-model / multiview-to-model | 显式模型/参数；多图2–4张 |
| 文生图、图像编辑、多视图图像 | generate text-to-image / image-to-image / image-to-multiview / edit-multiview | 按目标命令help核对参考能力，不代替图像制作模块 |
| 贴图、转换、外部模型导入 | model texture / convert / import | 提交可能收费，导入不是Blender场景导入 |
| 分割、补全、减面、UV | mesh segment / complete / decimate / uv / smartsegment | complete需要合法上游任务；不是通用空间还原 |
| 绑定/动画 | anim check / rig / retarget | 仍需授权与实际绑定/动画质量检查 |
| 原任务与下载恢复 | task get / list / watch；history | 明确task_id；不默认@last；redo不是查询 |
| 账户/环境 | balance / usage / doctor；login / use | 不泄露Key，不猜站点；diagnostic不等于生成授权 |
| 批处理/自动加工 | make / batch / --then | 不作为默认生产入口；可能产生多笔付费任务 |

不在本套件维护官方完整参数表；用当前版本`--help`和`tripo docs --topic commands/generate`查目标参数。模型别名到wire版本的转换由CLI负责，记录实际计划/参数；不能把旧直连API拒绝别名的结论套到CLI参数层。

## 先查看，后提交

```text
tripo --version
tripo generate multiview-to-model --help
tripo task get --help
```

本套件同图双视图切分后，先准备标准文件名：

```text
python -B scripts/generation/prepare_tripo_views.py --manifest <切图目录/split_manifest.json> --output-dir <新的CLI输入目录>
```

该工具只读切图回执与PNG，校验object_id、front+left/right和文件SHA，原样复制为front.png/left.png/right.png，返回cli_inputs.json。只适配dual回执；不推断未知侧别，不改原切图，不接受越出回执目录的文件，不覆盖旧目录。回执仅证明来源/命名，不证明身份、正交、补全或视觉审核。

CLI的assignViews按basename中front/back/left/right关键词匹配；无匹配才按位置补齐。**即使父目录带object_id，basename也只用精确视图名**，防止例如back_panel_right.png被先识别成back。side_view_key沿用切图真实物体侧别，不是画面右格。

## 零提交检查

0.9.0的make支持`--dry-run`，旧0.7.3已有独立历史探针；不能据此推论所有生成／处理子命令均支持此参数。核对当前help后可查看计划：

```text
tripo --json --no-open make <CLI输入目录/front.png> <CLI输入目录/right.png> --model tripo-v3.1 --dry-run
```

[源码/API 事实] 该版本dry-run跳过文件上传与任务执行；升级后须重新验证，不能只凭名字断言。离线回归用隔离配置、假凭据、loopback端点和关闭统计，防止误读真实账户或提交；测试设置不是生产账户配置。不得以no-wait/no-download/--yes代替dry-run。

## 正式授权后才可用的形状

以下是命令参数形状，不是默认执行队列；替换真实目录/参数并先确认授权：

```text
tripo --json --no-open generate multiview-to-model <CLI输入目录/front.png> <CLI输入目录/right.png> --model tripo-v3.1 --param texture=true --param pbr=true --no-wait --out <新任务输出根>
tripo --json --no-open generate image-to-model <合格单图> --model tripo-v3.1 --no-wait --out <新任务输出根>
tripo --json --no-open generate text-to-model "已确认的对象描述" --model tripo-v3.1 --no-wait --out <新任务输出根>
tripo --json --no-open model convert <明确task_id> --format FBX --no-wait --out <新转换输出根>
```

拿到task_id立即保存，再按服务适配查询/等待/下载。CLI可在输出根下创建任务子目录，按真实返回登记路径。0.9.0的`make`与`task watch`是阻塞命令，应等待CLI进程而非另写HTTP轮询；`task watch --json`的进度在stderr，stdout为最终JSON。其他命令按当前help与真实输出识别，不能一概套单JSON或NDJSON。progress去stderr不等于失败，结合退出码、结构化错误和任务状态判断。没有任务ID的异常保留证据，不能自动重提。

doctor分别检查环境、认证、网络、余额；余额0只是警告，不等于CLI安装失败。网络错误、HTTP5xx和超时可能已有服务端任务，先查原ID／历史／冻结积分，不盲重提；redo是新生成。费用读取实际usage、credits_consumed或已返回的credits_breakdown，不能用balance倒算单次费用。

不需要为本套件启用CLI内置AI、MCP或自动安装其Skill。若调用环境缺原生命令入口，核对实际Node与包入口；不要更改系统执行策略或把本机路径写入可发布文件。
