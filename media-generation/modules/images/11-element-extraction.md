# 独立元素提取

> 统一后端起点：无论风格参考（选定概念方案）还是场景还原（直接用参考图），**需要提取独立元素时才使用本模块**。
> 独立调用场景：用户有一张图只想拆分看看（"把这张图拆一下"）。
> 提取引擎：**图像条件生成**（以目标方案图为真实参考）。当前场景还原按用户反馈优先核对 Nano Banana Pro 图像编辑路线；不据此断言其在所有素材上优于分割。SAM3 已退出默认流程，不作为必需依赖。通道和确切模型须先按能力与授权核对。

## 1. 输入检查（不通过则返回调用方）

必须包含：
- **源场景图**（选定/给定的目标方案图）
- **截断处理决定**（调用方确认阶段已问过用户，记录在需求文档中）

物体清单可缺失：本模块先由多模态预分析生成，再与调用方核对。整景需先识别全部相关对象和空间，但正式元素出图只覆盖路线表中的生成对象；Blender原生物体不为了走流程逐一提取。重复实例复用同一object_id原型，不重复生成。
缺源图 → 返回调用方。用户给定图直接使用，探索方案则须先等用户选定，不自动以首张作为目标。

提示词示例表达提取约束，最终模型正文由 `media-generation/modules/prompting/00-entry.md` 编译。拆分范围以请求对象为准，不因全场景识别而制作范围外资产。

需要提取、切格和数量对齐的详细方法时读取 `references/image/element-segmentation-techniques.md`。

## 2. 执行流程（模组 → 物体 → 图像条件爆开提取）

1. **模组/区域识别**（复杂场景；简单/单主体可单层）：按空间把场景切模组（如 挂板区/桌面工作区/货架/灯带/地面/背景），带覆盖率门 `coverage_complete=true && coverage_percent≥90`，未达则重识别。
2. **多模态预分析（LLM 视觉）**：理解场景 → **逐模组**识别物体 → 给出：
   - **① 物体清单**（英文名词短语，如 `tactical vest, assault rifle, monitor`，标注是否附着/遮挡）
   - **② 逐物体详细规格**（材质/结构/比例/朝向——见 `references/image/object-spec-description.md` 模板，供后续双视图用）
   清单与调用方核对；清单外但有明显独立的物体 → 记录上报。
3. **标注 completeness**（见 audit-standards §完整度）：`full` / `truncated_inferrable` / `truncated_unknown`。
4. **图像条件生成爆开提取**（核心）：以**目标方案图为参考**，用图像条件生成模型按模组把当前选中的资产原型提取为白底独立构件；**数量必须与本批object_id清单对齐**（见 §3）。附着小件是否单独生成按装配/用途决定，不将同一完整资产和其部件重复计入整景。
5. **crop 质量分级**：依据清晰度/占比/是否小模糊，输出 `crop_quality` = `good` / `poor`（小/模糊 → LLM 描述重建）。
6. **有效性/命名**：逐物体 `valid / asset_name / asset_type`；`valid=false` → 不进入下游并保留失败记录；一个格混入多个未约定资产（`has_composite=true`）→ 强制失败。切图回执以稳定object_id命名；若沿用历史显示文件名，记录显式映射，不靠重命名改物体身份。

## 3. 提取技术（图像条件生成爆开提取 · 默认路径）

以**目标方案图为参考（图像条件）**，用生成模型把物体的真实身份锁定并提取为**白底独立构件**。不用 SAM3 像素分割，也不依赖纯描述猜测。

```
本批需要生成的独立原型总数 T；每张4格 → K = ceil(T/4)
每页按明确object_id映射：左上、右上、左下、右下；尾页不足4件的格留空。
基底/附件只有在本批范围内才出图，不默认每模组必有一张基底。

逐页：用目标方案图作真实参考，按对象清单生成白底独立构件。
→ 视觉自审：原质量分total≥7、4格结构、等格、无跨格/未约定复合体；空格不计资产。
→ 通过后 scripts/split_asset_sheet.py --layout quad --object-id <id>（按格重复参数）
→ 逐格复查身份、完整边界与独立件，失败保留记录，不送下游；预算仍按本任务上限。
```

