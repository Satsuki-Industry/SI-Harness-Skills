# 生成式 3D 任务规划

仅确定路线、合格输入、参数需求和费用边界，不创建任务或改动项目阶段。已有任务应按[查询](generation/tripo.md)或[恢复](generation/recover.md)处理，不重新规划。已有模型精修直接转交 [Blender](../../blender/SKILL.md)。

## 输入与预检

1. 路线未定时按[资产技术分析](../../blender/references/production/reference-reconstruction/asset-analysis.md)评估身份、精度、尺度、工期及预算，不得仅按形体类别推定必须生成。
2. 复用已确认的文本、单图或多视图，执行[输入检查](01-input-validation.md)。单图可直接使用，不强制制作概念图、拆图或双视图。多视图另核[方向与命名](../references/generation/tripo-views.md)。
3. 明确实际服务、模型、必要参数、输出格式、上传许可和费用上限。Tripo 适用[官方版本参考](../references/generation/tripo-cli.md)。仅需查看命令能力或预演时，按[零提交预检](../references/generation/tripo-preflight.md)核实条件，禁止据预估费用认定实际扣费。
4. 仅交计划时，列明已核实条件、缺项和待确认事项后结束。确需新建时，另按[新建条件](generation/new-task.md)选择明确输入。仅需改变格式时，另核[转换授权](generation/convert.md)。

## 结果交接

保留原任务 ID、实际参数、文件、来源和费用证据，按[模型检查](30-asset-review.md)返回技术结论及限制。需 UV、拓扑、材质或动画加工时，向 Blender 提供原件的工作副本、依赖、对象 ID、用途、精度与目标目录。跨工具交接不得重置重试预算。所属流程依据实际结果决定下一节点。
