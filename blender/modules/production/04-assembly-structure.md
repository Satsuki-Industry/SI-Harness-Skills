# Blender Assembly Structure

Own object-level construction and scene assembly. Do not claim topology fusion merely because
objects share a parent, collection, material, or object container.

调整支撑面、父级、铰链或实例源时，按[依赖与接触](../../references/production/reference-reconstruction/scene-impact.md)列出受影响件；复核运动全程及连接，不只看当前帧或两端。

## Suite Authority

Follow [production controls](../../references/production/router/production-protocol.md) and [native component requirements](../../references/production/router/native-component-contract.md). Return evidence to the [Router](../10-production.md#状态权威).

Report object boundaries, interfaces, placement and assembly evidence. Do not reroute, restart analysis or delete a project.

Use a provisional Part Graph for reversible Blockout. Require an approved Part Graph only when
entering `formal_production` or committing Functional Parts. Emit local repair requests instead of
creating a second state machine.

## Required Part Graph

接手合并网格时先按[连通片与双 ID](../../references/production/workshop/parts.md)区分对象、几何岛、实体部件与材质区域。以制造接缝、装配关系、运动边界和检修需求核对部件；把已确认映射挂在现有 Part Graph 的对应部件证据上，不按岛数量自动拆件或为每件创建材质。歧义部分保留未决，不把临时色块写回母版。

Before assembly, classify every buildable part in `construction_graph.json`:

- physical function and form level;
- continuous or separate manufacturing state;
- reason for separation;
- construction method and final object name;
- combination level `A`, `B`, `C`, or `D`;
- connection or interface method;
- pivot, motion, constraint, material, modifier, instance, and export ownership;
- bevel class and clearance policy.

Difficulty is never a valid reason to split one continuous shell into several penetrating objects.
Run `scripts/production/assembly-structure/validate_part_graph.py` before formal production and again before Functional Parts.

Derive part boundaries from manufacturing, independent motion, a real material/transparent
interface, instancing, modifier/export ownership, or a visible seam. Do not split by reference
color blocks, convenience, or local modeling difficulty. A complex continuous shell remains one
topological responsibility even when several temporary construction objects help create it.

Read `references/production/assembly-structure/assembly-production.md` for the complete assembly and interface protocol.
Read `references/production/direct-surface-modeling/construction-method-playbook.md` when the
assembly uses modular grids, snapping, repeated modules, host openings, or path-generated parts.

## Combination Levels

- `A_VISUAL_GROUPING`: transforms, parenting, or collection organization; valid for Blockout or
  already independent parts, never topology proof.
- `B_OBJECT_JOIN`: one object container with possibly several disconnected mesh islands; use only
  when one data container is useful and the islands remain semantically independent.
- `C_PHYSICAL_ASSEMBLY`: separate manufactured or moving parts with seams, mating surfaces,
  clearances, mounts, fasteners, pivots, or constraints.
- `D_TOPOLOGY_FUSION`: one continuous volume or shell created through shared topology, Bridge,
  Weld, Boolean Union plus cleanup, remesh, or reconstruction. Hand this route to
  `modules/production/03-direct-surface-modeling.md`.

## Assembly Protocol

导入的断开曲面可按[近共边分析](../../references/production/workshop/cad.md)提出候选，再用[部件语义与材质桥接](../../references/production/workshop/assembly.md)核对制造、运动、装配关系。候选不得直接写成已批准 Part Graph；改面序后重建证据。

1. In `reversible_blockout`, record provisional part roles and interfaces before mutation; approve
   the affected Part Graph before formal production.
2. After Blockout, replace or convert proxies and send every `D_TOPOLOGY_FUSION` part to
   `modules/production/03-direct-surface-modeling.md` before assembly detail.
3. Build primary load-bearing parts and receiving interfaces first.
4. Establish mating surfaces, wall thickness, recesses, sockets, pivots, and scale-derived clearance.
5. Establish grid units, module origins, connector planes, snap element/base/orientation, and
   target ownership before placing repeated architectural or product modules.
6. Add hinges, fasteners, latches, seals, handles, or constraints only when their function and
   attachment are defined.
7. Organize collections by production role: model, cutters, controls, fasteners, glass, collision,
   simulation, lighting, cameras, and export.
8. Test open/closed or extreme mechanical states where parts move.
9. Validate every visible contact and every unexplained overlap from front, side, top, hero, and
   wireframe views.

## Hard Rules

- Join Objects does not weld vertices or remove disconnected islands.
- Parent and Collection do not create physical interfaces.
- A shared material does not make objects one manufactured part.
- Do not push a button, handle, bearing, or panel through its receiver without a recess, mount, or
  documented hidden tolerance.
- Do not Boolean-union parts that must move, be replaced, remain transparent, or preserve a seam.
- Do not keep a continuous shell fragmented because one local transition is difficult.
- Do not use fasteners as decoration before the mounting logic exists.
- Do not create Functional or Detail parts before Primary, Structural, and Transition gates pass.
- Do not eyeball modular alignment or accumulate repeated transform drift. Snap one source or
  instance from a declared origin/connector convention and measure the resulting gap.

## Completion Gate

Require mapped final objects, valid collection ownership, classified combination levels, intentional
mesh-island counts, mating interfaces, seam/clearance evidence, tested pivots or constraints, and no
unclassified visible intersections. Send continuous topology to `modules/production/03-direct-surface-modeling.md`
and final checks to `modules/production/13-geometry-validation.md`.
