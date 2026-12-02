> **来源项目**：本文件正文抽自一个真实项目（目录名 `2026-09-23-ai-scene-blender-composite`）。
> 文中出现的路径**已相对化** —— 它们是**该项目内**的相对位置，不是本机绝对路径。
> 需要原始环境时，按 `environment.md` 的流程确认，不要照抄本文里的路径。

> 相关跟踪案例与方法见 `references/composite/pitfalls.md`；本文维护通用基础方法。历史行号不作为定位依据，样本环境与当前机器配置分别记录。

---

## 渲染辅助通道

## 六、渲染辅助通道（阶段 ⑩）

### 6.1 Blender 5.2 的 File Output 规则（**已实测，其中一条被后续实验更正**）

1. ⚠️ **【已被更正】** 本条原写"新建的 `CompositorNodeOutputFile` **只能设
   `OPEN_EXR_MULTILAYER`**，想要 PNG 只能沿用已有节点"。
   当时的实测：`bl_rna` 的 enum_items 列着 `['AVIF','JPEG','OPEN_EXR','PNG',…]`，
   但**直接赋值报错**：`TypeError: enum "OPEN_EXR" not found in ('OPEN_EXR_MULTILAYER')`。

   **2026-09-24 被更小的反例推翻** —— 漏了一个前置状态：
   节点的 `format.media_type` 默认是 `MULTI_LAYER_IMAGE`。

   ```python
   n.format.media_type = 'IMAGE'    # ← 漏掉的这一步
   n.format.file_format = 'PNG'     # 现在成功
   ```

   → **正确说法**：默认 `media_type` 下不能设 PNG；**先切 `media_type='IMAGE'` 即可**。
   教训见 `meta-lessons.md` M7 第二层：**只在一个状态下失败，不足以断言"做不到"**。
2. **一个节点 = 一个文件**，多个 item 变成该文件里的**多层**（层名即通道名）。
   `item.override_node_format` **改不了容器格式**。
3. **两个节点"最终输出路径"碰撞才会互相覆盖**
   （`directory` + `file_name` + 帧号 + 扩展名）→ 必须各不相同。
   ⚠️ **节点显示名相同不等于文件冲突**。
4. **`socket_type` 决定层里几个通道**：`FLOAT`→1、`VECTOR`→3、`RGBA`→4。
   合法枚举 **没有 `VALUE`**（写 `"VALUE"` 直接 TypeError）。
5. **`file_slots` 在 5.2 不存在**，改叫 **`file_output_items`**；
   `new(socket_type, name)` **加一项会同时长出同名输入插座**。

### 6.2 🔴 Cycles **没有 Shadow 通道**

实测 `view_layer.use_pass_shadow = True` **不会**长出任何 `Shadow` 插座（那是 EEVEE 的）。
开启全部 `use_pass_*` 后插座是：

```
Image, Alpha, Depth, Position, Normal, Vector, Object Index, Ambient Occlusion,
CryptoObject00/01/02, CryptoMaterial00/01/02, Noisy Image
```

→ **接触阴影本来就在主 RGBA 的 alpha 里**。要单独调阴影浓度：
- **A（零额外渲染）**：从 alpha 拆（轮廓内 alpha=1 是产品本体，轮廓外用遮罩扣掉即得阴影层）
- **B（额外一趟渲染）**：产品网格 `visible_camera=False`（保留 `visible_shadow=True`）
  → 渲出**连产品底下都有**的纯阴影图。代价：序列帧时间翻倍。

### 6.3 体积成本（决定几十 GB 怎么花）

**每通道 = 1920×1080×4B = 8.29 MB**。全分辨率单帧实测：

| 产物 | 通道数 | 单帧 | 97 帧 |
|---|---|---|---|
| `passes.exr`（Z+MOTION+NORMAL+POSITION+OBJIDX+AO） | 15 | 118.8 MB | ~11.5 GB |
| `Cryptomatte.exr`（6 层 × RGBA） | 24 | 190.0 MB | **~18.4 GB** |
| 主图透明 PNG | — | 1.39 MB | ~135 MB |
| **合计** | | **~320 MB** | **≈ 31 GB** |

**⚠️ 实测证伪：降 `pass_cryptomatte_depth` 不能减少层数**（depth = 6/4/2 都是 3 级 6 插座）。
省空间只能**按类型关掉**：

| 组合 | 层数 | 单帧 | 97 帧 |
|---|---|---|---|
| 全开 | 6+6 | ~320 MB | ~31 GB |
| `z,vector,crypto_obj` | 2+3 | ~133 MB | ~13 GB |
| **`z,vector`** | **2** | **~33 MB** | **~3.2 GB** |

### 6.4 验证通道真的写进去了：用 **EXR 头部明文**查层名

不依赖图像库、不需要读像素：

```python
with open(exr_path, "rb") as fh:
    head = fh.read(262144)
strs = {s.decode("ascii", "ignore") for s in re.findall(rb"[ -~]{2,40}", head)}
hit = [L for L in want_layers if L in " | ".join(strs)]
```

> ⚠️ `bpy.data.images.load()` 读多通道 EXR 时 `img.size` 返回 `(0,0)`，**不适合做验证**。

---

## 七、色彩空间与参数一致性
