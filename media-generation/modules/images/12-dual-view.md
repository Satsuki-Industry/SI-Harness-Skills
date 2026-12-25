# 正侧视图制作

> 接收已有元素图或明确规格，制作当前对象的正/侧视图。提取只是输入来源之一，不要求先跑拆分阶段。

仅请求切分已有网格图时，直接使用[切图脚本](../../scripts/split_asset_sheet.py)：明确quad/dual、object_id顺序、dual的物体侧别和新输出目录，不触发出图、Tripo或整景流程；保留回执并复查边界。

切图依赖 Pillow，按方向校正后的像素裁切，保留 16 位灰度 PNG 的样本值。不能无损写为 PNG 的输入（如 CMYK、浮点图或 16 位彩色 PNG）须在建目录前拒绝，不自动转成 8 位 RGB。缺少依赖或需要另行转换时，说明缺口并暂停。

## 1. 执行方法（按参考质量选择输入）

双视图采用「**规格描述 → T2I 生成双视图网格 + 多模态评分门 + 迭代**」，按 crop 质量分流：

```
输入：元素图（crop）+ crop_quality + spec（物体规格描述）
  │
  ├─ crop_quality = good  → T2I 图像条件生成（元素图作视觉参考 + spec 描述）
  └─ crop_quality = poor  → 只用 spec 描述生成（crop 只喂 LLM，不做视觉真值）
        ↓
  T2I 生成：一张图内左=正视图、右=已声明的物体left或right侧面（90°），纯白背景，严格左右等分
        ↓
  实际视觉自审评分门（consistency-checklist.md，不臆造ask_image工具）：
     通过条件 total ≥ 8 且 layout_equal = true
        ↓
  不通过 → 在本任务已有授权和重试预算内修正
  通过   → scripts/split_asset_sheet.py → {object_id}_front.png + {object_id}_side.png + 切图回执
```

正/侧视图可同图左右并排生成，以共同参考约束身份和比例；同图生成不保证比例正确，仍须实际检查。好 crop 用图像条件保真，差crop可在明确规格和允许的推断范围内走语义重建，但不能恢复已丢失的身份细节；P0关键结构不足时返回缺口，不以可出图冒充保真。

> 其他多视角通道须先验证实际能力；本套件Tripo客户端没有封装image-to-multiview提交，不能直接照旧名称调用。

## 2. 输入检查（不通过则返回调用方）

- 有元素图时接收图像、`crop_quality`和`spec`（缺少spec时依实际可见信息补写，见 `references/image/object-spec-description.md`）；只有明确规格时可走文本生成，并标明未核验图像身份。
- 物体 id / 需求中约定的朝向参考（正视图方向约定，如"以椅背为正面"），以及物体的左侧或右侧语义；画面右格不自动等于物体right。新记录在对象`extra.side_view_key`写`left|right`，并记录切图回执；历史side字段继续可读，侧别未知时先核对，不盲传Tripo。

图像和规格均不足以确定关键结构时返回缺口；文本路线不要求额外制作元素图，不把推断当作已确认的身份细节。

## 3. 输出契约（对齐3D生成适配的输入要求，硬约束）

| 项 | 要求 |
|---|---|
| 正交投影 | 无透视，平行线保持平行，无近大远小 |
| 视角 | front = 正对物体正面；side = 与 front 成 90° 的侧面 |
| 比例一致 | 两视图同一比例尺（须实际检查，不能由左右等分推定） |
| 背景 | 纯白背景 |
| 数量与顺序 | 2 张：第 1 张必须为 front |

> 用于 Tripo 多视图建模时，按[多视图要求](../../../model-generation/references/generation/tripo-views.md)复核输入。仅制作双视图时不得提交 3D 任务。

## 4. 执行流程

