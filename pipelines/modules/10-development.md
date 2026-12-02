
# 软件开发专业入口

> 管线层：拥有软件变更的执行顺序、证据与放行，覆盖技能套件和插件开发。按任务加载内部方法，不为规划、测试、审查再建平铺入口。
> 裸资源路径相对本Skill根目录；Markdown链接相对所在文件。

## 1. 每次开发先做

加载 `conventions/modules/00-common.md`，然后读取[开发标准主流程](development/00-development-workflow.md)，选lite／spec-driven／controlled。沿现有仓库指令、目录与状态权威，记录原有改动；不创建影视目录或迁移旧schema。

主流程是：检视／探索→明确变更规格与范围→设计／任务→测试先行实现→规格与质量双审查→新鲜验证与规格同步→授权范围内的发布／Git与关闭。允许回到相关步骤修订，不是不能回头的瀑布阶段。

## 2. 按步骤加载

| 任务 | 资源 |
|---|---|
| 任何技能、插件、脚本或应用开发 | [00主流程](development/00-development-workflow.md)；流程与完成语义的唯一权威 |
| 定位代码、基线、范围与实现 | [变更与实现](development/10-change.md) |
| red-green、调试、分层测试与证据 | [测试方法](development/20-testing.md) |
| 插件／扩展、共享状态、启动或当前执行宿主 | [宿主集成与隔离](development/30-host-integration.md)，安装前必读 |
| 构建、发布、Git、部署和失败恢复 | [发布与恢复](development/40-release-recovery.md) |
| 技能套件或插件的专门验收 | [领域检查表](../references/development/skill-and-plugin-profiles.md) |
| 起草本轮why／what／how／tasks与审查记录 | [变更单模板](../assets/development/change-brief.md.template)，可分节合并，不强制多份文件 |
| 实现前／交付前机器预检 | [清单契约](../references/development/execution-contract.md)＋[未确认模板](../assets/development/development-contract.template.json)＋[只读校验器](../scripts/development/check_development_contract.py) |
| 核对workflow增量检查的覆盖与限制 | [workflow检查实现](../scripts/development/workflow_contract.py)，复用同一校验器底层，不另建执行器 |

只加载当前步骤需要的资源，不把模板填写本身当开发成果。新任务的机器预检显式带 `--require-workflow`；旧记录可兼容读取，不冒充已遵循新流程。

## 3. 宿主与工具硬边界

- **不得在当前工作实例进行首次插件试装。** 第二进程或Git worktree不等于可写状态隔离；启动失败后必须仍有宿主外恢复通道。
- 校验器只检查声明结构、所列哈希、映射和放行前提；不执行测试／清单命令、不联网、不安装、不授予权限，也不鉴证授权、规格与报告内容真实。
- plan是实现前声明条件，release是交付前声明条件；通过不表示功能、真实宿主、审美或用户确认通过，更不表示已部署。
- 默认单Agent。规格与质量分两轮如实自审，不虚构独立审查；外部工具的方法不得覆盖本项目权限、已有成果保护或部署约束。

## 4. 不负责什么

| 不做 | 归属 |
|---|---|
| 复制公共授权、基线、保护与证据定义 | `conventions/modules/00-common.md` |
| 视频／3D制作与审美通过线 | 对应影视专业入口 |
| 代替Skill写作格式、frontmatter与安装适配规则 | 技能开发工具及本仓库发布契约；本入口管理其开发流程 |
| 自动安装开发框架、hooks、依赖或切换工作区 | 不提供此类执行器；按实际环境与授权决定 |
| 代替系统权限、秘密管理、强推或全局配置清理 | 当前安全机制及用户决策，拒绝后不绕过 |
