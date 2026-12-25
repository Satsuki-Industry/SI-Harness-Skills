# 单图整景：从成像证据到可复用工程

还原能产生参考画面的三维世界。先辨认对象，再决定形体；先验证空间，再判断画面相似。单图无法证明唯一解。只读诊断与已有工程局部修改不初始化新状态，按授权仅检查受影响部分。

## 调用和时机

[只读入口](../../../scripts/production/reference-reconstruction/scene_review.py)从 Blender Skill 根运行，独立 Python 3.10+，图像检查需 Pillow。以下每行独立；参数为已有记录或本次检查的输入，不是新的状态文件。引用文件用绝对路径或相对进程工作目录的路径；跨进程使用绝对路径。仅使用经核实的本地输入。

```text
python -B scripts/production/reference-reconstruction/scene_review.py status request.json
python -B scripts/production/reference-reconstruction/scene_review.py baseline Task/01_analysis/reference_observation.json
python -B scripts/production/reference-reconstruction/scene_review.py orientation projected.json --full
python -B scripts/production/reference-reconstruction/scene_review.py semantics identities.json
python -B scripts/production/reference-reconstruction/scene_review.py selection marked.json --full
python -B scripts/production/reference-reconstruction/scene_review.py impact changes.json --full
python -B scripts/production/reference-reconstruction/scene_review.py motion_roots inventories.json --full
python -B scripts/production/reference-reconstruction/scene_review.py dependencies resources.json
python -B scripts/production/reference-reconstruction/scene_review.py optics captures.json
python -B scripts/production/reference-reconstruction/scene_review.py bound Task/01_analysis
python -B scripts/production/reference-reconstruction/scene_review.py replay cases/manifest.json
```

默认仅输出摘要与前五条错误、提示，`--full` 输出完整 JSON；0 仅代表请求项技术通过，1 失败，2 待复核。未请求项未测。无写入、无自动修复或 DCC 启动。`bound` 复算专项，不代替原累计检查、视觉评审及用户批准。

圈选反馈先[核实采样与构造族](scene-impact.md)，再决定影响范围。对比前后清单时先用[父链归组](scene-roots.md)定位同一整体变化；保留下级明细。交接前按[外部依赖](scene-dependencies.md)区分真实运行资源与弱来源：可把已核对的 `dependencies` 输入并入本次 `scene_review`，未决或缺失阻断通过。区域异常见[摄影复核](scene-optics.md)。[冻结回放](scene-replay.md)只判断预期是否复现，不能推进阶段。

1. 新建参考锁定场景时通过 [Router](../../../scripts/production/router/route_blender_task.py) 指定原图，新 `environment/shot` 自动启用 `scene-review-v1`；仅初始化参考材料时在新目录用 [初始化器](../../../scripts/production/reference-reconstruction/init_reference_artifacts.py) 指定 `--deliverable environment` 或 `shot`。二者不在同目录重复执行。程序式调用 `build(..., scene_review=True)`。旧 1.0 未声明专项的记录保留原路由，不自动迁移或追认新检查。
2. 恢复、保存重要候选、变更参考或用户反馈后，先按[对账与视觉批准](scene-progress.md)比较采用工程、主状态、当前参考及 Router。冲突时仅核对，不按最新文件名推进或退回白模。输入和决定确认后，仅重验受影响项。新旧证据分别留存。
3. 在 R0 运行 `baseline` 和原 `blockout_entry`，白模前核实保护及最小分析。R1–R4 每次准备过门时更新现有参考门的 `scene_review`，先 `bound` 定位异常，再走[累计验收](../../../modules/production/02-reference-reconstruction.md)。完成声明也会触发复算；`REVIEW_REQUIRED` 不放行。技术检查、用户批准及主状态登记分开。

## R0 参考与版本

在既有观察记录补 `primary_id`、`reference_revision`（从 1 起）、`bbox_format: xywh_normalized_top_left`。`reference_files` 的稳定 `id` 关联原件 `path/sha256/width/height`，每份填 `role` 与 `confirmation_evidence`；`hints` 记录文件名和 Alpha 提示，不据此判缺件。提示图若认定完整，补 `completeness_evidence`。多来源须显式选择目标，按选定图更新 `camera_match.reference_size`，原图或裁切改变须重新标注或用实测坐标映射，并递增相机修订。

- `FULL_SCENE` 是整体目标；`BACKGROUND_LAYER/FOREGROUND_LAYER` 只能作为约定分层范围的主图。`OBJECT_REFERENCE/MATERIAL_REFERENCE/LIGHTING_REFERENCE/ANNOTATION/ALTERNATE_VIEW` 分别补身份、表面、光照、用户修正和其他视角，不得抢占主目标。
- 按[观察规约](reference-audit.md)标注；区域为左上原点 `[x,y,宽,高]`，四项归一化，不得混用右下角。模糊区域记录 `optical_causes`，区分事实、假设、未知。明确阻塞的假设与未清的 `unresolved_blockers` 在可逆准入也阻断；初始化占位提示仅在落实最小分析后解除。
- 换图时将上次冻结的观察记录（可去掉更早的 `previous/delta_review`）作为本次 `previous`，递增版本，按稳定观察 ID 比对。`baseline --full` 给出新增、变化、未再观察和受影响域。未观察不等于删除。核实后填 `delta_review`：`previous_digest`、`confirmed_digest` 分别绑定已核对的旧摘要和本次 `baseline_sha256`，`preserve` 列未变观察 ID，`affected_domains` 包含报告域并补实际变化，`evidence` 说明判断。相机、结构等其他保留决定沿用原决策记录。脚本不从图像识别新增物，不替用户确定目标。

