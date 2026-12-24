# Blender Material Surfacing

Build a material as evidence of a physical surface, not as a decorative color graph.

自然场景须注明纹理实际尺寸、材料生长或制造方向。积尘查凹陷及重力，苔藓查湿度、朝向和承载面，磨损查踏步及把手受力区。材质只表达不改变结构的细小起伏和光照响应；影响轮廓、接触和投影的缺陷返回[直接建模](03-direct-surface-modeling.md)。

合并网格分材质、实物发光件、印刷分版或标识冲突时，先查[产品表面与实物对位](../../references/production/workshop/surface.md) `blender.workshop:topic=surface`。仅调整底色时按[同机位对照](../../references/production/workshop/lookdev.md)隔离变量，不把视图变换作为材料参数。

## Suite Authority

Follow [production controls](../../references/production/router/production-protocol.md) and [native component requirements](../../references/production/router/native-component-contract.md). Return evidence to the [Router](../10-production.md#状态权威).

Report substrate response, mapping, shader graphs and material evidence. Do not conceal geometry defects or restart production analysis.

## System Choice And Asset Boundary

Read `references/production/router/system-choice-contract.md`. Shader nodes are the
normal native owner of material response; Geometry Nodes do not replace substrate, coating, roughness,
or texture-scale decisions. When an explicitly requested local library shader or material function
is compatible, `modules/production/14-local-asset-library.md` may inspect it read-only. This module decides whether
its public controls, physical semantics, and render-engine behavior improve the material. NPR and
compositor assets remain with their engine-specific owners rather than entering the PBR workflow as
opaque materials.

## Upstream Gate

For an existing-file scoped material/UV repair, first use the existing-task contract in `references/production/router/existing-task-contract.md`. Preserve accepted geometry and validate affected dependencies; the full new-construction prerequisites below do not require repeating unrelated modeling gates. An actual geometry defect or new geometry impact still requires resolving its scope and applicable gate, not concealing it with surfacing.

Material classification and scale hypotheses belong in Production Analysis. Apart from neutral
clay/diagnostic materials, do not begin look development until the target part passes Primary,
Structural, Transition, connection, real-bevel, and wireframe gates. Reject any request to use
color, roughness, normal, bump, displacement, darkness, or wetness to conceal wrong geometry or an
unclassified intersection.

## Start With Material Identity

正式分配前按[材质规划](../../references/production/workshop/handoff.md)核对部件、材料族、共享控制和层。已有模型先查[实际槽与用户](../../references/production/workshop/material-inventory.md)。同一注塑底材上的普通图文优先用[透明印刷层](../../references/production/workshop/ink.md)，不复制整套基底、不把图案背景接到整壳 Alpha。增加独立槽须说明为什么原材质加局部参数或遮罩不能满足要求。

Before creating nodes, record:

- substrate: metal, wood, stone, concrete, plastic, glass, fabric, liquid, or another material;
- manufacturing state: cast, machined, brushed, painted, varnished, sawn, planed, weathered, soaked, polished, or corroded;
- physical scale and visible texel scale;
- orientation: grain, brushing, rolling, weave, flow, or sediment direction;
- layer stack: substrate, coating, oxide, dirt, water film, moss, dust, and damage;
- geometry-changing features versus shader-only microdetail;
- target engine, camera distance, final resolution, and lighting environment.

Do not approve a material from its Base Color alone.

Read only the route-specific reference:

- `references/production/material-surfacing/material-production.md` for the common PBR, mapping, scale, layering, and validation workflow.
- `references/production/material-surfacing/metal-materials.md` for bare, brushed, coated, weathered, and corroded metal.
- `references/production/material-surfacing/wood-materials.md` for boards, grain orientation, end grain, cracks, wetness, rot, and moss.
- `references/production/material-surfacing/water-and-wetness-materials.md` for water surfaces, contained liquid, water films, puddles, and damp substrates.
- `references/production/material-surfacing/common-materials.md` for stone, concrete, ceramic, plastic, rubber, glass, fabric,
  painted surfaces, soil, mud, dust, and moss.

## Production Protocol

1. Inspect geometry, dimensions, UV maps, face orientation, material slots, and reference evidence.
2. Choose UV, object, generated, triplanar, tangent, or curve coordinates from the material's physical direction and editability.
3. Establish real-world texture scale before tuning color or roughness.
4. Build the clean substrate first.
5. Add manufacturing direction and mid-scale structure.
6. Add roughness variation independently from color variation.
7. Add normal or bump for microrelief and displacement or geometry only for silhouette-relevant relief.
8. Add coatings, oxidation, dirt, wetness, moss, and damage with causal masks.
9. Validate under neutral diffuse light, a moving elongated reflection, and the production lighting.
10. Record texture paths, color spaces, mapping scale, material class, and known exceptions.
11. Recheck silhouette-relevant displacement, board edges, corrosion loss, cracks, and layered
    interfaces as geometry; return them to direct modeling when they change form or contact.

## Mapping Rules

- Use UVs for directional manufactured surfaces, boards, hero assets, decals, and image PBR sets.
- Align tangent direction with brushed metal, rolled metal, wood grain, fabric weave, and other anisotropic structure.
- Give each visible wooden board a valid UV island and intentional grain direction; do not use one shared box projection for all boards.
- Use object or triplanar mapping for non-hero irregular rock, concrete, dirt, or inaccessible background geometry when seams are less harmful than UV cost.
- Keep Base Color images in a color space intended for color data. Treat roughness, metallic, normal, height, masks, and displacement as non-color data.
- Never infer physical texture scale from a Noise Texture default value or object bounding box alone.

## Layering Rules

局部光油与金属印刷按[多层表面](../../references/production/workshop/finishes.md)区分遮罩与响应。共享组或驱动改动前用[依赖审计](../../references/production/workshop/graph.md)查影响范围，改后用[求值分区复核](../../references/production/workshop/inspect_views.md)验实际面归属；节点内部遮罩仍须独立试片。

- Keep dielectric coatings separate from conductive metal beneath them.
- Treat rust, oxide, dirt, moss, and water as spatially limited layers with causes such as exposure, pooling, cavities, contact, drainage, edge wear, or orientation.
- Do not use one Noise Texture to drive color, roughness, normal, damage, and wetness identically.
- Break correlation between channels while preserving shared causal masks where appropriate.
- Keep puddles and thick water as geometry with volume; use a shader-only wetness layer only for a thin film.

## Completion Gate

材质外观与可编辑性分别验收。按[工程质量](../../references/production/workshop/handoff.md)在隔离副本验证改色、适用时关印花及换图，以及未授权对象不变。不能把一张看似正确的渲染图当作复用测试。

Do not mark surfacing complete until:

- material class and layer stack match the reference or declared design;
- real-world texture scale and directional mapping are recorded;
- PBR image color spaces and normal-map conventions are correct;
- roughness produces material-specific highlight width under neutral review lighting;
- normal, bump, and displacement operate at distinct scales without double-strength artifacts;
- metal, wood, and liquid route checks from the references pass;
- repeated parts do not show synchronized or impossible mapping unless manufactured that way;
- `scripts/production/material-surfacing/audit_materials.py` reports no blocking failures for required hero materials;
- unique review renders exist for diffuse, grazing-reflection, and production-light states.

Hand geometric cracks, board damage, deformed edges, and silhouette wear to `modules/production/03-direct-surface-modeling.md`. Hand flowing liquid, splashes, Ocean motion, Dynamic Paint, and caches to `modules/production/06-simulation-effects.md`.
