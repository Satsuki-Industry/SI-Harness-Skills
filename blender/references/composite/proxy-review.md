# 有高度代理物的诊断与复核

本步骤接在[视觉定面与工程输出](surface-workflow.md)之后，位于同一跟踪合成模块。Agent先读取代表帧，选择承载面内部位置；脚本放置已知声明尺寸的虚拟长方体，检查落地、跨帧投影和诊断阴影。尺度沿用定面工程的来源；场景设计假设不因填写毫米尺寸而变成物理测量。

入口：[proxy_review.py](../../scripts/composite/proxy_review.py)；几何与证据分级：[proxy_geometry.py](../../scripts/composite/proxy_geometry.py)；Blender场景/渲染桥：[proxy_blender_bridge.py](../../scripts/composite/proxy_blender_bridge.py)。依赖现有NumPy、OpenCV和Blender；不安装额外服务。

## 1. 先确定能验证什么

| 项目 | 可用证据 | 本工具的结论边界 |
|---|---|---|
| 尺寸、z=0、相机随动、渲染相机投影 | 工程顶点/矩阵与上游解算逐帧比对 | 内部一致性检查 |
| 底部是否服从被观测平面的运动 | 保留帧纹理对应关系独立估计H，与底角投影比较 | 仅观测覆盖内的平面接触一致性 |
| 顶部三维视差 | 虚拟顶部投影及其与平面H转移的差别 | 预测的高度效应；没有真实顶部对应点时为needs_external_reference |
| 阴影输出 | 同场景有/无投影阴影的RGBA差分 | 阴影传递与透明输出检查，不能证明与原片灯光匹配 |
| 遮挡 | 原片场景深度、遮挡模型或人工逐帧复核 | 未建场景遮挡体时为needs_scene_occluders |

渲染一个自建盒子，再用同一相机回投，不能独立证明原片的真实高度、焦距或俯仰正确。`review_ready`只表示诊断材料齐备、定义的检查通过；`production_ready`始终为false，整片放行仍按所属管线契约。

## 2. Agent读图给位置

使用定面包的去畸变代表帧，填写：

```json
{
  "schema":"proxy-placement-v1",
  "pack_id":"本轮定面包ID",
  "space":"undistorted_pixel_top_left",
  "reference_frame":1,
  "source":"Agent读图选择箱盖内部位置，避开边条、锁扣与遮挡",
  "proxies":[
    {"name":"__PROXY_MIDDLE","anchor_pixel":[950,610],"dimensions_m":[0.04,0.035,0.08]}
  ]
}
```

坐标须按本轮图像填写，示例不是通用位置。reference_frame必须属于fit帧，位置由像素射线与已确认平面相交获得。长方体尺寸为工程世界轴的宽/深/高，底面z=0，不能再次挂到已缩放的TRACK_ROOT下造成二次缩放。

优先在实际纹理观测覆盖区放置。当前以每组独立对应点在参考帧的凸包为支持范围：四个底角全部在凸包内才有空间支撑；在包内也只表示插值范围，不证明纹理匹配或相机物理唯一。凸包外即使误差小，仍标未通过supported检查，不能用外推充当已观测证据。可缩小验证范围或新增独立观测，不得仅为通过而放宽门限。

## 3. 创建与重开检查

```powershell
python -B scripts/composite/proxy_review.py prepare `
  --pack <pack.json> --delivery <delivery.json> --placement <placement.json> `
  --outdir <本轮空目录> --blender <exe> `
  --render-frames 1,49,97 --resolution-percentage 50 --samples 32
```

要求定面结果、输入/实现哈希与工程来源匹配；必须有正值米制参照及明确尺度来源。没有尺度声明时拒绝把虚拟尺寸写成米。沿用当前零畸变工程输出契约，非零畸变需先接通去畸变渲染/重畸变闭环。

只读源工程，保存新proxy.blend后独立重开。检查所有已解算帧的相机随动、底面落地、声明尺寸、声明落位、完整进入画面和全部八角的渲染投影。期望投影从TRACK_ROOT与原始解算矩阵计算，不用当前相机反推一个变换来吸收相机错误。重开报告绑定工程文件SHA256；检查后工程改变须重新核查。

## 4. 生成复核图与诊断渲染

```powershell
python -B scripts/composite/proxy_review.py finish `
  --job <job.json> --blender <exe> --render
```

- `contact_checks.json`：保留帧H与底角投影的中位/p95、凸包支持角数。默认中位≤3px、p95≤8px且四角有支持。使用定面阶段经独立SIFT/RANSAC取得的对应点，H拟合不使用虚拟盒子或待验平面；这些仍是原开发样本的观测，不是新素材盲测。
- `height_cues.json`：虚拟顶部相对平面H运动的预测差异，不称作真实顶部误差。`wire_####.png`显示底/顶/竖边，以及0.5倍和1.5倍高度的顶面；对应尺寸均为假设。
- `proxy.blend`：独立诊断工程。保留源视变换，显式使用诊断World、太阳光、Cycles、透明背景、声明预览分辨率和采样数，并以Render Layers直接输出RGBA。光照参数没有从原片反求，不能据此宣称匹配。
- `render_checks.json`：透明背景比例、实体像素、有/无投影阴影在物体轮廓外的alpha差分。默认至少5%完全透明背景、100个实体像素、20个阴影差分像素；这些是诊断输出完整性阈值，与几何质量门无关。
- `composite_####.png`和`contact_sheet.png`：显示空间的读图预览，使用解码的PNG与代表帧合成；不能作为线性色彩合成、EXR通道或最终成片的验收。

不带`--render`可先检查数值和线框；报告会明确没有完成渲染检查。读图需检查贴面感、跳变、顶部透视、阴影接触和原片遮挡；静态三帧预览不能代替完整动态成片复核。

## 5. 负对照与后续证据

测试桥的`--mode audit --lift 0.01`只在当前独立进程临时抬高物体，不保存，落地门必须失败；`--camera-shift-px 12`临时偏移相机主点，渲染投影门必须失败。故障报告单独保存，不覆盖正常重开报告。

要升级为高度证据，需要已知尺寸、刚性且不共面的真实点跨帧观测，或独立相机标定/深度参考。AI生成素材中没有这类真值时，应比较多组合理焦距/相机假设并报告产品顶部不确定范围；不能用虚拟代理物本身制造真值。

观测不足或存在多组合理相机假设时，进入[扩展观测与相机敏感性](surface-support-and-sensitivity.md)，保留旧结果，使用新观测复核，并把有限候选间的顶部投影差异与真实高度证据分开。
