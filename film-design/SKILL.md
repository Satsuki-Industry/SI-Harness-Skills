---
name: film-design
description: 用于影视设计：导演方案、剧本转分镜、镜头与调度、美术与服化道、场景俯视布局和轴线、人物或动物情绪表演、电影风格与关键帧、TVC广告策略和产品亮相。按任务读取内部模块，支持短剧、MV、广告与单幅电影画面。提示词编译、生产台账、出图出片和Blender执行分别进入对应专业入口。
---

# 影视设计

把故事、brief 或已有资产转成可执行的设计决定。先选任务模块，再按该模块的当前步骤读模板和方法；不把六个专业全文一起加载。
资源裸路径相对本 Skill 根目录，Markdown 相对链接相对所在文件。涉及落盘与状态时加载 `conventions/modules/20-production-projects.md`。

## 选择模块

| 当前需要决定什么 | 模块 | 主要交付 |
|---|---|---|
| 故事如何被看见；分镜、镜头、调度、声音与剪辑意图 | [导演与分镜](modules/10-directing.md) | 导演方案、节拍、镜头表、关键帧计划、诊断 |
| 人物和世界是什么样；服化道、材质、图形与资产身份 | [美术](modules/20-art-direction.md) | 视觉圣经、资产母版卡、状态与一致性规则 |
| 场景真实位置与摄影机能放在哪里；俯视图、四视图、轴线 | [空间布局](modules/30-spatial-layout.md) | 空间账本、站位动线、机位可行区、逐镜首尾状态 |
| 情绪如何在身体上可见；哭戏、克制、爆发、拟人动物 | [情绪表演](modules/40-performance.md) | 表演卡、强度与时间变化、连续性检查 |
| 哪种电影观看立场、画幅、光色与成像适合当前画面 | [电影风格](modules/50-cinematic-style.md) | 风格选择、单幅/三联关键帧设计；需要正文时调用提示词编译 |
| 广告要改变什么；卖点、品牌世界、产品亮相与策略分镜 | [TVC 策略](modules/60-commercial.md) | 策略 brief、露出路由、符号映射、广告分镜包 |

- 只问一项就完成该项。综合任务按依赖连接所需模块：导演确定镜头目的，美术锁定身份，空间验证机位，表演细化可见动作，风格落实拍摄感。不是每个任务都要跑完这条链。
- 产品出现在短剧或 MV 中，不自动触发 TVC 策略；只有传播目标、卖点或露出策略需要设计时才进入广告模块。
- 导演定镜头意图，风格模块服务该意图；空间不重排已锁定场景，表演不改角色外观，风格不改身份与连续性。存在冲突时标明受影响决定，不静默覆盖已批准成果。
- 用户已指定画幅、风格或版本时沿用；只有任务要求重新设计时才调整。人工制作成果也可作为已确认输入，登记缺口不触发重做。

## 交给其他入口

| 请求 | 入口 |
|---|---|
| 从开项目到阶段放行、恢复或复盘已结束项目 | `pipelines` |
| 镜号、版本台账、生成队列、缺失项与返工范围 | `pipelines/modules/video/70-shot-coordination.md` |
| 设计已锁定，只写/改可投喂提示词、首尾帧、声音口型 | `media-generation/modules/prompting/00-entry.md`；先读 `media-generation/modules/prompting/00-reasoning.md`，图像关键帧再读 `media-generation/modules/prompting/30-image-keyframe.md` |
| 实际生成概念图、资产图或双视图 | `media-generation/modules/images/10-image-production.md` |
| 已有图像的噪点、伪五官或空间崩坏修复 | `media-generation/modules/repair/00-entry.md` |
| 建模、相机跟踪、合成、渲染 | `blender`；生成式建模进入 `model-generation/modules/20-3d-generation.md` |

模块中的 E/F 提示词模式、动作句式与示例提供设计约束；最终正文遵循 `media-generation/modules/prompting/00-entry.md` 的目标模型规则，不在本入口维护第二套平台编译规范。用户只需提示词且设计已明确时，直接进入编译。

## 执行边界

- 设计方案、技术检查、真实生成效果与用户验收分别记录；设计包不等于成片，方法库里的历史审计数字不作为本次迁移或当前作品的验证证据。
- 生产阶段、门禁通过线与是否推进由管线决定；本 Skill 提供方法、设计产物与质检依据。单项请求不启动整片管线。
- 当前按单 Agent 工作，角色名表示职责；本入口不启动子代理，也不因设计请求自动执行生成、渲染或剪辑。
- 如需程序化定位，可运行 [任务定位器](scripts/resolve_design_route.py)：`python -B <本 Skill>/scripts/resolve_design_route.py --task performance`。它按明确任务 ID 返回文件，支持旧入口名作为查询别名；不对自然语言做分类、不写项目状态。路由表见 [design-routes.json](assets/design-routes.json)。

需要从参考中识别风格而非还原对象时，按需读[参考风格方法](references/asset-style-reference-library.md)；它不替用户重新选择已锁风格。
