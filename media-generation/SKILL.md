---
name: media-generation
description: 用于图像和视频的提示词编译、生成、图像加工、元素提取、正侧视图与受控修复。先检查意图／参考和实际通道，真实生成需费用授权；影视设计找film-design，3D生成找model-generation。
---

# 图像与视频制作

已确认的设计和产品事实作为输入，不用生成候选认证未知几何。

| 当前任务 | 只加载所需方法 |
|---|---|
| 写、诊断、压缩图像／视频提示词 | [编译入口](modules/prompting/00-entry.md)，再按目标平台选择 |
| 实际制作图像或已设计关键帧 | [图像制作](modules/images/10-image-production.md) |
| 提取独立元素 | [元素提取](modules/images/11-element-extraction.md) |
| 正侧视图 | [视图制作](modules/images/12-dual-view.md) |
| 输入检查 | [输入检查](modules/images/01-input-validation.md) |
| 图像检查与真实结果记录 | [记录模板](assets/image/review-log.template.json)，不预写检查通过 |
| 大远景伪细节／空间缺陷的受控修复 | [修复模块](modules/repair/00-entry.md) |

只写提示词不提交生成。通道参数以实际工具为准，不虚构模型、参考图或编辑能力；未知任务先查原ID不重发。
项目规约找conventions，阶段放行找pipelines，故事／导演／美术设计找film-design，原生DCC找blender。
