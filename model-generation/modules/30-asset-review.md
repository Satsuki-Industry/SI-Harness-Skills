# 资产技术检查与结果记录

用于模型或跨工具资产的技术自检、来源和metadata整理。图像的具体检查用 `media-generation/references/image/audit-standards.md` 与 `media-generation/references/image/consistency-checklist.md`，新日志按[图像字段说明](../../media-generation/references/image/output-schemas.md)填写[空白记录](../../media-generation/assets/image/review-log.blank.json)。

## 按用途检查

需要分用途技术证据时，按[交付检查](../../blender/references/production/workshop/delivery.md)逐网格复核并标记未覆盖部件；涉及目标宿主再按[交换回读](../../blender/references/production/workshop/exchange.md)核实。技术检查不授权改网格、重新生成或发布。

| 检查 | 证据与判断 |
|---|---|
| 文件与依赖 | 文件存在非空、实际可识别/打开；贴图、外链与交付格式符合需求 |
| 身份、完整性、比例与方向 | 对照锁定参考和用途；隐藏结构的推断依据单列 |
| 面数与性能 | 对照当前预算；参考 `blender/references/production/asset-specs.md`，无测量不写通过 |
| 拓扑、UV、打印/形变要求 | 按用途检查；打印水密、形变拓扑等不能仅从预览判断；实际检查交给 `blender/modules/production/13-geometry-validation.md` |
| 动画、渲染 | 只在任务涉及它们时检查曲线、抖动、分辨率和实际输出 |

返回通过、失败和未验证项。Blender的PASS/WARN/FAIL及局部修复由其制作模块处理，资产检查不覆盖工具状态或绕过其完成门；技术自检也不代替管线的业务验收。

失败返回具体对象、缺口、尝试与建议。重试沿用原执行模块和当前任务的预算，不在质检模块再加一轮生成；已结束或人工完成项目先核对成果，不自动返工。

## 模型metadata兼容契约

保留既有字段，不为了去角色化而重命名：

```json
{
  "object_id":"chair_01",
  "source":"tripo | blender | tripo+blender",
  "task_id":"task_...",
  "type":"text_to_model | image_to_model | multiview_to_model | convert | blender_post",
  "params":{},
  "credits_consumed":0.0,
  "duration_seconds":0,
  "files":{"original":"实际原始文件相对路径","processed":"实际加工文件相对路径","final":"实际交付文件相对路径"},
  "mcp_steps":[],
  "validation_report":"实际验证报告路径（如适用）",
  "quality_note":"通过项、失败与未验证项"
}
```

示例中的零仅示意数值类型，不代表实际用量。费用和耗时缺少证据时不得填零，应标记为未验证；无生成任务时不得编造 `task_id`。`mcp_steps` 仅记录真实 MCP 操作。程序化任务的 `key_geometry`、参数与自检依据继续保存在现有记录中。

`type` 沿用原业务动作语义，不以服务端类型覆盖。保留工具原始响应、模型参数、生成与转换各自的任务 ID 及文件来源。CLI 回执不能替代 `validation_report` 或视觉验收。技术检查不授予重新生成、转换或下载权限。

新项目工程与证据位置依 `conventions/modules/20-production-projects.md` 和实际任务目录；只登记交付指针，不另造最终产物副本。original/processed/final是任务内分段语义，不要求它们在同一目录。历史 `output/<object_id>/metadata.json` 和字段保持可读，综合记录不覆盖客户端原始任务来源。

## 返回当前调用方

直接返回对象ID、采用方法、实际文件、自检证据、费用、失败/未验证项和必要建议。用户单项请求到此完成；完整项目由 `pipelines` 登记阶段和决定放行，不要求创建主管或另一个Agent。
