# 软件开发入口

技能套件、插件、脚本和应用仅由 [00 开发主流程](development/00-development-workflow.md)规定阶段、放行与完成条件。

## 接入

按[公共约定](../../conventions/modules/00-common.md)区分诊断、源码变更与部署。

- 续作、接手或查方向 → [项目连续性规约](../../conventions/references/development/project-continuity.md) `rules.continuity`；局部授权走定点手读。只读返回结论，实施返回检视。
- 仅诊断 → [变更定位](development/10-change.md) → 返回证据和未知项，不实施。
- 实施 → [软件项目规约](../../conventions/modules/30-software-projects.md)沿用原目录、指令和状态 → 主流程选档。不得自动迁移或套用影视布局。
- 涉及宿主 → [宿主集成与隔离](development/30-host-integration.md)。不得在当前工作实例进行首次插件试装。隔离或外部恢复未确认时停止安装。

## 按需调用
- 定位与修改：[变更与实现](development/10-change.md)；记录范围和验证计划时使用[变更单模板](../assets/development/change-brief.md.template)或等效项目记录。
- 测试与诊断：[分层测试](development/20-testing.md)；技能套件或插件另核[领域检查表](../references/development/skill-and-plugin-profiles.md)。
- 执行清单：按[清单契约](../references/development/execution-contract.md)填写[未确认模板](../assets/development/development-contract.template.json)，调用[只读校验器](../scripts/development/check_development_contract.py)。需要核查流程字段时参阅[校验实现](../scripts/development/workflow_contract.py)。校验结果不授予执行权限。
- 构建、Git、部署与恢复：[发布与恢复](development/40-release-recovery.md)。不得自动安装框架、钩子或依赖，也不得擅自切换工作区。

各项调用均返回原节点，不另设任务状态或放行流程。
