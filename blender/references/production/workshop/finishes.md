# 工业表面：彩印、金属印刷与局部光油

先按[部件与印刷对位](surface.md)确认分版及工艺。普通透明图案只用[基础印花](ink.md)；只有实物、工艺单或获准的设计明确要求金属与清漆效果，才引入额外控制。不得从高光颜色猜金属、从亮斑猜光油。没有某层时应关闭；没有对应遮罩时优先选择更简单的方案，不拿彩印 Alpha 代替其他工艺版。

## 遮罩与叠层顺序

1. **不透明塑料 → 彩印**：复用基础印花的工作线性混色、粗糙度、微纹和可选凸墨。`Print On` 控制彩印本身，不控制其他版。图案透明处露出完整基底；整壳 Principled Alpha 固定为 1。
2. **金属印刷**：`Metal On × Metal Alpha` 限定金属覆盖。用它驱动 Metallic，并向独立 `Metal Color`、`Metal Roughness` 插值。全覆盖处取代下层颜色与粗糙度，保留既有表面起伏；关闭后恢复该处原印花或基底。中间值是覆盖过渡的近似，不是金属粉浓度。颗粒闪烁、箔边厚度、衍射、压凹等需另做工艺验证。
3. **局部光油**：`Coat On × Coat Alpha × Coat Weight` 驱动 Principled 的真实 Coat Weight，另控 Coat Roughness，沿用下层法线；可跨越彩印或金属区。关闭后仅去除清漆响应。它不是提亮底色，不代替有厚度的透明罩、改变轮廓的滴胶或独立透明贴纸。

三个文件同 UV 注册，分别读取自己的 Alpha，不修改源图。彩稿为正确解释颜色的 RGBA，金属版与光油版只取 Alpha，推荐数据图。核对 Alpha 直通或预乘解释、方向、缩放及套准。黑白 RGB 但 Alpha 全白会整面覆盖；须先查看 Alpha 实际内容和面上采样，不能只看文件通道数。无墨区、遮罩裁切与曲面接缝应另做近景验证。

## 显式创建，不改已有工程

只读诊断不得执行。已授权副本中先核实对象和三个文件型 RGBA 图像引用。示例参数仅为演示，颜色为工作线性值。将路径替换为[工具](../../../scripts/production/workshop/finishes.py)的已核实绝对路径，旁边须有同版 [ink.py](../../../scripts/production/workshop/ink.py)。

```python
import runpy
api = runpy.run_path(r"D:\approved\finishes.py")
new_family, new_material = api['new_family'], api['new_material']
family = new_family('Plastic | selective finish')
mat = new_material('Lid | Rose', family, mesh=obj.data, uv='Print', image=art,
                   metal_mask=foil, coat_mask=varnish, base_color=(.65, .32, .23),
                   roughness=.46, ink_roughness=.38, metal_color=(.83, .48, .13),
                   metal_roughness=.25, coat_weight=1., coat_roughness=.12,
                   enabled=True, metal_enabled=True, coat_enabled=True)
```

同配方只建一次组。工具只生成新节点组与未绑定的新材质，拒绝重名，不加载、分配、保存、自动清理或修改旧组。仅将结果绑定到核定部件；修改前查共享用户，保留快照。不同图案在同组的独立材质实例更换 `02 | Artwork`、`03 | Metal mask`、`04 | Coat mask`，不要改共享图像像素。相同工艺、图案及编辑范围先复用既有材质。

## 试改与复验

- `01 | Registration` 选择 UV；`05 | Finishes` 暴露局部参数；`06 | Surface` 输出。分别切换 `Print On`、`Metal On`、`Coat On`，全部归零核对素壳。每次从同一基线比较；只改实例入口，不改共享组定义。
- 固定反射条与相机选择掠射视角，对照裸底、纯彩印、彩印叠金属、纯光油、彩印上光油、纯金属、三层交叉区。逐项关层，核对目标区、未覆盖区、另一款、透明边缘和纹理接缝。满金属覆盖可能遮住彩印颜色；验证印刷时须另看未覆盖区。彩印含起伏时，叠层上方的高光也可随下层起伏改变。
- 其他物体像素变化时先区分材质串改与反射、间接光及噪声。可用直接光对照排除色溢，再回生产灯光复验，不能把直射测试当最终画面。打包或记录各版依赖，移至独立副本重开，交回[工程复用验收](handoff.md)，另附金属和光油开关的保护证据，不将简单彩印换图结果冒充全部工艺通过。
