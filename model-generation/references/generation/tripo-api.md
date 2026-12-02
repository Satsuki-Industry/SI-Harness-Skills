# Tripo API 记录边界

当前执行通道为[官方CLI](tripo-cli.md)，业务授权/恢复规则见[Tripo适配](../../modules/generation/tripo.md)。不再维护自建REST SDK、HTTP端点副本、轮询器或场景预设常量；API新参数由当前CLI官方help/docs核对。

[源码/API 事实] CLI封装Tripo v3 API；国际与中国站点、账户、鉴权和积分仍须匹配。API任务状态、task_id、实际费用与原始输出是来源证据，不替代业务metadata或资产质量验收。历史metadata和旧服务端响应仍可读取，不重写schema/owner、原task_id或已引用文件。

⛔ 2026-09-04旧直连API曾实测拒绝tripo-v3.1等别名；这条事实只适用于当时的API wire参数，不能推导为CLI不支持别名。官方CLI负责将支持的别名转换为wire版本，保留真实命令、计划和服务响应，换版本先核对。

历史Python方法、JobResult及私有上传/重试实现不再是可调用契约；旧项目恢复用明确task_id交给CLI，不重新生成来“迁移”任务。若当前CLI缺功能或返回服务错误，报告缺口，不恢复一套自建HTTP旁路。
