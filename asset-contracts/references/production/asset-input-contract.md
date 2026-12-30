# 资产输入检查

只检查当前输入与目标能力是否匹配，返回缺口。不因校验失败自动补图、付费生成或创建项目。

| 输入 | 检查 |
|---|---|
| 文本 | 主体、识别特征、用途与必要的姿态/材料明确，长度按目标服务要求 |
| 单图 | 主体清楚、边界可辨、身份特征保留。本套件图像资产最短边至少512px，服务最低输入规格另查适配模块 |
| 正侧双视图 | 同一对象、正交、同一比例和背景。front明确，side为相约90°的left/right |
| 已有模型/场景 | 文件存在非空、格式可识别。只有实际打开检查后才能声称可打开，纹理等依赖完整性单列 |

按本次输入核对表中适用条件。任务另需专业判断时，须先核实对应专业能力。未安装时返回该项缺口，不把基础输入检查当作专项通过。

图像质量口径见选装 `media-generation/references/image/audit-standards.md`。双视图见选装 `media-generation/references/image/consistency-checklist.md`。Tripo 参数与多视图键名见版本参考（选装 `model-generation/references/generation/tripo-cli.md`）与视图要求（选装 `model-generation/references/generation/tripo-views.md`）。请求仅有单图时按单图契约检查，不能要求先补齐双视图。

front/side双视图任务缺图或比例不一致时，说明缺项与建议。Tripo客户端位置列表第一张为front。使用API的view-key格式时按真实键名传入，不把列表顺序规则套到所有API形式。

参考图中不可见的区域应按[对象完整性](../shared/asset-analysis.md#对象完整性)判定。`truncated_unknown` 不得标记为已核验。已获准的既有模型加工可直接调用 Blender 制作（选装 `blender/modules/10-production.md`），无需重新提供图像。

结论保留原有字段名称与格式。

```json
{"object_id":"...","input_type":"dual_view | text | image | model",
 "passed":false,"checks":{},"missing":["实际缺口"],"hint":"下一步建议"}
```

向用户或调用方直接返回检查结果。只读检查不触发生成。后续工作仍按当前请求范围选择。