1. **准备提示词约束**：由 `spec`提供物体、方向和布局要求，经 `media-generation/modules/prompting/00-entry.md` 编译最终正文；`good` crop 时附元素图作视觉参考。
2. **生成双视图网格**：T2I 生成一张左右严格等分图（左 front、右 side=90°侧面），纯白背景。
3. **量化评分**：多模态按 `consistency-checklist.md` 的 4 维打分（①正视图准确性 0-3 ②侧视图角度与侧别 0-3 ③layout_equal 硬性 ④背景规范 0-2），通过条件 `total ≥ 8 且 layout_equal = true`。
4. **迭代**：不通过 → 改提示词/种子/重新生成，最多 2 次且受现有授权约束；仍失败 → 返回原因。改走其他通道时先核对能力与授权。
5. **切图**：通过后使用 [split_asset_sheet.py](../../scripts/split_asset_sheet.py)，`--layout dual --object-id <object_id> --side left|right --source <同图双视图> --output-dir <新目录>`。输出`{object_id}_front.png`（画面左）、`{object_id}_side.png`（画面右）及含语义view_keys、像素框和哈希的`split_manifest.json`。必须显式指定物体左/右侧；切图不自动判断正交或身份。默认不缩放，分辨率不可等分时返回；留白/分隔线裁边只能统一声明，不能切掉对象或独立拉伸两视图。裁后复查边界、比例和视图语义。

交给 Tripo 官方 CLI 前，在已授权的新目录中按[标准视图准备](../../../model-generation/references/generation/prepare-views.md)核对回执并准备 front/left/right 文件。后续调用按[模型入口](../../../model-generation/SKILL.md)区分新建与原任务恢复。

## 5. 落盘

- 新脚本每次使用独立新目录，如`views/<object_id>/`；历史路径沿用实际登记不迁移。命名：`{object_id}_front.png`、`{object_id}_side.png`。
- 网格原始图留档 `views/{object_id}_grid.png`（便于追溯）。

## 6. 一致性自审（见 references/image/consistency-checklist.md）

- 按 4 维评分：①正视图 0-3 ②侧视图角度与侧别 0-3（**最常见失败项**）③layout_equal 硬性 ④背景 0-2。
- 通过条件：`total ≥ 8` 且 `layout_equal = true`；**`layout_equal=false` 为硬性失败**（必须严格左右等分），任一硬性项（layout_equal / 正交 / 90°）不通过 → 回炉。
- 重试上限 2 次；结构性问题 → 退回调用方说明，不重置预算。

## 7. 输出（双视图 JSON，Schema 见 references/image/output-schemas.md）

写 `review_logs/dual_view_{timestamp}.json`：

```json
{
  "stage": "dual_view",
  "project_id": "...",
  "objects": [
    {
      "object_id": "chair_01",
      "front_view": "views/chair_01/chair_01_front.png",
      "side_view": "views/chair_01/chair_01_side.png",
      "grid_view": "views/chair_01_grid.png",
      "orientation_note": "正面=椅背；侧面=物体左侧",
      "extra": {"side_view_key": "left", "split_manifest": "views/chair_01/split_manifest.json"},
      "crop_quality": "good",
      "source_spec": "木质扶手椅，四腿，米色软垫，扶手方形",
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

## 8. 其他多视角通道

需要切换时先核对真实工具、接口、参考输入、输出及授权。已有3D模型也可直接在Blender渲染视图；不为解决双视图问题自动创建付费3D任务。当前未封装的接口返回能力缺口；旧日志中的多视角检查字段保持可读。

## 9. 收尾

- **独立调用模式**：到此为止，按入口结果契约直接返回。
- **完整管线模式**：返回当前图像结果；由管线按真实依赖决定是否需要3D生成，不固定交接角色或自动提交。

## 10. 依赖与成本

图像生成/编辑按 `references/image/image-channel.md` 使用当前可用工具，保存到实际任务目录。重试最多2次且不重置预算；描述分析用当前视觉能力完成。不能因成本低而无限生成或静默切换服务。