[切图脚本](../../scripts/split_asset_sheet.py)用`--source <网格图> --output-dir <新目录>`指定输入输出；1–4个ID对应前1–4格。回执记录源SHA、裁切像素框和各PNG SHA；脚本不识别对象、不证明图像自审通过。

- **通道**：按 `references/image/image-channel.md` 核对实际图像条件能力，不预设平台或模型。
- **图像条件**：把**目标方案图作为真实参考输入**接入生成，锁定物体身份（如列车 DT2769 / 时钟可对上）。工具不支持参考编辑时返回限制，不能以纯文本猜测冒充提取。
- **适用与限制**：可尝试附着/重叠/遮挡/细薄/有机/动漫对象，但必须逐物体验收，不能因模型生成成功就保证保真。遮挡件只有在有合理依据和允许范围时才标`truncated_inferrable`；生成补全不是原图观察事实。未知重要隐藏结构仍为`truncated_unknown`，返回缺口，不自动升级为可推断。
- **产物为生成件**（可能细微偏差），通过图像条件对齐源图；**输出契约优先于手段**，独立元素图须满足自审硬指标。
- 质检门：`has_composite=true` → 强制失败（必须独立件）。

## 4. 截断处理（设计文档 §1.6）与 crop 分级

| completeness | 处理 | 自审 |
|---|---|---|
| `full` | 正常提取 | 通过 |
| `truncated_inferrable` | 标注推断依据，按推断补全 | 通过（依据须合理） |
| `truncated_unknown` | **自审不通过**，返回调用方，附原因 + 缺失部位 | 不通过 |

| crop_quality | 判定 | 双视图生成方式（见 `modules/images/12-dual-view.md`） |
|---|---|---|
| `good` | 清晰、占比够、≥阈值 | 可作**视觉参考**（图像条件 T2I） |
| `poor` | 小/模糊、占比小 | **只用 LLM 描述重建**（crop 只喂 LLM，不做视觉真值） |

## 5. 落盘

- 独立元素图输出到 `split/{module_id}_{module_name}/`，命名：`{module_id}_{object_id}_{asset_name}.png`（同一模组一夹、含模组标识）；每物体一张，单物体、背景纯色。
- 网格原始图留档 `split/{module_id}_{module_name}/grid_k.png`（便于追溯）。

## 6. 自审（逐物体，硬指标见 references/image/audit-standards.md）

- [ ] 分辨率 ≥ 512px（`poor` 可降低要求，但标注走描述重建）
- [ ] 边界清晰：无残留背景/毛边/白边
- [ ] 单物体：无重叠/串入
- [ ] 背景干净：纯色，无杂影/水印
- [ ] 关键特征可见（物体身份与源图对齐）
- [ ] completeness / crop_quality 标注正确

任一不通过 → 重试（最多 2 次）；`truncated_unknown` 直接判不通过返回调用方。

## 7. 输出（拆分 JSON，Schema 见 references/image/output-schemas.md）

写 `review_logs/split_{timestamp}.json`：

```json
{
  "stage": "split",
  "project_id": "...",
  "source": "concepts/concept_02.png",
  "modules": [
    {"module_id": "m1", "module_name": "桌面工作区", "coverage_percent": 95}
  ],
  "objects": [
    {
      "object_id": "chair_01",
      "module_id": "m1",
      "asset_name": "机械键盘", "asset_type": "keyboard",
      "split_image": "split/m1_桌面工作区/m1_chair_01_keyboard.png",
      "completeness": "full",
      "crop_quality": "good",
      "validity": true,
      "source": "image_conditioned",
      "spec": "机械键盘，键帽 RGB 背光，布局标准",
      "inference_basis": null,
      "review": {"passed": true, "checked": ["resolution", "boundary", "single_object", "background"]}
    }
  ]
}
```

## 8. 返回调用方规则

- 出现 `truncated_unknown` → 返回调用方：物体 id + 缺失部位描述 + 建议。
- 多模态预分析列出的物体清单与调用方意图不符 → 上报核对后再拆。

## 9. 收尾

- **独立调用模式**：到此为止，按入口结果契约直接返回。
- **完整管线模式**：返回本步提取和分级结果；当前路线确实需要双视图时，再使用 `modules/images/12-dual-view.md`，传入元素图、crop_quality和spec。
