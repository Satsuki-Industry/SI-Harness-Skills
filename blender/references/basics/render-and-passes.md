# 渲染与辅助通道

适用于 Blender 5.2 历史样本。其他版本先核实当前 API 和实际输出；相关反例见[验证方法 M7](meta-lessons.md)与[跟踪合成参考](../composite/pitfalls.md)。

## 6.1 File Output

1. 新建 `CompositorNodeOutputFile` 的默认 `format.media_type` 为 `MULTI_LAYER_IMAGE`。直接设置 PNG 可能引发 `TypeError`；即使 RNA 枚举包含 PNG 也须核实前置状态。已撤回“只能使用 `OPEN_EXR_MULTILAYER`、PNG 必须沿用旧节点”的旧结论。2026-09-24 的反例：

   ```python
   n.format.media_type = 'IMAGE'
   n.format.file_format = 'PNG'
   ```

2. 多层输出时，一个节点对应一个容器，多个 item 对应不同层。`item.override_node_format` 不改变文件容器格式。
3. 按 `directory`、`file_name`、帧号和扩展名核查最终路径唯一性，不以节点显示名判定覆盖。
4. `socket_type` 选 `FLOAT`、`VECTOR` 或 `RGBA`，分别对应 1、3、4 个通道。`VALUE` 不是有效枚举。
5. 使用 `file_output_items.new(socket_type, name)` 增加同名输入插座，不使用旧 `file_slots`。
## 6.2 Cycles 阴影

原样本设置 `view_layer.use_pass_shadow = True` 后未出现独立的 `Shadow` 插座。开启全部 `use_pass_*` 后观察到：
开启全部 `use_pass_*` 后插座是：

```
Image, Alpha, Depth, Position, Normal, Vector, Object Index, Ambient Occlusion,
CryptoObject00/01/02, CryptoMaterial00/01/02, Noisy Image
```

在[透明合成](scene-light-compositing.md)的原场景中，主 RGBA 的 Alpha 含接触阴影。仅在输入满足相同条件时选用：

- 无额外渲染：产品轮廓内 Alpha 为 1 时，用轮廓遮罩分离外部阴影，不能恢复被产品覆盖的部分。
- 增加一次渲染：获准后仅在副本对产品网格设 `visible_camera=False`，保留 `visible_shadow=True`，检查产品下方阴影。原序列渲染时间约翻倍。

## 6.3 存储估算

**每通道 = 1920×1080×4B = 8.29 MB**。全分辨率单帧实测：

| 产物 | 通道数 | 单帧 | 97 帧 |
|---|---|---|---|
| `passes.exr`（Z+MOTION+NORMAL+POSITION+OBJIDX+AO） | 15 | 118.8 MB | ~11.5 GB |
| `Cryptomatte.exr`（6 层 × RGBA） | 24 | 190.0 MB | **~18.4 GB** |
| 主图透明 PNG | — | 1.39 MB | ~135 MB |
| **合计** | | **~320 MB** | **≈ 31 GB** |

[历史反例] 原样本 `pass_cryptomatte_depth` 为 6、4、2 时均为 3 级 6 插座，降低深度未减少层数。按交付约定选择通道类型，不得为节省空间省略必需项。

| 组合 | 层数 | 单帧 | 97 帧 |
|---|---|---|---|
| 全开 | 6+6 | ~320 MB | ~31 GB |
| `z,vector,crypto_obj` | 2+3 | ~133 MB | ~13 GB |
| **`z,vector`** | **2** | **~33 MB** | **~3.2 GB** |

## 6.4 EXR 层名初查

以下方法无需图像库，仅筛查文件头中的候选名称，不证明通道像素或内容正确。正式验收应另核层结构和实际读取结果。

```python
import re
with open(exr_path, "rb") as fh:
    head = fh.read(262144)
strs = {s.decode("ascii", "ignore") for s in re.findall(rb"[ -~]{2,40}", head)}
hit = [L for L in want_layers if L in " | ".join(strs)]
```

[历史反例] `bpy.data.images.load()` 读取多通道 EXR 时曾返回 `img.size=(0,0)`，不得据此单独判定文件无效。色彩说明见[色彩管理](color-management.md)。
