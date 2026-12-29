# 改动影响与接触复核

将现有部件图、快照差异和用户决定按下例传给 [scene_impact.py](../../../scripts/production/reference-reconstruction/scene_impact.py) 的 `review(data)`。只读取本次输入，不启动 Blender、写状态、重分类或修复。实体用稳定实例 ID；`source_id` 指共享几何原型，`family` 指构造方法，`shared_ids` 列共享材质、节点组等实际数据块 ID。不得用名字相近代替来源证据。

```json
{
  "objects":[{"id":"step"},{"id":"plant","family":"blob"},{"id":"rock","family":"blob"},{"id":"door"}],
  "changes":[{"target":"step","kind":"geometry"}],
  "feedback":[{"target":"plant","preserve":["rock"],"invalidate":["identity"]}],
  "evidence":[{"id":"identity","objects":["plant"]},{"id":"opening","objects":["door","step"]}],
  "relationships":[
    {"id":"root","subject":"plant","target":"step","type":"ATTACHED_TO","gaps":[0.001,-0.001],"tolerance":0.002},
    {"id":"swing","subject":"door","target":"step","type":"CLEARANCE_FROM","pivot":[0,0,0],"travel_deg":90,"moving":[[1,0,0,0.02]],"fixed":[[0.8,0.6,0,0.02]],"minimum":0.01}
  ]
}
```

- `geometry` 包含同源实例；仅移动实例用 `transform`。改共享数据用 `shared` 并指定 `shared_id`，不能只记首个使用者；`material`、`lighting`、`camera` 表示局部视觉变化，不沿实体支撑传播。显式登记相机、光照和画面依赖。语义纠正记入原决定，`feedback` 指定目标、需保护的对象及额外失效证据 ID；同族或同源仅列为复核候选。缺少来源映射时先人工补查，不以空候选证明无同类。
- `subject` 依赖 `target`：`SUPPORTED_BY`、`RESTING_ON`、`ATTACHED_TO`、`HINGED_TO`、`CONTAINED_IN`、`DEPENDS_ON`；`CLEARANCE_FROM` 双向复核；`ILLUMINATES`、`OCCLUDES` 由主体影响目标。传递检查含环去重。只有接触和净空做量测，其余边只传播影响，不验证装配、反射或照明质量。
- `affected_objects`、`affected_relations`、`similar_objects` 是复查范围，不是修改许可。`protected_objects` 含未涉及对象及明确保留项，后者即使受影响也须保护。`stale_evidence` 为引用受影响对象的旧证据及显式失效项，保留历史，不用于本版放行。存在事件即至少 `REVIEW_REQUIRED`；实测失败为 `FAIL`。重新采样后另以无事件的受影响关系集调用，只证明新量测，不恢复旧结论或推进门。未测或空检查不通过。

## 跨镜头依赖

