# 软件开发入口

技能套件、插件、脚本与应用的变更均遵循 [00 开发主流程](development/00-development-workflow.md)。仅该流程规定阶段顺序、放行与完成条件。

## 接入

- 按[公共约定](../../conventions/modules/00-common.md)区分只读诊断、源码变更和部署。仅需诊断时，调用[变更定位](development/10-change.md)并返回证据与未知项，不进入实施。
- 需要实施时，按[软件项目规约](../../conventions/modules/30-software-projects.md)沿用项目已有目录、指令和状态记录，进入 [00 主流程](development/00-development-workflow.md)选档。不得自动迁移旧状态或套用影视项目布局。
- 涉及宿主时，调用[宿主集成与隔离](development/30-host-integration.md)。不得在当前工作实例进行首次插件试装。未确认隔离或外部恢复条件时，停止安装。

## 按需调用

- 跨会话接手或核实长期方向：调用[项目连续性规约](../../conventions/references/development/project-continuity.md) `rules.continuity` → 只读委托返回结论，实施任务返回主流程的检视节点。
- 定位与修改：[变更与实现](development/10-change.md)；记录范围和验证计划时使用[变更单模板](../assets/development/change-brief.md.template)或等效项目记录。
- 测试与诊断：[分层测试](development/20-testing.md)；技能套件或插件另核[领域检查表](../references/development/skill-and-plugin-profiles.md)。
- 执行清单：按[清单契约](../references/development/execution-contract.md)填写[未确认模板](../assets/development/development-contract.template.json)，调用[只读校验器](../scripts/development/check_development_contract.py)。需要核查流程字段时参阅[校验实现](../scripts/development/workflow_contract.py)。校验结果不授予执行权限。
- 构建、Git、部署与恢复：[发布与恢复](development/40-release-recovery.md)。不得自动安装框架、钩子或依赖，也不得擅自切换工作区。

各项调用均返回原节点，不另设任务状态或放行流程。