## R1–R4 绑定与复核

把独立输入直接组合到既有 `reference_gate.scene_review`，不复制状态或嵌入旧 PASS 报告。以下为组装示意，`record` 取实际文件路径与小写 SHA-256；先核实原件再取摘要，不用重算摘要消除冲突。

```python
pack = dict(candidate=record(frozen_blend), baseline_sha256=checked_baseline,
            camera_revision=camera['revision'], orientation=projected, semantics=identities)
# R2 起追加本候选刚复测的关系；R3 起追加图像；R4 再补重开。
pack['impact'] = measured_relations
pack['optics'] = dict(views=views, reuse=reopen)
```

|阶段|当前候选所需输入（累计）|
|---|---|
|R1|[方向](scene-orientation.md) `orientation.reference_id` 对应 `primary_id`，从候选实测。建筑、台阶等不得只查位置。确无稳定直线时不伪造边线，改用 `no_stable_lines` 的 `reason` 与替代标注 `evidence:{path,sha256}`。须为可完整解码、与主参考同尺寸的独立静态 PNG；直接复制或等像素重编码原图均不算标注。差异不证明标注有效，仍须人工复核轮廓、深度与连接。环境 `blockout_views` 另交 `camera/top/front/side/axonometric` 五份独立文件。填下述 `semantics`。|
|R2|[关系](scene-impact.md) `impact` 至少包含与重要区域相关的接触或净空量测。`semantics.technical` 记录 `dof:false`、判断依据 `evidence` 和无景深图 `image:{path,sha256}`。复核可动件完整路径、支撑、实例与代理。|
|R3|[摄影](scene-optics.md) `optics.views` 的技术图与语义检查同一文件、同帧；按需加 `lights` 分组消融、`focus` 预判、`regression` 保护区差异。按相机→主形→明暗→材质→光源顺序做单变量诊断，不能用景深掩盖结构错误。|
|R4|保留本版证据，`optics.reuse` 核冻结源、独立副本重开和缺失项。交付独立资产时加 `required`，可改款时加 `edit/protect`，并按[交接要求](../workshop/handoff.md)实测追加、改款和复渲。当前图对当前参考与新旧版回归分开。|

专项按可测范围使用。缺少重要量测、对应关系不明或采集条件不支持时暂停该项，说明限制及替代证据；不能用无关对象凑数。主相机、几何、能见性或参考版本改变后须重采相关证据，不复制新标签到旧报告。摘要校验不能鉴证采集来源、用户身份或真实物体类别。

## 模糊区域与代理退出

[语义检查](../../../scripts/production/reference-reconstruction/scene_semantics.py)输入示例（R1）。`regions` 覆盖 P0 几何及带光学原因的几何观察；非实体的雾、光斑等记录在观察域，不生成虚构网格。

```json
{
  "stage":"R1",
  "regions":[{"id":"bank","observed":"红绿色起伏边缘","optical_causes":["dof","overlap"],"candidates":["shrub","rock"],"confidence":0.6,"selected":"shrub","counterevidence":"边缘反复出现裂叶，不像断石","objects":["Bank.Box"]}],
  "objects":[{"id":"Bank.Box","family":"layout_box","proxy":true,"plan":"实例化枝梢和掌状叶","exit":"R2"}],
  "inventory":[{"id":"Bank.Box","proxy":true,"render":true,"family":"layout_box"}]
}
```

- 先记录外观，再分离虚焦、雾、重叠、投影与物体身份；光学影响可明确写 `none`。列支持和反证，低于 0.7 保留至少两种假设。选择依据不充分时继续核实；自填高分不能替代判断。混合植被按独立可辨认区域或成组的语义单元检查。
- `objects` 列与本次判断有关的实际对象（ID 为 `name_full`）。正式对象填 `identity`。R2 起 `regions[].objects` 改指可见正式件并补 `identity_evidence`；旧代理保留在清单，隐藏且 `replaced_by` 指向实际可见正式件。已在独立副本移出的历史对象只留原证据；原位转换须核实已成为正式结构，不得只清标记。检查同源、同构造族及相同代理形状，候选不自动判错。
- 在授权的 Blender 检查中将脚本目录加入导入路径，调用 `scene_semantics.capture()` 获取 `inventory`。读取当前场景及实例源集合、`sr_proxy/sr_layout_signature`、`sr_family`、`sr_object_id` 或网格来源、变换和求值网格摘要。无标签旧资产还需按来源与构造方法复查。候选可见性仅考虑对象及集合渲染开关；视图层排除、程序化内部实例、渲染与视口差异、重名和镜头遮挡另验。该清点不修改对象。
- 用户纠正时立即按 `impact.feedback` 审查同族同源，扩展检查而非授权；局部调整用 `changes`。可在 `impact` 输入加 `before/after` 两份同范围的已核实网格清单，自动追加几何、渲染开关和变换事件。增删、改名或非网格变化须先核对 ID 和实际影响；材质、灯光、相机、节点及共享修改另显式登记。将新量测和纠正理由归原决定与证据，不把未处理事件移除后当作复核通过。
