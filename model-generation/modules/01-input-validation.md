# 模型生成输入检查

字段与输入类别只在[公共资产输入契约](../../conventions/references/production/asset-input-contract.md)定义；按任务选文本、单图、多视图或模型，不复制另一份schema。
优先复用合格的人工输入。Tripo 多视图应核对[视图键与命名](../references/generation/tripo-views.md)。图像提取与正侧视图制作由 [media-generation](../../media-generation/SKILL.md) 负责，原生加工由 [blender](../../blender/SKILL.md) 负责。检查仅返回缺项与适用范围，不写入文件、不生成模型、不初始化项目。
