# 材质嵌套组、共享影响与驱动审计

接手共享材质、修改节点组内部或追查改色串款时，在[材质槽清单](material-inventory.md)之后使用。先确定应联动和应保持的对象，二者都要提供。只读诊断不启动软件、不写工程、不调用求值或执行表达式。已有工程遵循[局部契约](../router/existing-task-contract.md)。

## 只读接口

已经在授权的 Blender 副本内时，在主线程调用[审计工具](../../../scripts/production/workshop/graph.py)。`body`、`trim` 和 `protected` 是调用方已核实的对象模式网格，不根据选择集推断。路径换为已确认的工具位置。

```python
import json, runpy
audit = runpy.run_path(r"D:\approved\graph.py")["audit"]
report = audit([body, trim, protected])
print(json.dumps(report, ensure_ascii=False))
```

1. `resources` 的 `id` 只在本次报告有效。`depends_on` 为对象、网格、槽材质、材质树、嵌套组与图像之间的结构引用，含未用槽和未接入输出的组。`objects` 为显式范围内可能受该资源影响的对象，包含驱动路径传递。`users` 是 Blender 数据块引用数，并非可编辑对象数；`shared_dependency` 要求核对使用者，不是故障。只传目标、不传保护对象，不能声称已排除串改。
2. `drivers` 列出拥有者、属性、分量、变量、目标及 `upstream`（上游驱动编号）。按同一数据块的声明属性路径和分量匹配；引用某对象属性不意味着该对象的全部材质都是共享依赖。工具不读取脚本正文、不求值、不调用路径解析、不展开范围外目标。普通属性路径匹配也不证明运行时值或路径有效。驱动链例：壳体色控依赖联动旋钮，旋钮又依赖配色参数；修改最上游前，须按 `objects` 核对保护款是否也引用此参数。
3. `issues` 中 `surface_alpha_link`、`surface_alpha_reduced`、`transparent_branch` 是沿活动 Surface 及组实例端口发现的复核点。`path` 从组实例通向节点，`output` 指直接连接的输出。确认[普通印刷](ink.md)的 Alpha 仅作层覆盖率，不穿透实体；真正透明件另按设计判定。多层分支按连接收集，不以当前混合因子推断永久失效。
4. `copy_candidates` 按输出路线、端口、部分节点属性和上游拓扑分组。相同结构不代表相同参数、贴图、驱动、映射或语义。先看能否共享基底并将差异留在实例；禁止自动合并、删槽或改公共组。
5. `unresolved` 记录范围外、缺目标、脚本驱动、未解析变量、循环、节点禁用、输出歧义等。存在相关未决项时暂停对应编辑，只在另获授权的范围内补证。无未决项也不能作为放行依据：不覆盖求值网格、几何节点、动作与约束、插件隐藏关系、体积与位移输出或运行时路径别名。缺证不能靠运行外来表达式消除。变动后按[复用验收](handoff.md)重开，分别试改和检查保护区。

最多 256 个显式网格、8192 个资源、4096 个驱动、10 万节点与连线总量、10 万次 Surface 展开，单路径深度超过 128 记未决。超预算报错则缩小范围，拆批须保留交叉共享对象；批次间不能按临时编号拼接。`production_action=none`、`accepted=null` 不改变工程状态。
