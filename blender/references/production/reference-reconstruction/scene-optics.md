# 场景摄影与母版复核

[只读检查](../../../scripts/production/reference-reconstruction/scene_optics.py) 的 `review(data)` 按需组合以下顶层项。仅传获准读取的本地路径，绝对或相对调用目录，摘要为实际文件小写 SHA-256。`PASS` 仅指请求项的声明、文件和测量一致，不证明声明真实、视觉合格或允许推进。未执行项另列未测。工具不启动 DCC。

## 白模景深预判

```json
{"focus":{"lens_mm":50,"focus_m":3,"f_stop":2,"sensor_width_mm":36,"width_px":1920,"targets":{"door":[3,0,1],"leaf":[1,40,50]}}}
```

每目标为 `[相机轴向深度米, 最小弥散圆直径像素, 最大直径像素]`。用有效水平成像宽度和对应输出宽度，仅估算普通透视薄透镜，不用于移轴焦平面、正交或后期虚化。上述叶片约 45.2 px。相同深度要求互斥区间则失败，当前镜头预测超限须复核空间或光圈，不自动改机位。

## 检查图、消融与版本比较

以下 Python 示例从脚本目录导入；实际工程应从各自冻结的渲染回执取得签名，不能复制同一个标签冒充一致。`camera` 覆盖变换、投影和裁切；`geometry` 为求值几何及可见性；`render` 为采样、曝光和色彩链等固定项；`look` 为基础材质、世界及全开灯组配置。`disabled` 单列关闭组。先核定文件与回执版本。图像须同尺寸、同色彩元数据、静态 8 位 RGB 或不透明 RGBA PNG，需 Pillow。技术图关闭景深，必要时另查无雾和无合成图。

```python
import json
from pathlib import Path
from scene_optics import review

# 每份实测回执形如：
# {"path":"tech.png","sha256":"实际摘要","frame":1,"camera":"cam-A","geometry":"geo-A",
#  "render":"display-A","look":"autumn","dof":false,"disabled":[]}
def take(name):
    return json.loads(Path(name + '.json').read_text(encoding='utf8'))

views = {name: take(name) for name in ('clay', 'technical', 'beauty')}
# clay 的 look 为 clay，关闭景深；beauty 开启景深；lamp_off 仅 disabled 改为 ["lamp"]。
# 若目标明确不用景深，beauty 写 dof=false 和 no_dof_reason；仍须独立采集，允许与技术图像素一致。
print(review({'views': views, 'lights': [dict(group='lamp', source='wall lantern',
    loss='warm step patch', off=take('lamp_off'), target=[600,300,700,400],
    protected=[10,10,100,100], min_drop=5, max_mae=2)]}))
print(review({'regression': dict(before=take('previous'), after=views['beauty'],
    protected=[10,10,100,100], max_mae=2)}))
```

区域是左上像素 `[x0,y0,x1,y1]`，右下不含，目标与保护区不得相交。消融用技术图减关组图的平均灰度，非正或低于约定下限提示复核；保护区 RGB 平均绝对差超限失败。均为 0–255 显示码值，不是光通量；阈值按项目与噪声约定。低贡献不等于应删灯，须查反射、投影及其他区域。版本比较允许几何和外观改变，整图比较用全幅保护框。

### 全局差异较小时定位局部回归

在 `regression` 原输入上可增加以下字段。保留 `protected/max_mae` 硬限制；`regions`、`grid` 可任选或并用，总计最多 64 区。`grid` 为列数、行数，按左上开始编号，均分全图且不漏边。无标注时可只给网格。命名区域可独立设上限。

```json
{"alert_ratio":2,"noise_floor":1,"grid":[4,3],"regions":{"lamp":{"box":[620,90,810,410],"max_mae":3,"max_p99":18}}}
```

使用原尺寸不透明 PNG，每像素三个 RGB 通道绝对差合并统计 `mae/p99/max`（0–255，P99 用最近秩）。`ratio` 为局部与全幅 MAE 之比，全图无差异时为 null。局部超过噪声下限且比值达到约定倍数（须大于 1）列入 `alerts`，先复核强差异区，不推断物理原因。任何区域明确的 `max_mae/max_p99` 超限均失败，与倍数或噪声无关。阈值应事前按采样、色彩和用途约定，不将示例或实案数值作为默认标准。

## 场景母版

沿用[独立重开和改款步骤](../workshop/handoff.md)，不重复产品表。以下摘要须换为冻结值。

```json
{"reuse":{"source":{"path":"master.blend","sha256":"源摘要"},"report":{"path":"receipt.json","sha256":"回执摘要"},"required":{"lamp":["arm","bulb"]},"edit":["pumpkin"],"protect":["pot"]}}
```

实测回执示例：

```json
{"source_sha256":"源摘要","loaded":{"path":"isolated/master.blend","sha256":"源摘要"},"new_process":true,"missing":[],"empty_start":true,"appended":{"lamp":["arm","bulb"]},"before":{"pumpkin":"orange","pot":"red"},"after":{"pumpkin":"green","pot":"red"}}
```

基础项核对独立目录同内容副本、新进程及依赖缺失记录。指定 `required` 时核对另起空场景追加后的实际组件 ID；成对指定 `edit/protect` 时核对同基线试改前后的实际材质响应签名，不用名称代替。使用回读报告保留采集来源，另做复渲比较；脚本不能鉴证进程、隐藏依赖和清单完整性。
