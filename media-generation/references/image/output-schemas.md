# 输出 Schema（output-schemas）

图像制作 三个阶段 + 审核日志的统一 JSON 字段定义。**不要自造字段**；可扩展字段须在 `"extra"` 内。

## 1. concept（概念方案）

```json
{
  "stage": "concept",
  "project_id": "string",
  "count": 2,
  "schemes": [
    {
      "index": 1,
      "image": "concepts/concept_01.png",
      "style_tags": ["string"],
      "differentiation": "本方案与其余方案的差异说明（至少2个维度）",
      "audit": {"passed": true, "checked": ["resolution", "style_alignment", "no_artifact"]}
    }
  ]
}
```

## 2. split（元素拆分）

```json
{
  "stage": "split",
  "project_id": "string",
  "source": "源场景图相对路径",
  "modules": [
    {"module_id": "string", "module_name": "string", "coverage_percent": 95}
  ],
  "objects": [
    {
      "object_id": "string",
      "module_id": "string",
      "asset_name": "string",
      "asset_type": "string",
      "split_image": "split/{module_id}_{module_name}/{module_id}_{object_id}_{asset_name}.png",
      "completeness": "full | truncated_inferrable | truncated_unknown",
      "crop_quality": "good | poor",
      "validity": true,
      "source": "image_conditioned",
      "inference_basis": "string | null",
      "review": {"passed": true, "checked": ["resolution", "boundary", "single_object", "background"]}
    }
  ]
}
```

- `modules`：复杂场景分模组（区域），带覆盖门 `coverage_complete && coverage_percent≥90`；简单场景可空/单层。
- `asset_name/asset_type`：物体资产命名（参考流程，用于给 下游3D制作/下游归档）。
- `crop_quality`：good（图像条件）/ poor（小/模糊→描述重建）。
- `validity=false`：丢弃该构件；`source=image_conditioned`：来自图像条件生成爆开提取。
- `completeness = truncated_unknown` 时：`review.passed` 必须为 false，且回执附缺失部位描述。

## 3. dual_view（双视图）

主路径（T2I 描述驱动）：
```json
{
  "stage": "dual_view",
  "project_id": "string",
  "objects": [
    {
      "object_id": "string",
      "front_view": "views/{object_id}_front.png",
      "side_view": "views/{object_id}_side.png",
      "grid_view": "views/{object_id}_grid.png",
      "orientation_note": "正面朝向约定",
      "crop_quality": "good | poor",
      "source_spec": "物体规格描述（来自元素提取模块）",
      "consistency_score": 8,
      "checks": {
        "font_view_accuracy": 3,
        "side_view_angle": 3,
        "layout_equal": true,
        "background": 2
      }
    }
  ]
}
```

- `checks.font_view_accuracy` / `side_view_angle` / `background`：0-3 / 0-3 / 0-2。
- `checks.layout_equal`：布尔硬性门，false 即失败。
- `consistency_score` = ①+②+④（满分 8）；通过需 `≥8` 且 `layout_equal=true`。

历史备选路径（多视角通道，使用前另核实能力）：checks 改为 `same_object`/`side_view_angle`/`background`/`resolution`，通过需全 true。

新双视图对象可在`extra`内扩展：`side_view_key: "left|right"`、`split_manifest: "实际切图回执相对路径"`，以及源图/切图SHA。`side_view`继续是通用侧图路径，不能从文件名或画面右格推断为物体right；提交Tripo时按明确侧别映射。旧记录侧别未知时先核对，不改写原值。`font_view_accuracy`为历史兼容拼写，继续保留。

## 4. review_log（审核日志，统一包裹）

新记录从[空白模板](../../assets/image/review-log.blank.json)开始。`null` 仅表示草稿中尚未填写，不是正式结果。按本次实际检查填写阶段、项目、时间、尝试次数、对象和结论，`checked` 只列已检查项。未检查不得登记为通过。[历史示例](../../assets/image/review-log.template.json)只用于理解旧字段，不能复制其日期、次数或结论作为新证据。

```json
{
  "stage": "concept | split | dual_view",
  "project_id": "string",
  "timestamp": "ISO8601",
  "result": "passed | failed | partial",
  "attempts": 1,
  "items": [/* 对应阶段的对象数组 */],
  "failures": [{"item": "string", "reason": "string", "suggested_action": "string"}],
  "extra": {}
}
```

## 字段约束

| 字段 | 约束 |
|---|---|
| `object_id` | 小写字母/数字/下划线，如 `chair_01` |
| 图片路径 | 一律相对项目根，正斜杠 |
| `consistency_score` | 当前双视图为0–8原始分，8分通过；历史0–1归一化记录按原量纲读取，不改写旧值 |
| `completeness` | 枚举三值，不可自造 |
| `review.checked` | 枚举：resolution / boundary / single_object / background / key_features / orthographic / style_alignment / no_artifact |
