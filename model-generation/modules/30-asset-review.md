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

## 拆装动画模型

原生制作与生成后加工均检查实际交给下游的候选，不拿原始生成物或静帧代验。按[输入检查](../../conventions/references/production/asset-input-contract.md)确认可读范围，再对照已确认用途逐项回传。

1. 沿同一对地标按实际单位核对尺度，另查方向。超差先查源尺寸及交换设置，不靠缩放预览放行。
2. 按约定的活动件、固定件和控制根核对本版试动证据。比较装配、拆开和复位时的相对姿态、局部轴、行程及保护区。沿轴的时序数值不是 XYZ 分量，不据此推断世界轴。缺证据列未验证，另获试改授权才可在副本补测。
3. 同帧、同坐标和单位的试动前后清单可用[父链归组](../../blender/references/production/reference-reconstruction/scene-roots.md)查同动，跨帧另查运动轨迹。`PASS` 只表示所比字段无差异；应动未动或带动固定件均返回分件或控制步骤，不凭对象数判定。
4. 核对本版[贴图与外链](../../blender/references/production/reference-reconstruction/scene-dependencies.md)的实际加载来源。缺件返回依赖整理；同名换内容而替代关系不明时列为待核，核实后重验相关项。只读检查不试改。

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

在原资产条目或答复中，按对象 ID 与用途对应方法、实际文件及版本、依赖、保护项、证据、费用、失败和未验证项。指出受阻用途、最小返修点或待补证据。不另建表或增设主管。单项到此完成；完整项目由所属管线登记阶段，按[业务验收](../../conventions/references/production/3d-asset-conditions.md#业务验收)决定放行。

**向管线交回时，首段须交代接收节点、沿用项与授权边界。** 例如“产品视频③经资产④按用途接收候选，沿用视频主状态、已确认设计和现用版。换方法仍累计原用量、沿用原授权，本判断不授权换版、付费或按影响建议修改工程。”

涉及变更影响，须在建议旁说明复核范围不授予修改权，按实际依赖区分须复核、可沿用与待核的证据。
