# 3D 生成方法

用于生成式建模的技术任务，不管理项目阶段。明确的已有任务查询直接进入服务适配模块；已有模型精修或原生建模直接进入 `blender/modules/10-production.md`。

1. 路线未定时才读取 `pipelines/references/shared/asset-method-selection.md`，核对精度、身份、尺度、工期和预算；规则结构、复杂形体或有机对象都不能单凭类别决定是否必须生成。
2. 按已有合格输入选择文本、单图或多视图，检查方法见 `conventions/references/production/asset-input-contract.md`。不默认先生成概念图、拆图或双视图。
3. 使用当前明确可用的服务适配；本套件已维护 [Tripo适配](generation/tripo.md)。增加服务时在此分支扩展，不新增一个顶层Skill。
4. 保存提交得到的task_id、实际参数与原始文件；超时先查已有任务，不重复创建。生成与转换均遵守服务适配的授权和预算。
5. 按 `modules/30-asset-review.md` 检查实际结果。需要UV、拓扑、材质或动画加工时，把原始模型、依赖、对象ID、用途、精度与实际工作目录直接交给 `blender`。

Tripo与Blender是不同工具能力：服务适配不操作Blender场景，Blender不拥有外部生成任务。生成结果不合格时定位具体缺口，不能在服务和Blender之间循环重置重试预算。

只完成当前对象或当前步骤，返回文件、来源、质量证据、费用与限制；是否进入项目下一阶段由调用管线决定。