按实际版本列出资源、材质、镜号、合成和解算的独立 ID，旧证据按真实覆盖范围绑定。下例只改标识图案，未改变原片；跟踪是否引用该图案待查。按[只读入口](scene-review.md#调用和时机)用 `impact changes.json --full` 查看明细。

```json
{
  "objects":[{"id":"logo"},{"id":"ink"},{"id":"S01"},{"id":"comp"},{"id":"solve"},{"id":"S02"}],
  "changes":[{"target":"logo","kind":"material"}],
  "relationships":[
    {"id":"print","subject":"ink","target":"logo","type":"DEPENDS_ON"},
    {"id":"visible","subject":"S01","target":"ink","type":"DEPENDS_ON"},
    {"id":"layer","subject":"comp","target":"S01","type":"DEPENDS_ON"},
    {"id":"camera","subject":"comp","target":"solve","type":"DEPENDS_ON"},
    {"id":"tracking","subject":"solve","target":"logo","type":"MAY_DEPEND_ON"}
  ],
  "evidence":[{"id":"plate","objects":["S01","comp"]},{"id":"camera-fit","objects":["solve"]},{"id":"cut","objects":["S02"]}]
}
```

- `DEPENDS_ON` 表示已核实引用；两端已知而引用未确认时才用 `MAY_DEPEND_ON`。例中须复核 `logo → ink → S01 → comp`，`plate` 失效，`S02` 与 `cut` 不受本次变更影响。合成用到相机不表示相机依赖合成。
- `pending_relations` 列出变更可达的待核边（无变更时列全部待核边）。跨过待核边后只建议查证：`pending_objects` 与 `pending_evidence` 列可能受影响的下游与凭据。另有确定路径或显式失效时，以确定结论为准。未核实前不得据此沿用、作废或修改。仅有已知关系的旧输入不增加这些字段。
- 先核对 `tracking` 的实际观测和输入版本。若使用变更的标识，按确定边复算，重验 `solve` 和 `camera-fit`；若证实独立，则不列此边，保留未变解算。未采集或无法定位端点时人工标待核，不捏造节点、不以漏列证明无关。镜头与合成关系回填[原问题单](../../../../film-design/references/directing/video-shot-coordination.md#连续性问题单与返工范围)须另有写入授权。

## 圈选与跨网格源复查

`feedback` 每项保留原 `target`，或改用非空 `targets` 数组，两者只选一个。须先将圈选核实为本次清单中的对象 ID，不输入屏幕框、名称前缀或臆测的原型。未知目标使整次检查失败。多次命中同一对象及其共享源只展开一次；各项 `preserve/invalidate` 仍取并集。同源及已登记族按原规则复查；明确圈选项与 `similar_objects` 分列。举例：

```json
{
  "objects":[
    {"id":"old","source_id":"a","render":false,"kind":"MESH","counts":[57,135,80],"collections":["archive"]},
    {"id":"a1","source_id":"a","render":true,"kind":"MESH","counts":[57,135,80],"collections":["garden"],"modifiers":["BEVEL"]},
    {"id":"b1","source_id":"b","render":true,"kind":"MESH","counts":[57,135,80],"collections":["garden"],"modifiers":["BEVEL"]}
  ],
  "feedback":[{"targets":["old","a1"],"preserve":["b1"]}]
}
```

在[只读入口](scene-review.md)使用 `impact --full` 查看 `family_review`。例中 `selected_count=2`，实际 `source_count=1`；`b1` 为另一源候选，受保护，`review_count=2`（a1、b1）。旧件虽已隐藏，仍可利用原型下的可渲染实例定位其原集合。`render` 只指渲染开关，不表示镜头内可见。

- [候选索引](../../../scripts/production/reference-reconstruction/scene_families.py)以目标和实际同源可渲染实例作种子，只比较 `MESH` 的相同非空原始 `[顶点数,边数,面数]`，登记 `family`、生成器 `generator_id` 和 `modifiers` 类型顺序须可比（缺字段与空栈不同）。同生成器可跨集合；否则要求同集合，且有相同非空修改器栈、相同非空 `parent`、相同已核 `spatial_region_id`，或双方各有多个同源可渲染实例。重复性这一弱线索只用于多于八顶点的网格，避免仅凭重复方盒误报。生成器和区域是可选的外部证据，不自动从名字或距离推断。
- `candidate_source_count/candidate_count/candidate_objects` 仅计异源推测的可渲染候选。`candidates` 按源列成员、代表件、匹配示例和线索并集。`review_objects` 为本次目标、同源、已登记族及推测对象的可渲染并集，不含受影响的下游关系。人工逐源核实；不将推测对象当新种子，不据推测自动扩展 `affected_objects`、旧证据失效或修改权限。独立的已登记关系仍有效。
- `unmapped_targets` 为缺源目标，`unknown_render` 为复查范围内未记开关者，`incomplete_meshes` 提示缺比较资料的网格。原始拓扑计数并非拓扑等价证明；同构异物可误报，异构同物、未捕获实例或缺少上下文可漏报。零候选不证明已查全。存在反馈时不得凭此放行。

## 从圈选到可核实的对象 ID

已有对象清单可直接用 `targets`。只有画面圈选时，先用 `selection` 结合已核对的对象 ID 通道或逐点可见性采样。将圈选映射到原图；不把屏幕截图的缩放坐标、未证实的包围框、遮住的物体或参考图色块当作真实命中。

```json
{"capture":{"image_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","camera":"Shot","frame":1,"size":[100,80],"hits":[["plant",8,7],["rock",78,72]]},"region":{"image_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","camera":"Shot","frame":1,"size":[100,80],"polygon_px":[[0,0],[90,0],[0,80]]}}
```

两边均须取真实图像摘要、同机位、同帧和像素宽高。`hits` 为 `[对象 ID,左上原点列,行]`，按像素中心、奇偶规则匹配整数像素边界多边形。单像素冲突、空命中、无效绑定拒绝；最多 512 个顶点，顶点数量乘采样数不超过一千万。`--full` 中 `proposed_targets` 为去重候选，须复核覆盖和归属，确认后才传 `feedback.targets`。工具不从彩色图分割物体，不证明采样充分或见证用户批准。

## 量测边界

统一世界坐标、同一长度单位，阈值按任务尺度确定。接触边 `gaps` 是每个必需接触点与目标表面的有符号距离，全部绝对值不得超过 `tolerance`。在已授权 Blender 检查中可调用 `contact_gaps(depsgraph, subject, target, anchors)`，传当前依赖图、两个对象和主体局部 XYZ 接触点列表；目标为求值网格，按最近面法线区分正负。先核对法线、锚点、正确承载面与真实支撑方向；非封闭、翻面或变形后原锚点失效时另查。采点不能证明整面无穿插或静力稳定。

净空仅支持世界 Z 竖轴固定铰链、静止障碍。`moving` 是起始姿态的运动球组，`fixed` 是障碍球组，逐球 `[x,y,z,半径]`；`pivot` 给轴上一点，`travel_deg` 有符号转角，绝对值大于零且不超过 360°。逐对检查两端与区间内方位重合点，取全程最小球面间距，对照非负 `minimum`。例中两端分离但约 36.87° 违反净空。必须确认包络覆盖实际构件；包络冲突不等同网格穿透，须细分或复查真实几何。非刚体、多轴及移动障碍另做轨迹检查。
