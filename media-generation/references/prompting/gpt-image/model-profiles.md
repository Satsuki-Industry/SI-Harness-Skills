# GPT Image 模型与通道核对

**证据类型：官方文档快照，核对日期 2026-10-19；不是本仓库生成实测。** 型号可用性、规格和预览能力会变；实际执行前以当前官方文档及工具 schema 为准。用户指定的型号保持不变，不能为参数方便静默替换。

## 型号差异

下表是 **Images API** 的交接参考，不是任意生图工具都支持的参数表。

| 型号 | 编译与设置边界 |
|---|---|
| `gpt-image-2` | 支持生成/编辑；`quality` 为 `auto/low/medium/high`。省略 `input_fidelity`，输入始终按高保真处理。支持满足约束的自定义 `size`；透明输出处于 preview，须核对执行通道 |
| `gpt-image-2.5-flare`、`gpt-image-2.5-sunburst` | 支持生成/编辑；官方定位分别偏速度、质量。共有 `auto/low/medium/high/xhigh/max` 质量档与自定义尺寸，不能把 `xhigh/max` 套给 2 或 1.x；未从当前接口核实的其他字段一律省略 |
| `gpt-image-1.5`、`gpt-image-1` | 兼容已有提示词；尺寸为 `auto`、`1024x1024`、`1536x1024`、`1024x1536`；质量为 `auto/low/medium/high`。编辑 `input_fidelity` 支持 `low/high`，按实际保真需求交接，不等同输出质量 |
| `gpt-image-1-mini` | 旧工作流兼容；编辑 API 的 `input_fidelity` **仅支持 `low`**，不能照搬 1/1.5 的 `high`。其余规格及停用计划按当前接口核对，不推荐为严格身份保持擅自降级 |
| `chatgpt-image-latest`、ChatGPT、内置工具或第三方“GPT Image” | 别名或产品入口不能证明具体模型与字段支持。保留平台实际名称；只有 schema 明确给出的参数才能交接，不借工具名称声称后台版本 |

旧型号有停用安排；仅为当前兼容使用，不冻结为永远可用的默认值。执行旧任务时查 [官方弃用表](https://developers.openai.com/api/docs/deprecations)。用户要求的是提示词时，不为查参数而阻塞可以完成的通用正文。

## 画幅与文件规格

- 区分**期望画幅**与**真实像素尺寸**，宽在前、高在后。`1536x1024` 是 3:2，不是 16:9。
- 2/2.5 的自定义尺寸需要双边 16 的整数倍、长短边比不超过 3、总像素 655,360–8,294,400；超过 3,686,400 像素的输出按实验能力处理。2.5 的单边上限为 3840。
- 关于 2 的 3840 边界，Cookbook 同页存在“小于 3840”与 `3840x2160` 示例，不能把后者当无条件保证。严格 4K 交付须复核接口；可先交已明确支持且比例正确的规格，不把近似尺寸冒充精确 4K。
- 例：`1536x864` 为精确 16:9，`864x1536` 为精确 9:16，均符合上述 2/2.5 像素约束。只是规格示范，不是所有通道的默认设置。
- 1/1.5 不支持把上述任意尺寸直接当 `size`；目标画幅无法直接输出时，提出由执行端扩图/裁切/后期排版的适配，并保留主体安全区。若硬构图会受损，先解决冲突，不改写用户画幅要求。
- 透明结果使用支持透明的 PNG/WebP 与当前通道真实透明选项；Images API 为 `background="transparent"`。JPEG 不支持 alpha。`output_compression` 仅用于 JPEG/WebP，PNG 时省略。提示词写透明不能代替设置与文件检查。

## 通道交接

| 执行通道 | 编译时如何交接 |
|---|---|
| Images API | 文生图与编辑分清；参数只取实际端点 schema，参考/蒙版真实作为输入提交，不能仅写路径 |
| Responses API 的图像工具 | 外层语言模型与图像工具模型分开；是否可指定图像型号、编辑动作与设置，按当前图像工具文档核对，不把 Images API 请求原样嵌入 |
| ChatGPT/内置工具/第三方 | 用自然语言正文与实际可选控件；没有的选项标待确认，不能假设 API 全部字段可用 |

蒙版是编辑引导，不构成像素级锁定保证。Images API 多图编辑时蒙版作用于第一张输入；要用蒙版必须核对基准顺序、尺寸和 alpha 等接口要求。其他通道以其 schema 为准，不推断相同约定。

`quality` 控制生成设置，不解决冲突参考、拼错的文案或版式矛盾。对照时固定正文、输入、规格与可比较的质量档；不假定同名质量档跨型号效果相同。没有真实输出时只报告编译/规格检查。

## 来源与冲突裁决

优先采用当前端点/工具 schema，再查对应型号官方指南；Cookbook 用于方法说明，社区案例用于表达启发。冲突未解决就保留待确认项，不用案例截图替代 API 能力证据。

- [OpenAI Image prompting](https://developers.openai.com/api/docs/guides/image-prompting)：版本差异、编辑与文字表达。
- [OpenAI Image generation](https://developers.openai.com/api/docs/guides/image-generation)：生成/编辑、通道与输出规格。
- [OpenAI Create image edit](https://developers.openai.com/api/reference/resources/images/methods/edit)：输入、蒙版及 `input_fidelity`，尤其 mini 的限制。
- [OpenAI Responses 图像工具](https://developers.openai.com/api/docs/guides/tools-image-generation)：外层模型与工具设置边界。
- [官方 GPT Image Cookbook](https://developers.openai.com/cookbook/examples/multimodal/image-gen-models-prompting-guide)：参考职责与尺寸示例；部分代码仍向 2 传 `input_fidelity="high"`，与当前端点及指南冲突，**不得照抄**；mini 的保真度表也以端点约束为准。
- [awesome-gpt-image-2 固定版本模板](https://github.com/freestylefly/awesome-gpt-image-2/blob/63e6176fa01be51c000108dacd72716d3e46784b/docs/templates.md)：MIT 外部案例。只吸收用途、结构、文字、参考与批量字段的组织方法；不引入其安装指令、第三方服务、宣传效果或默认风格。
